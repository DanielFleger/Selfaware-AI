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

Daniel 18:04: "natuerlich musst du auch alle plantagen probieren sonst ist die liste nicht vollstaendig" - die Reihe nimmt jede
Gebaeudeart aus gebaeude.json mit Bau-Nummer (61 Arten, darunter Getreide-, Hopfen-, Apfel-, Milchfarm 30-33).

Umsetzung (editor_messen.py deckung, gebaeude=alle ziel=24 schuetzen=2 abstand=20 ticks=900):
- Aufstellplaetze nur innerhalb der Karten-Raute (Zeilentabelle 0x023372F8 gelesen: Zeile y gilt fuer x |y-200| .. 399-|y-200|);
  der erste Probelauf setzte Gebaeude ausserhalb - ok=true, aber nichts stand.
- Jede Aufstellung auf eigenem Boden (Gebaeude bleiben im Sandkasten stehen), Abstand mindestens Gebaeudebreite + 10.
- Farmen: die Sandkasten-Karte hat kein Gruenland (gruenland-Befehl 0 von 160.000 Feldern), placeBuilding setzt Farmen nur auf
  Gruenland. Fuer Farmen setzt die Reihe vorher Bit 0x10 im Logic2Layer unter dem Grundriss (nur im Sandkasten, nie in einer Partie;
  die Sichtlinie liest dieses Feld nicht). Probe 22.11.: Apfelplantage danach gesetzt (gebaeude.txt Typ 32 bei (180,150)).
- Je Aufstellung festgehalten: steht das Gebaeude (gebaeude.txt), Treffer mit Ort des Ziels, ob ein Schuetze es als Ziel hat,
  Ort des Speertraegers am Ende (laeuft er um das Gebaeude herum, ist ein spaeter Treffer kein Gegenbeweis).
- Grenze: Gebaeude gehoert Spieler 2 (Seite der Schuetzen); ob der Besitzer zaehlt, ist nicht geprueft.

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
- 22.11. 18:09-18:13 Runde 1 (editor_messen deckung gebaeude=alle ziel=24 schuetzen=2 abstand=20 ticks=900; Ergebnis
  data/research/editor_deckung_20261122_180930.jsonl, Ausgabe DD-Berichte/SAI/SAI_2026-11-15_bestand/messungen/deckung_gebaeude_20261122.txt):
  Abstand Schuetzen-Ziel max(20, Breite + 10), Gebaeude mittig, Ziel also rund 5 Felder hinter dem Gebaeude.
  - deckt (0 Treffer in 900 Takten, Grundlinie: tot nach 4 Treffern): 1, 3, 8, 9, 11-18, 22-26, 28, 34-38, 41, 45, 46, 70, 74-78
  - deckt NICHT (getroffen wie die Grundlinie): 4 Ochsenkarren, 7 Jaegerhuette, 10 Lagerplatz, 27 Brunnen, 30-33 alle vier Farmen,
    49 Zugbruecke, 62 Galgen, 63 Pranger, 65 Maibaum, 66 Garten, 67 Fallgrube, 91-104 Zierbauten (alle 14)
  - nicht gesetzt (eigener Boden noetig oder Platz belegt): 5 Eisenmine, 6 Pechgraeber, 19 Kornspeicher (gelang 18:06 an anderer Stelle),
    20 Steinbruch, 68 Pechgraben
  - Grenze: nur EIN Abstand je Gebaeude, Linie durch die obere Zeile bei b=3 (gy = y - b//2) - darum Runde 2 (Raster, Daniel 18:10/18:12).
- 22.11. 18:10/18:12 Daniel: "du solltest am besten die entfernung messen ... jede entfernung ... das naechste am gebaeude ist das
  sicherste" / "geh ein gebaeude komplett durch, alle entfernungen ... fange mit nur der holzfaellerhuette an". Runde 2 = Raster
  (editor_messen raster gebaeude=3 ticks=700): d = freie Felder Bogenschuetzen -> Vorderkante (1..36), g = freie Felder
  Hinterkante -> Speertraeger (1..36), d + 3 + g <= 40, Linie durch die Mittelzeile, zwei Bogenschuetzen (Mittelzeile und eine darunter),
  10 Plaetze gleichzeitig (mehr als 40 Felder auseinander); dazu Gegenprobe ohne Gebaeude je Spanne.
  - 18:15 erster Lauf (editor_raster_20261122_181533.jsonl) UNGUELTIG: setzeEinheit stellt 1 Feld weiter in x und y (17.10. bekannt,
    nicht ausgeglichen) - "g=1" stand IM Grundriss (Gebaeudefeld laut wegkarte), dort 7 von 17 Mal getroffen. Nicht verwerten.
  - 18:19 Lauf mit Ausgleich (editor_raster_20261122_181911.jsonl, Ausgabe messungen/raster_holzfaeller_20261122_b.txt): echte
    Stellen gelesen, 0 von 252 Einheiten nicht an der Sollstelle, kein Ziel gelaufen.
    Holzfaellerhuette: 0 Treffer in allen 216 Aufstellungen (d 1..36, g 1..36) in 700 Takten.
    Ohne Gebaeude: jede Spanne 4..36 Felder tot (1 bis 4 Treffer, erster nach 32 bis 359 Takten), 37..39 kein Treffer = Reichweite.
  - Grenze: nur waagrecht (x-Achse) durch die Mittelzeile; Ziel schraeg oder seitlich versetzt hinter der Huette nicht gemessen;
    Hoehe (Versuch 2) noch offen.

## Sichtformel des Spiels (Daniel 18:27 "die spielberechnungen finden", 18:30 "steelmans", 18:31 "ja")
- Nachbau Zeile fuer Zeile: services/sichtlinie_spiel.py (computeLineOfSightDistance 0x402E20, arrowShootingRelated 0x404A10,
  returnSomeHeight 0x4FF990, getBuildingHeightForBuildingID 0x409DB0, recomputeUnitStandingHeight 0x52F0D0, Hoehen aus
  acquireShootTarget). Quellen in data/research/sichtformel_20261122/ (Dekompilate, Hoehentabelle aus dem Speicher 0x5BB910,
  Grundrisse aller 57 setzbaren Arten aus der wegkarte, Mauer-Probe).
- Gemessen 18:5x: setzeEinheit legt die Einheit auf die Feldecke (micro = Feld*8, Rest 0), Gelaendehoehe 8, Gebaeudehoehe 0.
- Abgleich (sichtformel_pruefen.py): Runde 1 59/59, Raster 216/216, Raster 18:15 205/216 - die 11 falschen: Ziel im Grundriss,
  Formel "frei", kein Treffer (Gegenprobe F). Negativlaeufe: Tabelle 0 -> 216/216 falsch; ohne Jaegerregel -> 1 falsch; Mitte
  statt Ecke -> 94 falsch (negativlaeufe.txt).
- Eigener Fehler 18:4x: Turmecken fuer niedrig gehalten (Tabellenwert 0); der Code gibt ihnen Turmhoehe + 10. Die Suche nach
  gestreiften Ecken hat es gezeigt, bevor es ins Blatt kam.
- Gegenproben mit Vorhersage VOR dem Lauf: gegenproben_vorhersage.json (34 Faelle: Schattenkante, schraeg, gestreifte Ecke,
  Farm Haus/Acker, Jaegerhuette direkt dahinter, Ziel im Grundriss). Widerlegung: eine falsche Vorhersage.
- Grenze: setzeGebaeude legt Mauern/Zinnen nur als flaches Gebaeudefeld (logik 0x8400, Hoehe 8) - Mauern nicht so testbar.
- Blatt: DD-Berichte/SAI/SAI_2026-11-22_sichtformel.html.
- 18:43 Daniel "Ja, laufen lassen". Lauf (sichtformel_lauf.py, frischer Sandkasten, 12 Plaetze, 700 Takte je Fall; Ergebnis
  gegenproben_ergebnis.jsonl, Ausgabe messungen/gegenproben_sichtformel_20261122.txt): Sicht 34/34 richtig (Bogenschuetze schiesst =
  Zustand 6), Treffer 32/34. Falsch: Jaegerhuette 1 und 2 Felder dahinter - er schiesst, trifft nicht. Code: Pfeilkollision
  (processEntityHitBuildingOrUnit) fragt returnSomeHeight(Feld, 0) -> Jaegerhuette Hoehe 40; nur die Sichtlinie (.., 1) laesst sie weg.
  Erster Lauf 18:45 brach nach 10 Faellen ab (keine freien Plaetze mehr) - die 10 stimmten alle, Datei
  gegenproben_ergebnis_abgebrochen_1845.jsonl; das Werkzeug behaelt jetzt je Platz sein Gebaeude.
- Offen: Pfeilbogen (Flughoehe je Feld) fuer "wird getroffen"; Sichtformel in den Kern (ersetzt flach-Liste); Hoehe (echte Mauern).

## Kern 129: Sichtformel in den Kern (Daniel 18:49 "gerne" auf "erst in den Kern")
Dateien: crates/samurai-kern/src/sicht.rs (neu, Nachbau wie services/sichtlinie_spiel.py), gruppe.rs (Karte-Schnittstelle um
logik/hoehe/geb_art/baum/geb_hoehe erweitert mit Vorgaben fuer Tests; SpielKarte liest sie aus dem Speicher: LogicLayer 0x1BF8368,
HeightLayer 0x1D32C38, OrganismLayer 0x1C6E798, Baumtabelle 0xF78F40, Gebaeudeart 0xF98606 + nr*0x32C, Hoehentabelle 0x5BB910 -
Adressen aus der Disassemblierung von returnSomeHeight, gegen die bekannten Kern-Konstanten LOGIK/GEB_EBENE gegengeprueft),
Rechner::linie_offen ruft sicht::schuss_frei; die Abkuerzung "erhoeht = sieht alles" und die flach-Liste fallen fuer die Sicht weg.
Reihenfolge: sicht.rs + Tests -> Karte -> Rechner -> Bauen -> DLL ablegen (cp -n, neue Nummer) -> Commit.
Messung: Rust-Tests mit den im Sandkasten gemessenen Faellen (Gegenproben A/C/D, Huetten-Raster, Feldecke wie gemessen); Negativlauf:
Hoehentabelle auf 0 -> Test rot. Grenze: im Kern stehen Einheiten in der Feldmitte (micro +4), weil eine laufende Einheit irgendwo im
Feld steht; gemessen ist nur die Ecke frisch gesetzter Einheiten.
Nicht angefasst: Python sicht.linie_frei/FLACH (andere Werkzeuge, Wegfuehrung) - eigener Folgepunkt; Pfeilbogen; Kern-Lauf (nur mit Daniels Ja).
Stand 18:58: gebaut. cargo test 141 gruen (neu: sichtformel_trifft_die_gegenproben_kern129 = alle 34 gemessenen Gegenproben,
huette_deckt_jeden_abstand_kern129 = Raster, ausbildungsplaetze_halten_keine_pfeile_auf_kern129). Negativlaeufe rot: Hoehentabelle 0,
ohne Jaegerhuetten-Regel (2 falsch), nur eine Blickrichtung (1 falsch). Adressen: LOGIK/GEB_EBENE wie bisher, Hoehe 0x1D32C38 wie
wegkarte, Art 0xF98520+0xE6 wie welt.rs, Tabelle 0x5BB910 per peek gelesen; Pflanzenebene/Baumtabelle UNGEPRUEFT (keine Baeume im
Sandkasten). Python: gruppenplan schreibt erhoeht/flach nicht mehr; test_pennerhof... prueft jetzt die Hoehentabelle; Modulkarte
nachgezogen (test_karte_laesst_nichts_aus war seit dem Commit von sichtlinie_spiel.py rot - eigener Fehler, behoben).
DLL: ucp/modules/villagestudio-0.1.0/samurai_kern_129.dll (Instanz team-liga). Kein Lauf ohne Daniels Ja.

## Lauf 129 (22.11. 18:59, Daniel "Ja, Lauf starten") und Kern 130
- Halt Takt 4336: Speertraeger 216 (Truppe 88, Ziel Ochsenkarren 88) verlor seit Takt 4232 jeden Takt 75 Leben im Brand des Nachbar-
  Ochsenkarrens 83 (gebaeude.txt: 83 bei (280,210) feuer 620), stand an der Nordseite von 88 - 104 Takte, 12.350 -> 4.550. Die Spur
  schrieb die Treffer Einheit 1 (Art 13) zu, die 84 Felder entfernt stand - Zuordnung in der Spur fuer Brandschaden falsch (offen).
  Mit der Sichtformel hat der Halt nichts zu tun (keine Schuetzen beteiligt).
- Ursache im Kern: (1) die Neuplan-Signatur kannte keinen Brand - es kam kein neuer Plan; (2) wer am Ziel steht, bekommt nur "greif an"
  (ab_hier) und bleibt an seiner Seite; (3) beim Aufgeben eines Ziels ("kein ueberlebbarer Plan") kam in diesem Takt kein Befehl.
- Kern 130: Signatur -6 = Mitglieder im Brand; im Brand zuerst LAUF an die geplante Seite, wenn sie nicht brennt; beim Aufgeben
  sicher_warten. Test angreifer_geht_aus_dem_brand_kern130 (Lage aus Lauf 129 nachgestellt); Negativlaeufe: jedes der drei Teile
  einzeln aus -> rot (kern130 / kern130 / kern80). cargo test 142 gruen.
- Kern 131: Spur nennt einen Nahangreifer nur, wenn er als Feind hoechstens 3 Felder entfernt steht (Test nahangreifer_nur_wenn_nah_kern130,
  Negativlauf rot). Der Kern selbst entscheidet nicht nach nahangreifer (nur Spur/Leitung lesen es). DLL samurai_kern_131.dll.

## Lauf 131 (22.11. 19:12, Daniel "Ja, Lauf starten") - Halt Takt 7356: TOD Speertraeger 218
- Gemessen (Spur ab Zeile 9883155, Kern-Log ab 1631565): 218 kaempfte ab ~6900 gegen Arbeiter 272 (Art 3, 20 je Takt, ~217 Zeilen),
  Pfeile 3000 von 188 (Takt 6953) und 3020 von 212 (Takt 7248): 12.500 -> 2.180. Truppe 86 bei Takt 7255 aufgeloest; danach fuehrte die
  alte Wegkette ihn weiter (Takt 7341 "am Wegpunkt (242,350) - weiter: Lauf (238,349), danach noch 16"), 26 Felder vor Bogen 212
  (238,322). Letzte Zeile Takt 7353 mit 2.180 Leben, bei 7356 nicht mehr im Lagebild. Kein Treffer in der Spur (starb zwischen zwei
  Aufzeichnungen), keine Fallgrube in der Naehe (gebaeude.txt).
- Sichtformel an der echten Karte (wegkarte 228..256 x 316..356, lauf131_karte_tod218.json): 212 sieht jede Stelle des Wegs (Ecke und
  Mitte) - die Sicht war nicht der Fehler.
- Vermutet, UNGEPRUEFT: (1) Taeter = Pfeil von 212 (3000 >= 2180); (2) die Wegkette einer aufgeloesten Truppe laeuft weiter, statt dass
  die neue Gruppe den freien Kopf uebernimmt; (3) der Kern rechnet Wegschaden als Durchschnitt (Schaden je Takt) - ein Kopf mit weniger
  Leben als ein Pfeil stirbt am ersten Treffer, das sieht der Durchschnitt nicht.
- Offen vor dem naechsten Lauf: (2) und (3) im Code nachlesen, belegen, beheben; Spur soll den Tod mit dem letzten Zielenden festhalten.
- Nachtrag 19:2x (gemessen): Takt 7255 Truppe 86 aufgeloest, im selben Takt plante die Hauptgruppe "1 Mitglieder ... [Gebaeude(15)]
  Rest-Leben 10154, Schaden 2346" (= 12.500 Leben) und gab 218 (Spur: 2.860 Leben) die Kette LAUF_DURCHSETZEN (242,350) +17 Wegpunkte.
  Der Plan galt also einem gesunden Kopf, die Kette bekam der verwundete - mit 2.860 reicht ein Pfeil (3000). Vermutung (2) aus der
  Liste oben ist damit ersetzt: nicht die alte Wegkette, sondern die neue Kette der Hauptgruppe fuehrte ihn in die Reichweite.
- Vorschlag Kern 132: jeder Kopf, der eine Kette bekommt, wird mit SEINEM Leben gegen den Schaden seines Wegs geprueft (laufkette_schaden je
  Kopf); traegt er weniger Leben als ein Treffer der Schuetzen auf dem Weg, meidet er ihre Reichweite ganz - sonst wartet er sicher.
- Ursache genauer (gelesen): die Kette ab Takt 7255 kam aus sicher_warten (aufgeloeste Truppe -> Rueckzugsort), laufkette_schaden rechnet
  den Weg im Mittel - ohne Vergleich mit dem Leben des Kopfes.
- Kern 132 (Daniel 19:17 "Ja, bauen"): Werte-Zeile "treffer <Schuetzenart> <Schaden>" aus tools/analysis/treffer_je_art.py (Spur 22.11.:
  Bogen gegen Speertraeger 3000, 200 von 261 Einzeltreffern; gegen Assassine 1200; gegen Sklave 75). Ein Kopf, den ein Treffer eines
  gesehenen Schuetzen toetet, laeuft nicht durchs Feuer: steht er sicher, bleibt er; sonst zum naechsten sicheren Punkt. Gilt in
  sicher_warten und fuer die Angriffskette. Test verwundeter_meidet_feuer_kern132 (2.860 Leben meidet, 12.500 laeuft), Negativlauf rot;
  Python-Test treffer_je_art_geht_an_den_kern_kern132. Grenze: die Angriffsketten-Stelle hat keinen eigenen Test (gleicher Baustein
  kette_fuer_verwundeten); fuer Armbrust (23), arab. Bogen (70) usw. fehlen Messpaare - dort keine Zeile, keine Wirkung.

## Daniel 19:24 (6 Punkte: "1. mach minimales grid 2. dann mache das mit allen 3. dann lese und messe 4. mache 5. Mache 6. danach teste alles")
- Punkt 1 gemessen 19:2x (cargo test --release rasterzeit -- --ignored, echte Runde Probe 42 Takt 1769, 6 Koepfe, je 3 Laeufe):
  Raster 4: 9,5-10,2 ms je Plan; Raster 2: 36,6-37,9 ms; Raster 1: 167,5-179,2 ms. Raster 2 und 1 waehlen dasselbe Ziel und denselben
  Sammelpunkt (171,253). Im Lauf 131 (Raster 4): Plan Mittel 6,3 ms / hoechstens 12,8 ms, Verteilung Mittel 8,6 ms / hoechstens 170 ms
  (bis 18 Planungen je Takt) - mit Raster 1 rund das 17-Fache, Verteilung um 3 s je Takt. Entscheidung bei Daniel.
- 19:2x Daniel "Raster 1 beschleunigen". Gemessen (rasterzeit, Probe 42): ohne Sichtpruefung Raster 1 immer noch 143-145 ms (mit 168-172)
  - die Sicht kostet nur ~15 %; die Zeit steckt in den Feldkosten der Wegsuche (Feuer je Feld ueber alle Schuetzen, Brand, Nahkaempfer,
  je Menge getoeteter Schuetzen neu). Eine einzelne Laufkette auf Raster 1: 118 ms (Raster 4: 7 ms, Raster 2: 24 ms) - und sie fand
  keinen Weg zum Gebaeudefeld. Meine Vermutung "die Sicht frisst die Zeit" war falsch.
- Vorschlag (wartet auf Daniel): Entscheiden auf Raster 4, Stehen feldgenau - jeder Punkt, an dem ein Kopf steht oder wartet
  (Angriffsseite, Sammelpunkt, Rueckzugsort, Fernkampf-Stand, sicherer Punkt), wird im Umkreis von wenigen Feldern auf das Feld mit dem
  wenigsten Feuer verschoben (kleiner Suchrahmen, wenige Millisekunden). So steht er wirklich im Schatten hinter einer Huette.
- 19:47 Pruefer (Opus, unabhaengig, nur Plan + Code + Messwerte) - von mir nachgeprueft: (1) die Laufketten-Messung 118 ms ist UNGUELTIG -
  Ziel war die Mitte des Kornspeichers (224..227 x 304..307), alle Nachbarn Gebaeude, die Suche scheiterte und durchsuchte den ganzen
  Rahmen; (2) Probe 42 hat 7 Koepfe, nicht 6 (mein Fehler); (3) jede Planung legt einen neuen Rechner an und leert wege/kosten_je
  (gruppe.rs 1105-1106, 1989) - takt-weites Merken traefe nur Sicht/Feuer-Quellen (~15 %). Weitere Funde (ungeprueft uebernommen):
  Gruppe steht auf ~7x7 Feldern, Platzbedarf fehlt im Plan; Sicht im Betrieb an der Feldmitte, gemessen an der Ecke; Schatten bricht bei
  2 Feldern Schuetzenzug, neu_ab_feldern 8; Wegsuche liest die Richtungs-Bits nicht; viele Wegpunkte bei Raster 1; still veraenderte
  Werte (ziel_feld im Gebaeude, Kern-75-Sperre, Brand-/Nahkampf-Abstand, fern_stand 6.889 statt 529 Stellen); keine Zeitfrist.
- Gegenvorschlag des Pruefers: zuerst den Huetten-Schatten-Test (mit Platzbedarf, Feldmitte) als Gegenprobe, ob Raster 1 Entscheidungen
  aendert; dann eine Feuerkarte je Takt als einfache Tabelle fuer alle Rechner; Entscheidungen auf Raster 4 mit Kosten aus der feinen
  Karte, Stand-/Wartepunkte feldgenau in +-6 Feldern mit Platzbedarf; feste Frist mit Rueckfall. Weicht von Daniels "Raster 1
  beschleunigen" ab - Frage an Daniel.
- 19:5x Schatten-Vergleich (Test schatten_vergleich_kern133, Vorhersage vorher committet c5a00642; Ergebnis schatten_vergleich_ergebnis.txt):
  72 Lagen (4 Huettenseiten x 6 Schuetzenlagen x 1/3/7 Koepfe), 50 mit einem Schritt auf das Gebaeude (22 Plaene jagen nur Schuetzen).
  Feuer am Stand: Raster 1 besser in 14, schlechter in 0; Stand = bestes Kantenfeld: Raster 4 in 34, Raster 1 in 48 von 50.
  Feuer ueber den Platzbedarf der Gruppe: Raster 1 besser in 13, SCHLECHTER in 37 - der feine Stand ist ein Schattenfeld, die Gruppe
  drumherum steht im Feuer (Pruefer-Fund 4 bestaetigt, Vorhersage 2 bestaetigt). Zeit je Plan: Raster 4 Mittel 4,1 / max 11 ms,
  Raster 1 Mittel 46,8 / max 146 ms (Vorhersage 3 bestaetigt).
  Folge: Raster 1 allein macht die Gruppe nicht sicherer; der Stand muss nach dem Feuer ueber den ganzen Platzbedarf gewaehlt werden.

## Kern 134 - Feuer am Platz der Gruppe (22.11.2026, Daniel 19:54 "Ja, so bauen")

Gebaut: `feuer_platz` (gruppe.rs) - der Stand kostet das Feuer aller Schuetzen, die eines der n naechsten begehbaren Felder um den Stand
sehen (n = Koepfe, bei gleichem Abstand die weniger beschossenen). Gilt in der Wegsuche (Arbeit am Ziel) und in `simulieren`.
Erster Versuch mit dem ganzen dicht_r-Quadrat brach `gruppe_greift_von_der_seite_an_die_kein_schuetze_sieht` (das Quadrat hat 2 Felder
Sammel-Rand und reicht ueber die Schattenkante: jede Seite sah gleich viel Feuer) - verworfen.
Annahme, UNGEMESSEN: die Koepfe stehen so dicht um ihren Stand. Im Sandkasten nachzumessen (offen).

Tests: 145 gruen (`cargo test --release`), neu `platz_der_gruppe_reicht_ueber_die_schattenkante_kern134`; Negativlaeufe in
`data/research/sichtformel_20261122/negativlauf_kern134.txt` (n = 1 -> neuer Test rot; Quadrat -> Seiten-Test rot).

Schatten-Vergleich neu (`cargo test --release schatten_vergleich -- --ignored --nocapture`, 72 Lagen, Rechner ohne Spiel), Ergebnis
`schatten_vergleich_ergebnis_kern134.txt`, gezaehlt mit `python auswerten_schatten.py <datei>`:
- Feuer fuer die Gruppe nach Kern-134-Modell: Raster 1 besser in 4, schlechter in 1, gleich in 45 Lagen; Summe 1.320 gegen 1.500 (Raster 4).
- Rest-Leben des besten Plans (das, was der Plan selbst optimiert): Raster 1 besser 10, schlechter 10, gleich 30; Summe +1,2 %.
- Plaene gefunden: Raster 1 in 58, Raster 4 in 50 Lagen. Rechenzeit je Lage im Mittel 51,1 ms gegen 8,7 ms (etwa 6-fach).
- Altes Mass (Feuer gemittelt ueber das dicht_r-Quadrat): Raster 1 schlechter in 40 von 50 - dieses Mass zaehlt den Sammel-Rand mit.
- Raster 1 schlechter trotz feinerem Raster, z. B. Huette Nord, Schuetzen O15+N15, 7 Koepfe: Stand (104, 99) Feuer 120, Rest 39.785
  gegen Raster 4 Stand (98, 98) Feuer 60, Rest 54.260. Ursache offen: die Wegsuche bewertet mit `kosten`, der Plan mit `simulieren` -
  zwei verschiedene Rechnungen (Vermutung, nicht gemessen).

### Ursache "Raster 1 plant in 10 Lagen schlechter" (22.11.2026 20:05-20:20, Daniel "Ja, Ursache suchen")

Ergebnis: kein Fehler von Raster 1, sondern zwei Fehler meiner Messung.
1. Die Stand-Spalten (Feuer/Platz/Gruppe) zaehlten Schuetzen mit, die der Plan vorher getoetet hatte (Huette Nord O15+N15, 7 Koepfe: Raster 1
   toetet beide Schuetzen, die "120 Feuer am Stand" gab es nicht). Berichtigt (tot_g).
2. Rest-Leben ist nicht das, was der Plan optimiert, und jedes Raster bewertet sich mit seiner eigenen Feuerkarte. Raster 4 zaehlt den
   letzten Schritt in die Zielzelle nicht - beim Schuetzen 51 sechs Felder Anlauf unter Beschuss gratis.
Nachbewertung: beide Plaene mit derselben feldgenauen Rechnung bis direkt ans Ziel (Test schatten_vergleich_kern133, Spalten Fein/WertFein;
Ergebnis schatten_vergleich_ergebnis_kern134_fein.txt; `python auswerten_schatten.py <datei>`). Gegenprobe der Nachrechnung: fuer Raster 1
trifft sie die eigene Vorhersage des Kerns in allen 50 Lagen genau.
- Planwert fein: Raster 1 hoeher in 42, niedriger in 4, gleich in 4 von 50 Lagen. Die 4: 1 Kopf, Schaden 0, 12 Takte laenger (Raster 4
  laeuft in der Nachrechnung ab der Zellmitte statt vom echten Start los).
- Schaden fein, Summe ueber 50 Lagen: Raster 4 1.172.124, Raster 1 656.272 (-44 %).
- Eigene Vorhersage weicht von der feinen ab: Raster 4 in 30 Lagen, Raster 1 in 0.
Annahmen, UNGEMESSEN: wo das Spiel die Einheiten beim Angriff hinstellt (Nachrechnung laeuft gerade aufs Ziel zu); 1 Kopf je Feld am Stand
(Daniel 20:05: Einheiten stapeln sich - Dichte 1,4 je Feld steht schon in den Werten, Messung im Sandkasten offen). Alles ohne Spiel.

### Kern 135/136 - wie dicht steht die Gruppe am Arbeitsplatz (22.11.2026 20:05-20:35)

Daniel 20:05 "was wenn ... sich einheiten auf einen punkt stacken?", 20:15 "Ja, beides", 20:23 "Du kannst beliebig viele einheiten auf ein
feld", 20:25 "wenn du die gruppengroesse auf 1 laesst dann sind sie alle auf dem selben ziel", 20:27 "du weisst auch durch messungen ganz
genau wann sie wie aussplitten".
- Kern 135: Platz nach der Sammel-Dichte 1,4 - ueberholt durch 136.
- Messung (Sandkasten, `stapel_messen`, data/research/stapel_20261122/): ein GEMEINSAMER Befehl verteilt 1 je Feld (ergebnis.jsonl) - mein
  erster Schluss "sie stapeln sich nicht" war ein falscher Messweg (der Kern gibt je Einheit einen eigenen Befehl).
  Je Einheit ein eigener Befehl (ergebnis_einzeln*.jsonl, ergebnis_grenze.jsonl): Feld am Gebaeude 3-9 Speertraeger in 9 von 9 Faellen auf
  EINEM Feld, auch den ganzen Angriff ueber (bis 423 Takte); 10 in 2 von 3; 11-12 in 0 von 7, dann Median 2,4 je Feld. Freies Feld: 3-12 in
  5 von 5 auf einem Feld, 13 in 1 von 2, 14-30 verteilt. Paket oder Einzelsendung aendert nichts (20 Mann: 20 gegen 18 Felder).
- Kern 136: Werte-Zeilen stapel_max 9 und dichte_stand 2,4 (gruppenplan.py, vom Test aus den Messdateien nachgerechnet).
Offen, UNGEMESSEN: andere Einheitenarten; der Weg des Kerns (Auftragsring) statt des Befehls `angriff` im Sandkasten; ein Angriffsbefehl
aus Abstand (Raster 4 laesst die Gruppe eine Zelle vor dem Ziel stehen) - stapeln sie dann auch?

### Kern 137 - Raster 1 schneller, gleiche Plaene (22.11.2026 20:44-20:52, Daniel 20:44 "Ja, Raster 1")

Gemessen (cargo test --release rasterzeit -- --ignored, Probe 42 Takt 1769, je Plan; Zeitmesser voruebergehend im Kern):
Raster 1 vorher 192 ms - Wegsuche 200 ms (37 Suchen, 334.954 Schritte), darin Feldkosten 119 ms, Feuer je Feld 97 ms (25.078 Felder),
Sichtlinien 77 ms (112.930). Platz-Bewertung (Kern 134) kostete 32 ms je Plan (Probelauf ohne sie: Raster 4 10 statt 42 ms).
Geaendert (Entscheidungen gleich: 72 von 72 Lagen des Schatten-Vergleichs zeichengleich, Test geteilte_sichtlinien_aendern_den_plan_nicht):
Platz Ring fuer Ring; Sichtlinien je Takt in der Karte geteilt (SpielKarte entsteht je Takt neu); Feldkosten und Zielzellen als Tabellen.
Ergebnis (rasterzeit_geteilt, 5 Plaene auf derselben Karte): Raster 4 15,6 / dann 7,2 ms; Raster 1 168 / dann 91 ms.
Folge: Lauf 131 rechnete bis 18 Plaene je Takt - mit Raster 1 waeren das bis rund 1,6 s je Takt (gerechnet, nicht im Spiel gemessen).
Raster 1 bleibt aus (Werte zelle 4) - Entscheidung bei Daniel.

### Kern 138 - Raster 1 im Korridor (22.11.2026 20:53-21:10, Daniel 20:53 "Ja, Korridor")

Vorhersage vorher: data/research/sichtformel_20261122/korridor_vorhersage.md. Gemessen:
- Entscheidungen (Schatten-Vergleich, 72 Lagen, korridor_ergebnis.txt, Planwert fein nachbewertet gegen volles Raster 1): K1 (Streifen 1
  grobe Zelle zu 4 Feldern) gleich in 56, niedriger in 2, hoeher in 0 von 58; K2 ebenso; Raster 4 niedriger in 42 von 50. Alle finden
  dieselben Plaene. Vorhersage 1 bestaetigt.
- Zeit (rasterzeit_geteilt, Probe 42, 5 Plaene auf derselben Karte): erster Bau des Korridors war LANGSAMER als volles Raster 1 (130 gegen
  87 ms - Vorhersage 2 widerlegt): grober Weg mit leerem Rechner je Suche 94 ms, Streifen per Mengen-Abfrage. Behoben: Feuer je Feld in der
  Karte geteilt (Schluessel = Schuetzen, Melder, Beschiesser, Werte ohne Zellgroesse), Streifen als Raster. Danach je Plan erster / weitere:
  Raster 4 16 / 3,4 ms; volles Raster 1 163 / 54 ms; K1 112 / 29 ms; K2 129 / 34 ms. Entscheidungen danach unveraendert (72 von 72).
- Eingeschaltet: gruppenplan.py KERN_ZELLE 1, KORRIDOR (4, 1) -> Werte-Zeilen "zelle 1", "korridor 4 1"; ARBEITER_R aus der halben Zelle
  (3,5 statt 5). Tests korridor_aus_den_werten_plant_wie_volles_raster_1_kern138, test_kern_plant_feldgenau_im_korridor_kern138,
  Negativlaeufe in negativlauf_kern134.txt.
Offen, UNGEMESSEN: Rechenzeit im Spiel (Lauf 131 rechnete bis 18 Plaene je Takt; mit K1 gerechnet bis rund 0,6 s, im Mittel nicht
gemessen); der erste Plan je Takt (112 ms) traegt die Sichtlinien und das Feuer neu, weil die Spielkarte je Takt neu entsteht.

## Lauf 132 (22.11. 21:06, Daniel 21:05 "Ja, Lauf starten") - Kern 138, Halt Takt 4847

- Rechenzeit (waechter-Zeilen ab Kern-Log 1640230): hoechstens 226 ms in einem Aufruf, im Mittel 7,4 ms je Aufruf (500 Aufrufe bis Takt
  4421) - Raster 1 im Korridor ist im Spiel tragbar. Werte im Spiel: zelle 1, korridor 4 1, stapel_max 9, dichte_stand 2.4 (gelesen).
- Halt: UNERWARTETER SCHADEN, Speertraeger 218 bei (218, 230) -20 von Arbeiter 277 (Art 3, Arbeitsplatz Gebaeude 76), Plan sagte 0.
  277 lief ab Takt 4634 zu seinem Arbeitsfeld (216, 228) und stand dort ab 4778. Plan 4819: Schaden 241 (Arbeiter gezaehlt); Plaene
  4829 und 4844: 0. In Takt 4829 bekam 218 am Sammelpunkt (218, 233) nur "Angriff auf Gebaeude 100" (+0 angehaengt): ab_hier strich
  den Stand-Wegpunkt, weil er naeher als sammel_r lag; das Spiel stellte 218 an die naechste Kante.
- Kern 139: der letzte Wegpunkt vor einem Angriff (der Stand, Kern 57) faellt nur weg, wenn die Einheit genau auf ihm steht
  (Test stand_bleibt_auch_nah_am_sammelpunkt_lauf132_kern139; Negativlauf rot). ARBEITER_R zurueck auf 5 (Kern 138 hatte ungemessen 3,5).
- Gemessen im Sandkasten (stapel_messen arbeiter, data/research/stapel_20261122/arbeiter_reichweite.jsonl): Holzfaeller an seiner Huette,
  Speertraeger still in 1/2/3/4/5/6/8 Feldern waagerecht: Kampf bei 1 und 2, nichts bei 3 bis 8 (je 500 Takte). Speertraeger laeuft von 6
  auf 2 bzw. 3 heran: Kampf in allen 3 Proben (bei Ziel 3 wurde der kleinste Abstand 2). Takt-Protokoll (tick_arbeiter_anlauf3.txt):
  der Arbeiter schaltet in Takt 15306 auf Angriff (106), der laufende Speertraeger erst 15310 - der Speertraeger wehrt sich; erste
  Treffer beider im selben Takt 15306.
- Offen (Daniel 21:11): Tempo je Gelaendeart (Pech, Sumpf) ist im Kern nicht drin; Verfolgung (Arbeiter laufen hinterher bzw. zu
  ihrem Arbeitsfeld - das Laufziel steht im Lagebild) auch nicht. ARBEITER_R 5 bleibt als Spielraum dafuer, bis das gebaut ist.

## Lauf 133 (22.11. 21:16) - Kern 139, Halt Takt 7737 - und Kern 140: Waechter statt Einzel-Fixes

Daniel 21:18 "der eine speertraeger links macht halt literally nichts mehr und der daneben laeuft hin und her ausserdem ruckelt das spiel";
21:20 "was ist jetzt die loesung dass solche bugs bei einheiten nie wieder passieren?"; 21:24 "ja und einen lauten alarm es wird instant
pausiert du loest das problem nachhaltig ... [Pruefstand] bisher dein staerkster punkt"; "Ja, so bauen".
Gemessen (Kern-Log ab 1644834, Spur ab 9958461, Wegkarte am stehenden Spiel bei Takt 7737):
- Rechenzeit: hoechstens 571 ms in einem Aufruf (Takt 7414), Mittel 11 ms; ein Spieltakt dauerte im Lauf im Mittel 11 ms (takt_ms_mittel) -
  das Spiel laeuft im Lauf ungebremst, ein fester "Spieltakt" als Mass fuer Waechter 4 existiert so nicht. OFFEN, Frage an Daniel.
- Speertraeger 219: von Takt 4079 bis 7719 183-mal derselbe Laufbefehl auf (180, 330); das Feld hat Wegnetz 0 und Gebiet 0 (unbetretbar).
  219 stand unveraendert bei (192, 342). Ursache: ziel_feld gab ohne betretbares Feld in der Zelle die Mitte zurueck - bei Zelle 1 hat die
  Zelle nur dieses eine Feld.
- Speertraeger 218: von Takt 2040 bis 6117 bei (274, 217), 6 Felder vor dem Sammelpunkt (280, 211) (begehbar, Wegnetz 255); "kommt seit 50
  Takten nicht naeher - neuer Weg" 80-mal, ein neuer Befehl nie. Ursache OFFEN (Feld (274, 217) hat Wegnetz 30). Dieselbe Meldung kam in
  Lauf 131 (Raster 4) 142-mal, Lauf 132 105-mal, Lauf 133 178-mal - das Problem ist aelter als Raster 1.
- Speertraeger 215: Ketten mit 33-39 Wegpunkten, 1-3 Felder auseinander (wegpunkte setzte an jeden Knick des feinen Wegs einen).
  Meine Vermutung "Sammelpunkt springt" war falsch.
Kern 140:
- ziel_feld: ohne betretbares Feld in der Zelle das naechste betretbare im Umkreis sammel_r.
- wegpunkte: ein Wegpunkt nur dort, wo die gerade Linie zum naechsten Punkt nicht betretbar oder gefaehrlicher ist als die Wegzellen
  dazwischen; hoechstens wegpunkt_abstand. Gilt fuer jedes Raster.
- Waechter 1 BEFEHL ABGELEHNT: Einheit sieht beim Nachsehen aus wie beim Befehl und folgt nicht -> Halt (beim ersten Mal).
- Waechter 2 KEIN FORTSCHRITT: Einheit bzw. Welle kommt neu_nach Takte nicht naeher -> Halt (vorher: still neuer Weg / Sperre).
- Waechter 3 ZIEL SPRINGT: Laufziel springt zum zweiten Mal zurueck aufs vorletzte -> Halt. Die Grenze 2 ist eine eigene Wahl.
- Tests: 152 gruen; Negativlaeufe 1-5 in data/research/sichtformel_20261122/negativlauf_kern134.txt (4 und 4b waren hohl bzw. am
  Testaufbau gescheitert, 4c greift). Nebenfund: laufkette gibt ohne Weg einen geraden Laufbefehl durchs Hindernis zurueck - OFFEN.
Offen: Waechter 4 (Rechenzeit), Pruefstand im Sandkasten als Tor vor jedem Lauf, Ursache 218, Gelaende-Tempo, Verfolgung.

### Kern 141 - Waechter 4 RECHENZEIT (22.11.2026 21:41, Daniel "Normal (40)" -> "nah mach doch lieber 100")

- Gemessen im Sandkasten (data/research/stapel_20261122/taktdauer.json; tempo setzen, 3 x 8 s Wanduhr gegen Takte): Tempo 40 -> 25,0 ms
  je Takt, 90 -> 11,0 ms, 100 -> 10,0 ms - der Tempowert ist die Zahl der Takte je Sekunde. Die Laeufe laufen mit tempo=100
  (Startzeile Lauf 133). Meine Aussage "das Spiel laeuft im Lauf ungebremst" war falsch.
- Tempo-Adresse 0x01FE7DD8 am Spiel geprueft: 40 gesetzt -> 40 gelesen, 100 -> 100.
- Waechter 4: Kern-Aufruf laenger als 1 s / Tempo -> HALT "RECHENZEIT ..." (nur im laufenden Takt, nur mit Werte-Zeile halt).
  Test rechenzeit_laenger_als_ein_takt_kern141, Negativlauf rot.
- Was er ausloesen wird (gemessen aus "Plan neu"/"Verteilung"-Zeilen, Summe je Takt): Lauf 131 (Raster 4) 1.294 Takte mit Planung, davon
  509 ueber 10 ms (39 %), 67 ueber 50 ms, hoechster 173 ms, Median 7,3 ms; Lauf 133 (Raster 1 Korridor) 1.258 Takte, 1.083 ueber 10 ms
  (86 %), 57 ueber 50 ms, 33 ueber 100 ms, hoechster 248 ms, Median 22,0 ms. Der Kern hat also noch nie in einen Takt bei Tempo 100
  gepasst - auch nicht mit Raster 4. Mit Waechter 4 haelt jeder Lauf beim ersten groesseren Plan.
- Offen (Vorschlag an Daniel): Planung aus dem Spiel-Takt herausnehmen (eigener Rechen-Thread auf einer Kopie der Lage; der Takt holt nur
  fertige Plaene ab).

### Kern 142 - nur neu planen, wenn sich etwas aendert, das der Plan benutzt (22.11.2026 21:49, Daniel "warum eigener thread?" / "ja mach")

- Gemessen (Kern-Log Lauf 133 ab Zeile 1644834, "Plan neu"-Zeilen je Gruppe, Ergebnis ohne die Taktzahlen verglichen): 1.758 Plaene, davon
  1.170 (67 %) mit demselben Ergebnis wie der Plan davor fuer dieselbe Gruppe; 19,3 s von 29,9 s Rechenzeit. Von diesen 1.170 hatten 1.069
  keine Zeile der Gruppe im selben oder vorigen Takt (kein sichtbarer Ausloeser), 367 kamen 1 Takt nach dem vorigen Plan.
- Gelesen (Code + Werte im Spiel: sicht 0, nah_reichweite 25, sammel_r 6): zwei Ausloeser waren breiter als das, was der Plan benutzt -
  (1) Beschuss (Kern 127): jeder Zielwechsel eines Schuetzen auf ein Mitglied; der Plan benutzt das nur bei sicht > 0 (quellen_von);
  (2) eigene Hilfe (Kern 113): jede eigene Einheit im Umkreis 25 um ein Mitglied; der Plan teilt das Feuer nur im Umkreis sammel_r um
  den Stand. Kern 142 stellt beide darauf ein und schreibt vor jedem Plan "neu planen - Grund: ..." (sig_grund).
- NICHT gemessen: wie viele der 1.069 stillen Plaene auf diese zwei Ausloeser gingen (das Protokoll nannte bisher keinen Grund) - der
  naechste Lauf zeigt es mit den Grund-Zeilen. Weitere Kandidaten, unveraendert: Nahkaempfer in der Naehe (Arbeiter im doppelten
  Radius), erzwungene Plaene ("Sammelpunkt liegt in Gefahr - plane neu" plant jeden Takt neu, solange der Plan denselben Punkt waehlt).
- Geaenderte Erwartung im Test unterstuetzung_kommt_dazu_kern113: ein Helfer neben dem Mitglied, aber fern vom Stand, loest keinen
  Plan mehr aus; am Stand weiter ja. Tests 155 gruen, Negativlaeufe 1 und 2 rot (1 beim ersten Versuch nicht angewendet, wiederholt).

### Messlauf 134 / 134b und Kern 143/144 (22.11.2026 21:56-22:15, Daniel "Ja, Messlauf")

- Kern 143: Werte-Zeile rechenzeit_nur_melden (nur ueber SAMURAI_RECHENZEIT_NUR_MELDEN=1 des Laufs) - der Rechenzeit-Waechter schreibt
  "rechenzeit tick ..." statt anzuhalten. Lauf 134 (erster Versuch): die Variable kam beim Lenker nicht an (WMI startet ihn mit frischer
  Umgebung, shc._starte_lenker schreibt nur ausgewaehlte set-Zeilen) - Halt Takt 442 RECHENZEIT 39,8 ms. Behoben (Commit 30ced2a6).
- Lauf 134b: Werte im Spiel geprueft (zelle 1, korridor 4 1, rechenzeit_nur_melden 1). Halt Takt 456: KEIN FORTSCHRITT Einheit 215, 217,
  219 - FEHLALARM des Waechters 2: Spur 215 (174,103) -> (171,103) in 50 Takten, Laufziel (169,111); der Weg fuehrt zuerst um ein
  Hindernis, die Luftlinie zum Sammelpunkt (273,289) wird dabei nicht kuerzer. Bis dahin: 13 Plaene, 15 Aufrufe ueber 10 ms (12,2 bis
  131,4 ms, Median 28,5 ms); Gruende: 11 von 13 "erzwungen" - zu grob.
- Kern 144: Fortschritt beim Sammeln = Luftlinie ODER Restweg entlang der gegebenen Wegpunkte (restweg) wird kuerzer; ein um mehr als
  sammel_r laengerer Restweg zaehlt von dort, ohne die Uhr zurueckzustellen. Test umweg_ist_fortschritt_messlauf134b_kern144 (Mulde, Zelle
  1), Negativlauf rot. Zwei Zwischenfassungen fielen an bestehenden Tests durch (Uhr-Neustart je Kette; nur Restweg) - verworfen.
  Jede der 7 Stellen, die einen Plan erzwingt, nennt ihren Namen in der Grund-Zeile.
- Nebenfund: bei Zelle 4 gilt eine Zelle mit einer 1 Feld dicken Wand als frei (mehr als die Haelfte begehbar) - der Weg geht hindurch.
- Offen: Messlauf mit Kern 144 wiederholen (Gruende und Zeiten ueber die Partie), Pruefstand, Ton am Kern, Ursache 218, eigener Thread.

### Messlauf 135 (22.11. 22:12, Kern 144) - Halt Takt 578, Kern 145

- Werte im Spiel geprueft (zelle 1, korridor 4 1, rechenzeit_nur_melden 1). Die drei Speertraeger aus 134b liefen durch (Umweg-Fix wirkt).
- Halt Takt 578: KEIN FORTSCHRITT Einheit 214 bei (175, 103) - wieder FEHLALARM: Spur 214 (170,103) Takt 504 -> (175,103) Takt 573,
  ein Feld je 14-19 Takte, Laufziel (196,128). Sie lief waagerecht; Luftlinie und Restweg zaehlen in Schachdistanz (groessere der beiden
  Richtungen) und blieben 50 Takte gleich.
- Kern 145: beim Sammeln ist Fortschritt auch jeder Ortswechsel - festhaengend ist nur, wer neu_nach Takte auf demselben Feld steht und
  nicht am Punkt ist. Test waagerecht_laufen_ist_fortschritt_messlauf135_kern145, Negativlauf rot. Der echte Stillstand (Test
  kein_fortschritt_haelt_an_lauf133_kern140: tritt auf der Stelle) haelt weiter an.
- Nicht abgedeckt: eine Einheit, die zwischen zwei Feldern hin und her zuckt (zaehlt als Bewegung).

### Messlauf 136 (22.11. 22:16, Kern 145) - Halt Takt 2134, Messergebnis

- Werte im Spiel geprueft (zelle 1, korridor 4 1, rechenzeit_nur_melden 1). Kern-Log ab 1654818, Spur ab 10001353.
- Gruende der 153 Plaene bis Takt 2134 ("neu planen - Grund", gezaehlt mit sort | uniq -c): Sammelpunkt in Gefahr 71; Feind gezogen 29;
  kein Plan (erster Plan einer Gruppe) 24; Nahkaempfer in der Naehe 14; Mitglieder geaendert 6; eigene Hilfe am Stand 3; Ziel aufgegeben
  3; Ziel oder Mitglieder 2; Mitglieder geaendert + Feind gezogen 1. Beschuss kam nicht mehr vor (Kern 142).
- Rechenzeit: 197 Kern-Aufrufe ueber einem Takt (10 ms), Median 31,9 ms, groesster 197,9 ms, zusammen 8,3 s in 2.134 Takten (21,3 s).
- Halt Takt 2134: KEIN FORTSCHRITT Assassine 201 bei (166, 179), Sammelpunkt (218, 233). Spur 201: 25 Schritte zu 16 Takten je Feld
  (Werte tempo 16,03), dann 37, 41, 47, 47 Takte je Feld. Gelaende am stehenden Spiel gelesen (wegkarte): bis (164, 172) Hoehe 8, dann
  9, 14, 21, 23, 27, 39, 43, 58 - ein Hang. Bergauf braucht die Assassine das 2,3- bis 2,9-Fache; der Waechter (50 Takte ohne
  Ortswechsel) schlug an, als ein Schritt laenger als 50 Takte dauerte. Der Kern rechnet ueberall mit 16 Takten je Feld
  (Daniel 21:11: "abhaengig davon wie schnell unsere einheit ist ... und dem terrain").
- Offen: (1) "Sammelpunkt in Gefahr" plant jeden Takt neu, solange der Plan denselben Punkt wieder waehlt - groesster einzelner Ausloeser;
  (2) Tempo je Gelaende (Hang) messen und in Plan und Waechter einrechnen; (3) eigener Rechen-Thread; (4) Pruefstand; (5) Ursache 218.

### Kern 146 - Plan (22.11. 22:27, Daniel 22:21 "Ja, Schleife zuerst")

Ursache (gelesen und im Messlauf 136 nachgezaehlt, Kern-Log ab 1654818, Spur ab 10001353):
- Truppe 54 (1 Speertraeger) stand auf ihrem Sammelpunkt (222, 354) und wartete. Bogenschuetze 189 lief von (238, 319) nach (238, 320)
  (Spur Takt 694): Abstand 38,5 -> 37,6 Felder, Gefahrenweite 38 - der Punkt lag in Gefahr. Kein Schaden im Plan (ausserhalb der Schussweite).
- simulieren legt den Sammelpunkt auf die letzte sichere Zelle des Weges; liegt schon die erste Zelle (der eigene Standort) in Gefahr,
  bleibt es der Standort. Die Pruefung im Sammeln ("liegt jetzt in Gefahr - plane neu") loescht dann jeden Takt die Signatur, der neue Plan
  liefert denselben Punkt: 12 Plaene in den Takten 695-706 (je rund 25 ms), bis die Sichtlinie abriss. Gezaehlt: 71 Zeilen "plane neu",
  davon 26 Truppe 54 (grep -c, sort | uniq -c).
- Dieselbe Regel gibt es fuer den Rueckzugsort schon geloest (heim_neu, Kern 80/81: naechster sicherer Punkt, sammel_r Felder hinter der
  Grenze, gemessen an 63 Verschiebungen um je ein Feld).

Aenderung (nur crates/samurai-kern/src/gruppe.rs und lib.rs VERSION):
1. Rechner::sicher_hinter_grenze(p, rand): der Kern von heim_neu als eine Stelle (naechster sicherer Punkt, rand Felder hinter der Grenze);
   heim_neu ruft sie. Die Suchweite max(2 x sammel_abstand, 30) steht bisher an 4 Stellen - eine Funktion sicher_max().
2. simulieren: liegt der gewaehlte Sammelpunkt selbst in Gefahr (sammel_gefahr), nimmt der Plan sicher_hinter_grenze (je Rechner einmal
   gemerkt). Gibt es keinen sicheren Punkt, bleibt der Standort.
3. Pruefung im Sammeln: je Gefahr am Punkt hoechstens ein erzwungener Plan (Feld gefahr_geplant); kennt der Plan die Gefahr schon (in
   diesem Takt gerechnet) und hat keinen sicheren Punkt, wird nicht noch einmal geplant. Auch der bisher stumme Fall (Plan hat einen
   anderen, ebenfalls gefaehrdeten Punkt) plant einmal neu.

Messung je Punkt (mit Negativlauf):
- Test A (Muster Messlauf 136): 1 Speertraeger am Sammelpunkt an der Grenze, Schuetze rueckt 1 Feld nach (unter neu_ab_feldern). Erwartet:
  genau 1 neuer Plan in 12 Takten, neuer Sammelpunkt ohne Gefahr und mindestens sammel_r hinter der Grenze, Laufbefehl dorthin. Negativlauf:
  Punkt 2 zurueck -> rot.
- Test B (kein sicherer Punkt in der Suchweite): genau 1 erzwungener Plan, danach Ruhe. Negativlauf: Punkt 3 zurueck -> rot (jeden Takt).
- heim_neu: bestehender Test Kern 81 bleibt gruen (gleiche Rechnung, jetzt ueber die gemeinsame Funktion).

Risiken / nicht angefasst:
- Der neue Punkt liegt abseits des Weges; "liegt nicht auf dem neuen Weg" (Probe 49) kann ihn bei einem neuen Plan waehrend des Weglaufens
  noch einmal verlegen - im Test A mitgeprueft (kein Flackern ueber 12 Takte).
- sicherer_punkt sucht nach Abstand, nicht nach Weg (wie beim Rueckzugsort): ein Punkt hinter einer Mauer bleibt moeglich - nicht geaendert.
- Nicht angefasst: Hang-Tempo, eigener Rechen-Thread, Pruefstand, "kein Plan" plant jeden Takt (24 Plaene im Messlauf 136).

### Kern 146 - gebaut (22.11. 22:50); der Plan oben wurde beim Bauen in drei Punkten geaendert

Berichtigung meiner Zahl von 22:21: "71 von 153 Plaenen = Endlosschleife" stimmte so nicht. Nachgezaehlt
(python data/research/sichtformel_20261122/messlauf_auswerten.py data/research/sichtformel_20261122/messlauf136_kernlog.txt, Ausgabe in
messlauf136_auswertung.txt): von den 71 erzwungenen Plaenen kam 22-mal derselbe Punkt wieder (die Schleife, Truppe 54), 41-mal wechselte
der Punkt im Takt danach, 8-mal geschah nichts. 46 der 48 Wechsel gingen 1 bis 5 Felder weit - der Sammelpunkt lag auf der letzten
sicheren Zelle des Weges, also genau auf der Grenze, und wanderte mit jedem Schritt eines Schuetzen.

Gebaut (crates/samurai-kern/src/gruppe.rs, lib.rs VERSION 146, samurai_kern_146.dll im Modulordner von Team-Liga):
1. sammel_gefahr_rand(tot, p, rand): die Gefahrenpruefung mit jeder Weite um rand Felder groesser; sammel_gefahr = rand 0.
2. sicherer_punkt_wo(p, max, rand, von): naechster Punkt rand Felder hinter jeder Grenze, sonst der naechste ohne Gefahr, sonst ohne Brand;
   mit von nur Felder, die das Wegnetz des Spiels von dort erreicht. sicherer_punkt = rand 0 ohne von. heim_neu (Rueckzugsort) nutzt
   dieselbe Suche statt "weiter in dieselbe Richtung"; such_weite() ist die eine Stelle fuer max(2 x sammel_abstand, 30).
3. simulieren: der Sammelpunkt des Plans bleibt vor der ersten echten Gefahr (wie bisher) und rueckt von dort zurueck auf die erste Zelle,
   die sammel_r Felder hinter der Grenze liegt. (Erste Fassung - schon am ersten Feld im Randstreifen abbrechen - verworfen: der Test
   nahkaempfer_kommt_in_reichweite_plant_neu_kern107 fiel, ein Arbeiter 9 Felder neben dem Start haette den Sammelpunkt an den Start gelegt.)
4. Pruefung im Sammeln: liegt der feste Sammelpunkt in Gefahr, verlegt ihn die Gruppe selbst (sicherer_punkt_wo mit sammel_r Rand,
   erreichbar vom ersten Mitglied). Kein erzwungener Plan mehr - die Stelle "Sammelpunkt in Gefahr" gibt es nicht mehr (6 statt 7 Stellen,
   die einen Plan erzwingen). Ohne sicheren Punkt in der Suchweite: einmal melden, bleiben; neu gesucht wird erst nach einem neuen Plan.
5. Wer im Umkreis sammel_r des Punktes steht, aber in Gefahr, gilt nicht als angekommen und laeuft auf den Punkt (wie seit Kern 80 im
   Brand). Gefunden im Test: nach dem Verlegen stand die Einheit 5 Felder neben dem neuen Punkt, noch in der Gefahr, ohne Befehl.

Tests (cargo test --release: 161 bestanden, 4 ausgelassene Messtests; pytest: 1315 bestanden):
- sammelpunkt_in_gefahr_verlegt_ohne_neuen_plan_messlauf136_kern146 (Plan-Punkt mit Rand; 12 Takte in Gefahr: 0 Plaene, 1 Wechsel,
  1 Laufbefehl; Schuetze rueckt 5 Felder nach: der Punkt bleibt)
- sammelpunkt_in_gefahr_ohne_sicheren_punkt_meldet_einmal_kern146, sicherer_punkt_nur_auf_erreichbaren_feldern_kern146,
  wer_am_sammelpunkt_in_gefahr_steht_laeuft_auf_den_punkt_kern146
- Negativlaeufe N1-N6 (kern146_negativ.py, Ergebnis in negativlauf_kern134.txt): jede der sechs Aenderungen einzeln zurueckgenommen, der
  zugehoerige Test wird rot. N5 blieb im grossen Test zuerst GRUEN (hohles Gruen) - dafuer der eigene vierte Test, danach rot.
- Rechenzeit einer Planung unveraendert (rasterzeit_geteilt_kern137, Probe 42, Raster 1 im Korridor): erster Plan 109,0 ms, weitere
  27,9-28,7 ms (Kern 138: 29 ms).

Nebenfund aus Messlauf 136 (nicht behoben): 70 der 197 langen Aufrufe liegen in Takten OHNE Plan, zusammen 1.867,6 ms von 8.296,9 ms -
in diesen Takten stehen neue Laufketten ("Einheit N -> Auftrag"), Fernkampf-Staende und 23-mal gar keine Zeile. Die Plaene selbst:
127 Aufrufe, 6.429,3 ms.

Vorhersage fuer den naechsten Messlauf (vor dem Lauf aufgeschrieben; gleiche Karte, gleicher Befehl, gezaehlt bis Takt 2134 mit
messlauf_auswerten.py <ausschnitt> 2134):
- Grund "Sammelpunkt in Gefahr": 0 (71). Zeilen "plane neu": 0.
- Plaene gesamt: unter 153; ohne die 71 waeren es 82 - eigene Schaetzung, weil ein verlegter Punkt andere Ausloeser aendern kann.
- Sammelpunkt-Wechsel: unter 48, Weite meist ab 6 Feldern (der Rand), kein Wechsel im Takt nach einem Wechsel derselben Gruppe.
- Lange Aufrufe: unter 197; die Zeit mit Plan unter 6.429 ms. Die 1.868 ms ohne Plan bleiben voraussichtlich.
- Widerlegt ist der Umbau, wenn: eine Gruppe mehrere Takte hintereinander "liegt jetzt in Gefahr" meldet, A -> B -> A haeufiger wird (1),
  die Wechsel nicht weniger werden, ein Waechter wegen eines verlegten Punktes haelt (KEIN FORTSCHRITT, BEFEHL ABGELEHNT, ZIEL SPRINGT)
  oder eine Einheit im Sammeln Schaden nimmt, den der Plan nicht vorhersagt.

Nicht abgedeckt / offen:
- Ein neuer Plan waehrend des Weglaufens kann den Punkt noch einmal verlegen ("liegt nicht auf dem neuen Weg", Probe 49) - nicht getestet.
- Reisst die Sichtlinie eines Schuetzen ab oder entsteht sie neu, wechselt die Gefahr auch mit Rand (Rand zaehlt nur den Abstand).
- Der Rueckzugsort (heim_neu) prueft die Erreichbarkeit weiterhin nicht.
- Hang-Tempo (Assassine 201), lange Takte ohne Plan, eigener Rechen-Thread, Pruefstand, Ton am Kern, Ursache 218, "kein Plan" je Takt.

### Kern 146 - Nachtrag nach der eigenen Pruefung (22.11. 23:04); gilt statt Punkt 5 und der Testliste oben

Der Pruefer liess sich nicht starten (Sperre: "Es laufen schon 6 Helfer", in dieser Sitzung lief keiner) - die Pruefung habe ich selbst
gemacht, sie ist also nicht unabhaengig. Zwei Fehler im eigenen Umbau gefunden und behoben, eine Luecke geschlossen:
- Punkt 5 war falsch gebaut: wer am Punkt in Gefahr stand, galt nicht als angekommen. Bei einer grossen Gruppe, deren Rand in die Gefahr
  reicht (der Punkt ist voll, keiner kommt naeher heran), waere sie nie losgegangen. Jetzt: er zaehlt weiter als angekommen, bekommt aber
  im ersten Takt in Gefahr den Lauf auf den Punkt (sein alter Befehl endet am selben Punkt und galt sonst als doppelt - Feld gefahr_am_punkt).
- Der Rand hinter der Grenze ist sammel_r, bei einer grossen Gruppe ihr Platzbedarf dicht_r (200 Koepfe bei Dichte 1,4: 8 Felder) - im Plan
  und beim Verlegen. Sonst stuende der Rand der Menge in der Gefahr.
- Steht die Gruppe schon im Randstreifen und hat der Weg kein Feld mit vollem Rand, bleibt der Sammelpunkt ihr Standort. Die erste Fassung
  legte ihn dann nach vorn auf die letzte sichere Zelle an der Grenze - beim naechsten Schritt eines Schuetzen laege er wieder in Gefahr.

Endstand (gemessen 22.11. 23:04): cargo test --release 163 bestanden, 4 ausgelassene Messtests; pytest 1315 bestanden; Planung Probe 42
(rasterzeit_geteilt_kern137, Raster 1 im Korridor) erster Plan 108,9 ms, weitere 27,8-28,6 ms. Sieben neue Tests (Namen enden auf _kern146):
sammelpunkt_in_gefahr_verlegt_ohne_neuen_plan_messlauf136, sammelpunkt_in_gefahr_ohne_sicheren_punkt_meldet_einmal,
sicherer_punkt_nur_auf_erreichbaren_feldern, wer_am_sammelpunkt_in_gefahr_steht_laeuft_auf_den_punkt, sammelpunkt_rand_waechst_mit_der_gruppe,
im_randstreifen_bleibt_die_gruppe_stehen. Negativlaeufe am Endstand: N1-N10 (elf Faelle, N8 fuer Plan und Verlegen getrennt), jede
Aenderung einzeln zurueckgenommen, jeder zugehoerige Test rot (python data/research/sichtformel_20261122/kern146_negativ.py ..., letzter
Block in negativlauf_kern134.txt).
samurai_kern_146.dll im Modulordner ist der Endstand; die zwei frueheren Baue heissen samurai_kern_146.dll.zwischenstand-20261122-2247
und -2258 (nie gelaufen).

Nicht gemessen:
- Die Suche nach einem sicheren Punkt geht im schlechtesten Fall (kein Feld mit Rand in 50 Feldern) ueber rund 10.000 Felder mit
  Sichtpruefung. Wie lange das im Spiel dauert, zeigt erst der Messlauf (Zeilen "kein sicherer Punkt" und die Rechenzeit dieser Takte).
- Ob das Spiel eine Einheit, die auf den vollen Punkt geschickt wird, naeher heranlaesst (Stapeln je Feld ist fuer Speertraeger gemessen:
  bis 9 bis 12 je Feld) - fuer diese Lage nicht.
- Vorhersage oben gilt weiter; dazu: Wechselweite ab 6 Feldern (Rand), bei grossen Gruppen mehr.

### Kern 146 - Berichtigung der Ursache und der Vorhersage (22.11. 23:08, vor dem naechsten Lauf)

Zwei meiner Aussagen oben waren geschlossen, nicht gemessen - nachgemessen:
- "Gefahrenweite 38" (Abschnitt Kern 146 - Plan) ist falsch. Gelesen: spielwerte.gefahr(22) = 44, Zeile "gefahr 22 44" in den Werten des
  Laufs (messlauf136_werte_24.txt). Der Sammelpunkt der Truppe 54 lag schon vorher in der Weite von Bogenschuetze 189 (38,5 Felder);
  die Gefahr begann in Takt 694, als sein Schritt die Sicht auf den Punkt freigab, und endete in Takt 706 mit dem naechsten Schritt.
- "Der Punkt lag auf der Grenze und wanderte mit jedem Schritt" gilt nur fuer einen Teil. Je Beginn einer Meldung die Quelle aus der
  Spur bestimmt (python data/research/sichtformel_20261122/gefahr_ursache.py messlauf136_kernlog.txt messlauf136_spur.txt
  messlauf136_werte_24.txt, Ausgabe messlauf136_gefahr_ursache.txt; gerechnet wird nur der Abstand, nicht die Sichtlinie):
  56 Beginne - 8 ein Schuetze kommt in seine Gefahrenweite, 1 ein bewaffneter Feind kommt in sammel_abstand, 11 ein Arbeiter kommt in
  Reichweite (zusammen 20: eine Abstandsgrenze wird gekreuzt), 32 ein Schuetze steht schon in der Weite und hat sich bewegt (die Gefahr
  kommt durch freie Sicht), 4 ein Schuetze in der Weite steht.

Folge fuer Kern 146:
- Der erzwungene Plan faellt in allen 56 Faellen weg (die Stelle gibt es nicht mehr) - das bleibt.
- Der Rand hinter der Grenze wirkt nur gegen die 20 Abstandsfaelle. Bei den 32 Sichtfaellen verlegt die Gruppe den Punkt auf das naechste
  Feld ohne Sicht oder mit Abstand; geht der Schuetze weiter, kann die Sicht dort wieder frei werden.
- Vorhersage berichtigt: Grund "Sammelpunkt in Gefahr" 0 (71) und Plaene unter 153 bleiben. Die Zahl der Wechsel sinkt NICHT sicher - bei
  den Sichtfaellen ist sie ungewiss; "unter 48" nehme ich zurueck. Zu messen im Lauf: Wechsel je Gruppe, Abstand der Takte zwischen zwei
  Wechseln derselben Gruppe, A -> B -> A, und ob eine Einheit dabei sichtbar hin und her laeuft.
- Offene Entscheidung (Daniel): wie eine wartende Gruppe mit der Sicht eines GEHENDEN Schuetzen umgeht. Sein Laufziel steht im Lagebild;
  eine Moeglichkeit waere, die Sicht auch von seinem Laufziel aus zu pruefen. Nicht gebaut.

### Messlauf 137 (22.11. 23:11, Kern 146, Daniel 23:10 "Ja, Messlauf starten") - Halt Takt 2203, eingetragen 22.11. 23:15

Gleiche Aufstellung wie Messlauf 136 (Rotkaeppchen, Tempo 100, Rechenzeit-Waechter schreibt nur mit). Im Spiel geprueft: geladen
samurai_kern_146.dll Version 146; Werte zelle 1, korridor 4 1, sammel_r 6, dichte 1.4, halt 1, rechenzeit_nur_melden 1. Kern-Log ab Zeile
1656571, Spur ab 10009147 (Ausschnitte: data/research/sichtformel_20261122/messlauf137_kernlog.txt, _spur.txt, _werte_24.txt).
Halt Takt 2203: KEIN FORTSCHRITT Assassine 201 bei (166, 179) - derselbe Fehlalarm am Hang wie in Messlauf 136 (dort Takt 2134), offen.
Bis Takt 417 lief noch Kern 145 (die DLL wird nach dem Partiestart geladen, "waechter tick 418 version 146") - von dort stammt die eine
Zeile "plane neu".

Vergleich bis Takt 2134, je ein Lauf (python .../messlauf_auswerten.py <ausschnitt> 2134, .../messlauf_befehle.py <ausschnitt> 2134,
.../gefahr_ursache.py <kernlog> <spur> <werte>; Ausgaben messlauf136_*.txt und messlauf137_*.txt):

| Groesse | Messlauf 136 (Kern 145) | Messlauf 137 (Kern 146) |
|---|---|---|
| Plaene (Zeilen "Plan neu") | 153 | 80 |
| davon Grund "Sammelpunkt in Gefahr" | 71 | 0 |
| Sammelpunkt-Wechsel | 48 in 8 Gruppen | 28 in 6 Gruppen |
| Wechsel um 1 Feld | 15 | 13 |
| Wechsel zurueck auf den vorigen Punkt | 1 | 0 |
| Laufbefehle an Einheiten | 259 | 244 |
| lange Aufrufe (ueber 10 ms) | 197, zusammen 8.296,9 ms | 127, zusammen 5.269,4 ms |
| davon in Takten mit Plan | 127, 6.429,3 ms | 54, 3.569,2 ms |
| davon in Takten ohne Plan | 70, 1.867,6 ms | 73, 1.700,2 ms |
| Gefahrenmeldungen (Beginne) | 56: 20 Abstand, 32 Sicht, 4 Schuetze steht | 30: 7 Abstand, 22 Sicht, 1 Schuetze steht |

Gegen die Vorhersage: Grund "Sammelpunkt in Gefahr" 0 - trifft zu. Plaene unter 153 - trifft zu (80). Lange Aufrufe mit Plan sinken, die
ohne Plan bleiben - trifft zu. Wechsel: weniger (28), aber 13 davon nur 1 Feld weit und 9 im Abstand von hoechstens 14 Takten zum
vorigen Wechsel derselben Gruppe (zweimal 2 Takte) - das sind die Sichtfaelle: das naechste Feld ohne Sicht liegt gleich nebenan, der
Schuetze geht weiter, die Sicht wird wieder frei. Kein Halt wegen eines verlegten Punktes, kein unerwarteter Schaden.
"kein sicherer Punkt" einmal (Takt 526, Truppe 21), der Aufruf blieb unter einem Takt; nach dem naechsten Plan (Takt 634) fand sie einen.
14 der 20 Takte mit Wechsel hatten einen langen Aufruf (10,8 bis 109,7 ms; Messlauf 136: 38 von 39).

Grenze der Messung: je ein Lauf, die Laeufe sind nicht taktgleich (Halt 2134 gegen 2203). Ob die Einheiten am Sammelpunkt sichtbar hin
und her treten, habe ich am Bildschirm nicht gesehen - gezaehlt sind Befehle, nicht Schritte.

Offen (Reihenfolge nach dem, was den naechsten Lauf aufhaelt): (1) Hang-Tempo - jeder Lauf haelt nach rund 21 s Spielzeit am selben Hang;
(2) Sicht eines gehenden Schuetzen - 22 von 30 Gefahrenmeldungen; (3) lange Takte ohne Plan (73 Aufrufe, 1,7 s) und die restlichen Plaene
(54 Aufrufe, 3,6 s) - eigener Rechen-Thread; (4) Pruefstand, Ton am Kern, Ursache 218, "kein Plan" je Takt (22 Plaene).

### Hang-Tempo - Zwischenstand (22.11. 23:19, Daniel 23:15 "Ja, Hang-Tempo"); NICHT gebaut, Nutzungsgrenze erreicht

Gemessen und gelesen, noch nichts im Kern geaendert:
- Hoehen der ganzen Karte aus dem angehaltenen Spiel (Takt 2203, 160.000 Felder, eben = 8):
  data/research/hangtempo_20261122/wegkarte_messlauf137_t2203.txt.
- Schritte je Hoehenunterschied aus den Spuren von Messlauf 136 und 137 (python data/research/hangtempo_20261122/hangtempo_aus_spur.py
  <wegkarte> <spur> <spur>, Ausgabe hangtempo_messlauf136_137.txt). Anders als tempo_aus_spur.py ohne die Obergrenze von 40 Takten.
  Assassine (73): eben 16 Takte je Feld (937 Schritte), bergauf +6 bis 10 gerade 31-40 (4 Schritte), +3 bis 5 schraeg 40-41 (3),
  +11 bis 20 schraeg 47-48 (2). Speertraeger (24): eben 9-12, bergauf +6 bis 10 schraeg 12-32, Median 21,5 (12 Schritte).
  Bogenschuetze (22): bergauf +6 bis 10 gerade Median 18 (60 Schritte), +11 bis 20 Median 24 (17). Bergab nicht langsamer.
  Grenze: wenige Schritte je Klasse; Werte von 2-3 Takten sind Zeilen aus anderem Anlass (Zustandswechsel, Mauern/Treppen), nicht bereinigt.
- Regel des Spiels gelesen (Export reference/functions/0052f7e0.json, calculateUnitMovementSpeed; Bewegung in 00579300.json updateUnits):
  ein Schritt alle (berechnetes Tempo + Zustands-Tempo + Verzoegerung + 1) Takte. Alle 8 Takte (in Gebaeuden alle 4) gleicht das Spiel die
  Hoehe der Einheit an die ihres Feldes an und setzt den Zuschlag: Rueckstand 1 -> +0 (Hoehe +1), 2-3 -> +1 (+2), 4-7 -> +3 (+3),
  8-11 -> +4 (+4), 12-16 -> +5 (+4), ab 17 kein Zuschlag (Hoehe springt: Mauern, Treppen). Bergab kein Zuschlag. Dazu Zuschlaege fuer
  Gelaende-Bits der LogicLayer (0x200000: +2; 0x20000000/0x40000000 mit negativeHeight: +3 bis +6) - welche Felder das sind, nicht gemessen.
  Abgelesen, nicht im Spiel gegengeprueft.
- Der Kern liest je Einheit schon feinx/feiny (Ort in Achtelfeldern), gelaendehoehe und tempo (welt.rs).

Vorschlag fuer den Bau (offen, Daniel entscheidet):
1. Waechter "kein Fortschritt": festhaengend ist, wer neu_nach Takte seinen Ort in Achtelfeldern nicht aendert (feinx/feiny) - das gilt
   an jedem Hang ohne eigenes Zeitmodell.
2. Plan: Laufzeit je Feld nach der Spielregel (Nachbau der Stufen oben), geprueft an den gemessenen Schritten (Assassine 201:
   37, 41, 47, 47 Takte); erst danach in die Wegkosten.

### Kern 147 - Plan (23.11. 19:14, Daniel 22.11. 23:20 "Ja, so bauen" auf "Soll ich den Waechter auf Feinposition umstellen und die Laufzeit am Hang nachbauen?")

Nachgemessen seit dem Zwischenstand (data/research/hangtempo_20261122/, hang_modell.py, hang_modell_pruefen.py, hang_modell_pruefung.txt):
- Berichtigung zum Zwischenstand: das Spiel gleicht die Hoehe der Einheit nicht alle 8 Takte an, sondern alle 8 AUFRUFE der
  Tempo-Rechnung, und die wird einmal je Bewegungsschritt gerufen (updateUnits 00579300.json) - also einmal je Feld (8 Schritte je Feld,
  Ort in Achtelfeldern). Mein erstes Modell (alle 8 Takte) lag bei Assassine 201 um den Faktor 4 zu niedrig.
- Regel: Takte auf einem Feld = Takte auf ebenem Boden + 8 x Zuschlag(Feldhoehe - Hoehe der Einheit); die Hoehe der Einheit rueckt je Feld
  um 1 bis 4 nach. Zuschlag 0/1/3/4/5 bei Rueckstand 1 / 2-3 / 4-7 / 8-11 / 12-16, ab 17 Sprung ohne Zuschlag; bergab keiner.
  Grundwerte der Arten aus der Spieldatei gelesen (DAT_UNIT_MOVEMENT_SPEED_ARRAY, Dateiversatz 0x74e5a0): Assassine 1, Speertraeger 1,
  Bogenschuetze 1, Holzfaeller 2 - Periode Grundwert + 1 Takte, 8 Schritte je Feld = 16 bzw. 24 Takte (gemessen 16 und 24).
- Assassine 201, Messlauf 137: gemessen 16, 16, 40, 48, 40, 48 Takte auf den Feldern der Hoehe 8, 9, 14, 21, 23, 27 - das Modell rechnet
  16, 16, 40, 48, 40, 48 und fuer das naechste Feld (Hoehe 39) 56 Takte; dort hielt der Waechter bei 50. Alle Assassinen beider Laeufe:
  13 Felder mit Zuschlag, 10 auf 2 Takte genau, mittlerer Fehler 0.
- NICHT belegt fuer Speertraeger (24) und Bogenschuetzen (22): 55 bzw. 170 Felder mit Zuschlag im Modell, 2 bzw. 10 auf 2 Takte genau.
  Sie sind am Hang langsamer als eben (Speertraeger bis 32 statt 12), aber weniger als das Modell (36 bis 52). Ursache offen - die Spur
  schreibt weder das berechnete Tempo noch die Hoehe der Einheit mit.

Bau (crates/samurai-kern: gruppe.rs, spur.rs, lib.rs; Python: gruppenplan.py, spielwerte.py):
1. Waechter "kein Fortschritt" im Sammeln: Fortschritt ist auch jede Aenderung des Ortes in Achtelfeldern (feinx/feiny, liest der Kern
   schon). Gilt fuer jede Art, braucht kein Zeitmodell. Der Waechter der Welle im Angriff ebenso: Annaeherung in Achtelfeldern zaehlt.
2. Laufzeit am Hang im Plan: Wegkosten, Takte und Schaden je Feld mit der Regel oben - nur bei zelle 1 und nur fuer Arten mit der
   Werte-Zeile "hang 1". Python schreibt sie fuer die Arten in spielwerte.HANG_BELEGT (heute nur 73, Beleg hang_modell_pruefung.txt).
3. Spur: zwei Spalten am Zeilenende (berechnetes Tempo, Hoehe der Einheit), ohne dass ihre Aenderung allein eine Zeile ausloest -
   damit der naechste Lauf zeigt, warum Speertraeger und Bogenschuetzen vom Modell abweichen.

Messung je Punkt (mit Negativlauf): (1) Test: Einheit bleibt 60 Takte auf demselben Feld, ihr Feinort aendert sich alle 7 Takte - kein
Halt; ohne Feinort (Negativ) Halt. Stillstand ohne Feinort haelt weiter an (bestehender Test). (2) Test: Weg ueber die Hoehen
8, 9, 14, 21, 23, 27, 39 mit Tempo 16 ergibt 16 + 16 + 40 + 48 + 40 + 48 Takte (Messlauf 137); ohne "hang 1" 6 x 16; Negativ: Zuschlag 0.
(3) Test: Spur-Zeile traegt beide Spalten; alte Auswerter lesen nur die ersten 15 Spalten (geprueft: tempo_aus_spur, gefahr_ursache,
hangtempo_aus_spur).
Risiken / nicht angefasst: die A*-Suche rechnet den Rueckstand je Schritt nur aus den zwei Nachbarfeldern (die Einheit gilt am
Vorfeld als angeglichen), Takte und Schaden des gefundenen Weges rechnen die Folge genau. Gelaende-Zuschlaege (Bits 0x200000,
0x20000000, 0x40000000) nicht gebaut. Speertraeger, Sklaven, Bogenschuetzen ohne Hang-Laufzeit, bis ihr Tempo gemessen ist.

### Kern 147 - gebaut (23.11. 19:28); nicht im Spiel gelaufen

Gebaut wie im Plan, mit einer Verschaerfung aus der eigenen Pruefung:
1. Waechter "kein Fortschritt" im Sammeln: Fortschritt ist ein anderes Feld ODER mindestens 2 Achtelfelder Abstand vom gemerkten Feinort
   (FEIN_FORTSCHRITT, eigene Wahl: kleinster Wert, bei dem ein Zittern um ein Achtelfeld auf der Stelle nicht zaehlt). Waechter der Welle
   im Angriff: naeher am Ziel in Achtelfeldern zaehlt als Fortschritt.
2. Laufzeit am Hang (hang_stufe, hang_folge, hang_schritt): in der Wegsuche je Schritt aus den zwei Feldern, in Takten und Schaden des
   gefundenen Weges als genaue Folge. Nur mit Werte-Zeile "hang 1" und zelle 1. Python: spielwerte.HANG_BELEGT = (73,), gruppenplan
   schreibt "hang 1" fuer die Assassine, "hang 0" sonst. Ein Kern vor 147 kennt die Zeile nicht und lehnt die Werte ab.
3. Spur: zwei Spalten am Zeilenende (berechnetes Tempo, Hoehe der Einheit), sie loesen allein keine Zeile aus. Auswerter lesen die
   Spalten nach Stelle (geprueft: fehler_auge w[17], deckung_messen, vorhersage_gegen_verlust, lauf_wache_erwartung).

Tests (cargo test --release: 168 bestanden, 4 ausgelassene Messtests; pytest: 1316 bestanden), neu:
hang_ist_kein_stillstand_feinort_zaehlt_messlauf137_kern147, zittern_auf_der_stelle_haelt_an_kern147,
laufzeit_am_hang_nach_der_spielregel_messlauf137_kern147 (16 + 16 + 40 + 48 + 40 + 48 + 56 Takte, die ersten sechs wie gemessen),
wegsuche_nimmt_den_ebenen_umweg_statt_des_hangs_kern147, welle_am_hang_haengt_nicht_fest_feinort_zaehlt_kern147,
test_hang_laufzeit_nur_fuer_belegte_arten_kern147 (Python); Spur-Test kern71 angepasst (Kennung steht jetzt in Spalte 18, nicht am Ende).
Negativlaeufe N1-N8, je eine Aenderung zurueckgenommen, alle rot (python data/research/hangtempo_20261122/kern147_negativ.py
crates/samurai-kern <datei>, Ergebnis negativlauf_kern147.txt, letzter Block). Planung Probe 42 unveraendert: weitere Plaene 28,6-28,8 ms.
samurai_kern_147.dll liegt im Modulordner von Team-Liga.

Vorhersage fuer den naechsten Messlauf (vor dem Lauf): kein Halt mehr am Hang bei Takt 2134-2203 (Assassine 201, Feld (166, 179)).
Widerlegt, wenn sie dort wieder mit KEIN FORTSCHRITT haelt - dann aendert sich der Feinort im Spiel nicht so, wie der Code es erwarten
laesst (nicht im Spiel gemessen). In der neuen Spur steht je Zeile Tempo und Hoehe der Einheit - damit wird das Modell fuer
Speertraeger und Bogenschuetzen nachgemessen.

Nicht gemessen / offen: Feinort im Spiel (nur aus dem Code gelesen); ob eine festhaengende Einheit im Spiel zittert; Hang-Laufzeit fuer
Speertraeger, Sklaven, Bogenschuetzen; Gelaende-Zuschlaege (Bits 0x200000, 0x20000000, 0x40000000); Nahkampf-Zeit am Hang
(laufkette_schaden, Zeile 1255) rechnet weiter eben.

### Kern 147 - Nachtrag nach der eigenen Pruefung (23.11. 19:35)

Der Pruefer liess sich wieder nicht starten (Sperre: "Es laufen schon 6 Helfer", in dieser Sitzung laeuft keiner) - eigene Pruefung,
nicht unabhaengig. hang_stufe Zeile fuer Zeile gegen den abgelesenen Code (0052f7e0.json) gehalten; zwei Stellen der Regel fehlten im
Nachbau und sind jetzt drin (hang_folge), beide nur aus dem Code, nicht gemessen:
- 1 bis 3 Stufen bergab (Einheit hoeher als ihr Feld): das Spiel senkt nur die Hoehe und setzt das Tempo nicht neu - der Zuschlag von
  vorher gilt weiter.
- Felder mit dem LogicLayer-Merker 0x800000 (HANG_AUS): Grundtempo, die Hoehe der Einheit bleibt. Welche Felder ihn tragen, ist offen.
Endstand: cargo test --release 168 bestanden (4 ausgelassen), pytest 1316 bestanden; Negativlaeufe N1-N10 alle rot (letzter Block in
data/research/hangtempo_20261122/negativlauf_kern147.txt). samurai_kern_147.dll im Modulordner ist der Endstand; der fruehere Bau heisst
samurai_kern_147.dll.zwischenstand-20261123-1927 (nie gelaufen).

### Messlauf 138 (23.11. 19:38, Kern 147, Daniel 19:36 "Ja, Messlauf starten") - Halt Takt 2701, eingetragen 23.11. 19:40

Erster Startversuch 19:37 abgebrochen: das Spiel lief nicht (nach dem Neustart des Rechners), das Probeskript startet es nicht selbst.
Spiel mit shc.start gestartet (Team-Liga, rechts), zweiter Versuch lief. Meine Ueberwachung meldete dazwischen einen Fehlalarm
("KERN AUS") - sie las das alte Protokoll von vorn (Groessenvergleich um 1 Byte falsch), behoben.
Im Spiel geprueft: geladen samurai_kern_147.dll Version 147 (vorher samurai_kern.dll Version 35); Werte Art 24 "hang 0", Art 73 "hang 1",
zelle 1, korridor 4 1, halt 1, rechenzeit_nur_melden 1; Gruppen ab Takt 576 gesetzt. Ausschnitte: {messlauf138_kernlog.txt, _spur.txt,
_werte_24.txt} in data/research/sichtformel_20261122. Einheitennummern sind nach dem Neustart andere als in Messlauf 136/137.

Vorhersage "kein Halt mehr am Hang": trifft zu. Assassine 2 stieg von Takt 1750 bis 2606 ueber 23 Felder von Hoehe 11 auf 91, der
laengste Schritt dauerte 56 Takte - kein KEIN FORTSCHRITT (0 Zeilen im Kern-Protokoll). Der Feinort aendert sich im Spiel also wie
angenommen. Laufzeit: gemessen 856 Takte, Modell 848, eben waeren es 368 (hang_modell.weg_takte ueber die Felder der Spur). Je Feld
weicht das Modell bis 12 Takte ab (schraeger Weg, die Anpassung faellt nicht auf die Feldgrenze): 4 von 19 Feldern auf 2 Takte genau.
Neue Spalten der Spur: das berechnete Tempo traegt bei Assassinen, Speertraegern UND Bogenschuetzen dieselben Werte 2, 4, 5, 6
(Grundwert 1 + Zuschlag 1, 3, 4, 5) - die Regel gilt also auch fuer sie; warum ihre Felder trotzdem kuerzer dauern als 12 + 8 x Zuschlag,
ist damit noch nicht erklaert (Zustands-Tempo oder Verzoegerung, beide nicht in der Spur).

Halt Takt 2701: UNERWARTETER SCHADEN Speertraeger 219 bei (262, 231), Truppe 16. Er stand auf seinem Sammelpunkt (262, 231) und wurde
seit Takt 2698 von Steinmetz 252 (Art 7) mit 20 je Takt geschlagen (Spur: "treffer 20 von [252]"); die Gruppe verlor seit dem Plan 320,
der Plan von Takt 2635 sagte 241. Offen: warum er an einem Sammelpunkt in Reichweite eines Arbeiters stehen blieb.

Bis Takt 2134 (python .../messlauf_auswerten.py messlauf138_kernlog.txt 2134; anderer Spielstart, nur grob vergleichbar): 36 Plaene,
77 lange Aufrufe mit zusammen 3.385,4 ms (mit Plan 23 / 2.240,8 ms, ohne Plan 54 / 1.144,6 ms), 11 Sammelpunkt-Wechsel, kein A -> B -> A.

### Arbeiter auf dem Weg - Ursache Messlauf 138 und Messung (23.11. 19:47)

Ursache Halt Takt 2701: Steinmetz 252 lief auf seinem Arbeitsweg (Laufziel (266, 231)) an Speertraeger 219 (Stand (262, 231)) vorbei. Der Plan
zaehlt einen Arbeiter erst in seiner Reichweite 5; beim Plan von Takt 2635 stand er 6 Felder weg. Versuch "Ausloeser auf dieselbe Weite
wie der Plan" verworfen (Test: neuer Plan rechnete denselben Schaden 960 -> 960; Stand der Datei: kern148_versuch_ausloeser_gruppe.rs.txt).
Daniel 19:43: "der plan sollte nicht erst a b 5 felder zaehlen sondern sobald er weiss dass er im weg kommen kann. Aber eben mit steigender
wertigkeit sodass er reichzeitig ausweicht aber frueh genug bescheid weiss". Daniel 19:46 (auf die Frage, ob der Plan das Laufziel fremder
Arbeiter lesen darf, obwohl R3 Laufziele fremder Einheiten verbietet): "arbeiter sind ausdruecklich keine ienheiten nur weil sie schaden
hinzufuegen koennen. Eine einheit ist etwas steuerbares" - eingetragen als F13 in docs/FAIRNESS.md.
Messung (python data/research/sichtformel_20261122/arbeiter_weg_vorhersage.py messlauf138_spur.txt --karte <wegkarte>, Ausgabe arbeiter_weg_vorhersage.txt), 55 Laeufe von
Arbeitern mit mindestens 5 Feldern: der wirkliche Weg bleibt hoechstens 2 Felder neben der geraden Linie zum Laufziel in 25 Laeufen, neben
dem kuerzesten Weg ueber die Weg-Ebene in 22 Laeufen. Beide Vorhersagen reichen nicht. Offen: den wirklichen Weg des Arbeiters aus dem Spiel
lesen (das Spiel haelt ihn je Einheit) oder einen breiten Streifen um die Linie nehmen.

### Kern 148 - nur Messung: Wegplan der Arbeiter lesen (23.11. 19:52, Daniel 19:48 "Ja, so bauen")

Abgelesen (Export 00578c40.json processUnitMove, 00533ca0.json): Unit +250 laufender Schritt, +252 Laenge, +254 Wegplan (400 Byte, je
Schritt ein Halbbyte mit der Richtung 0-7, Norden zuerst im Uhrzeigersinn - Tabelle aus der Spieldatei gelesen). "Steuerbar" je Art:
DAT_UNIT_MOVABLE 0x00B4E820 aus der Spieldatei - Arbeiter (1, 3, 6, 7, 8, 13, 21, 52, 57, 62-64 ...) 0, Truppen (22, 23, 24, 70, 71, 73 ...) 1.
Gebaut: welt.rs liest fuer nicht steuerbare Arten die noch offenen Felder des Wegplans (Welt.wege, weg_aus_plan mit Test); spur.rs
schreibt sie in ucp/villagestudio/samurai_pfad.log (eigene Datei), wenn sich das Laufziel aendert oder der Plan laenger wird. Der Plan
der Gruppe benutzt sie NOCH NICHT. Nicht im Spiel geprueft: ob die Felder stimmen.
Messung im naechsten Lauf: python data/research/sichtformel_20261122/arbeiter_pfad_pruefen.py <pfad> <spur> - Ziel: jeder Wegplan trifft
den wirklichen Weg (heute gerade Linie 25 von 55, kuerzester Weg 22 von 55 auf 2 Felder). Widerlegt, wenn der gelesene Plan nicht besser
trifft als die gerade Linie - dann ist das Halbbyte-Format oder der Startort falsch gelesen.

### Messlauf 139 (23.11. 19:53, Kern 148, Daniel 19:53 "Ja, Messlauf starten") - Halt Takt 2548, eingetragen 23.11. 19:54

Im Spiel geprueft: geladen samurai_kern_148.dll Version 148; samurai_pfad.log entsteht (263 Zeilen bis zum Halt). Ausschnitte:
data/research/sichtformel_20261122/messlauf139_kernlog.txt, _spur.txt, _pfad.txt.
Messung gelesener Wegplan gegen wirklichen Weg (python data/research/sichtformel_20261122/arbeiter_pfad_pruefen.py messlauf139_pfad.txt messlauf139_spur.txt, Ausgabe
messlauf139_pfad_pruefung.txt): 153 Wegplaene mit mindestens 5 danach betretenen Feldern - groesster Abstand 0 Felder in 25, 1 Feld in 118,
2 Felder in 4, 10 und mehr in 6. Hoechstens 2 Felder daneben: 147 von 153 (gerade Linie: 25 von 55). Der Plan stimmt also bis auf ein
Feld; der Versatz von 1 Feld in 118 Faellen ist nicht geklaert (vermutlich Startfeld: die Einheit ist schon zum naechsten Feld
unterwegs), die 6 Ausreisser auch nicht (vermutlich neuer Plan bei gleichem Laufziel).
Halt Takt 2548: KEIN FORTSCHRITT Speertraeger 216 bei (279, 219), 3 Felder vor seinem Sammelpunkt (279, 216): seit Takt 2501 im
Kampfzustand 106 ohne Lebensverlust ("kaempft gegen 308" Takt 2489) - wieder ein Arbeiter im Weg.

Naechster Schritt (Daniel 19:48 "Ja, so bauen" gilt dafuer): der Plan rechnet den Arbeiterweg ein.
- Lage: je feindlichem Arbeiter (Art mit eigener Reichweite nah_r, Weg aus Welt.wege) die Felder seines Weges mit Ankunftszeit
  (Schritt x Takte je Feld der Art).
- simulieren, Nahkampf-Teil: ein Arbeiter zaehlt nicht nur an seinem Ort, sondern auf jedem Feld seines Weges - Schaden = sein Schlag x
  die Zeit, in der die Gruppe an Weg oder Stand in seiner Reichweite ist, NACHDEM er dort ankommt (Ueberlappung der Zeiten; je frueher er
  da ist, desto mehr zaehlt es - Daniels "steigende Wertigkeit").
- sammel_gefahr: ein Sammelpunkt in Reichweite eines Arbeiterweges gilt als Gefahr.
- Ausloeser: neuer Wegplan eines Arbeiters, der die Reichweite eines Mitglieds, des Weges oder des Standes kreuzt -> neu planen.
- Alarm: Halt, wenn ein Arbeiter auf 2 Felder an ein wartendes Mitglied herankommt und der Plan ihn nicht eingerechnet hat.
- Tests aus Messlauf 138 (Takt 2635-2701, Steinmetz 252, Speertraeger 219) und 139 (Takt 2489-2548, Speertraeger 216), je mit Negativlauf.

### Kern 149 - der Plan rechnet den Arbeiterweg ein (23.11. 20:00); nicht im Spiel gelaufen

Gebaut (gruppe.rs, lib.rs VERSION 149, gruppenplan.py Zeile "lauf_art <art> <takte>"; samurai_kern_149.dll im Modulordner):
- Lage.wege: je feindlichem Arbeiter (Art mit eigener Reichweite) die Felder seines Wegplans aus Welt.wege.
- simulieren, Nahkampf-Teil: ein Arbeiter mit Wegplan steht zur Zeit z auf dem Feld, zu dem sein Plan ihn bis dahin gefuehrt hat
  (Feld j nach (j + 1) x Takte je Feld, am Ende bleibt er). Gezaehlt wird sein Schlag fuer die Zeit, in der die Gruppe auf einer Wegzelle
  oder am Stand in seiner Reichweite ist. Kommt er erst an, wenn die Gruppe fertig ist, zaehlt er nicht (im Test gesehen: 0 -> 0 bei 30 Feldern).
- Ausloeser "Arbeiter auf dem Weg": neuer Plan, sobald der Wegplan eines Arbeiters neu durch die Reichweite eines Mitglieds fuehrt.
Test arbeiter_auf_dem_weg_zaehlt_im_plan_messlauf138_kern149; Negativlaeufe N1 (Plan ohne Wegplan), N2 (Ausloeser aus) rot
(data/research/sichtformel_20261122/kern149_negativ.py). cargo test 170 bestanden, pytest 1316 bestanden.
NICHT gebaut (offen): Sammelpunkt meidet Arbeiterwege (sammel_gefahr), Alarm "Arbeiter 2 Felder an wartender Einheit, nicht eingerechnet",
Ausloeser fuer Weg und Stand der Gruppe (heute nur Mitglieder), der Versatz von 1 Feld im gelesenen Wegplan, Takte je Feld der Arbeiter
aus Messung (heute spielwerte, Ersatz 16).
Vorhersage naechster Messlauf: kein Halt mehr durch einen Arbeiter, der auf seinem Weg an einer Einheit vorbeikommt (Messlauf 138 Takt
2701, 139 Takt 2548); Zeilen "Arbeiter ... ist auf dem Weg" im Kern-Protokoll. Widerlegt, wenn wieder UNERWARTETER SCHADEN durch einen
Arbeiter (Art 3, 6, 7, 13, 21, 52) haelt, dessen Wegplan an der Einheit vorbeifuehrte.

### Messlauf 140 (Kern 149, 23.11. 20:06) - Halt Takt 2537: Speertraeger kaempft am Sammelpunkt gegen eine stehende Figur

Belege: data/research/sichtformel_20261122/messlauf140_{kernlog,spur,pfad}.txt (Ausschnitte ab Byte 196541803 / 568907118 / 39868).
Halt: "KEIN FORTSCHRITT Einheit 215 bei (280, 219) seit 50 Takten, Sammelpunkt (279, 216) [Art 24]".
Gemessen (awk ueber messlauf140_spur.txt, Einheit 215 und 308):
- Gegner 308, Art 9 (Spielname nicht nachgeschlagen), Besitzer 1, haengt an Gebaeude 88 (Spalte 14), steht ab Takt 2345 fest auf (280, 218) -
  2 Felder neben dem Sammelpunkt (279, 216), den der Plan bei Takt 2246 gewaehlt hat (99 Takte bevor 308 erschien).
- 215 (Art 24) greift 308 ab Takt 2473 von selbst an: 62 Trefferzeilen zu je 25, Leben 308 2500 -> 950 bei Takt 2537. 215 verliert nichts (Leben 12500).
- Der Waechter zaehlt nur die Naehe zum Sammelpunkt: 50 Takte ohne naeher -> Halt. Der Kampf haette 100 Takte gebraucht (2500 / 25).
- Messlauf 139 (Halt 2548, Einheit 216): dieselbe Figur 308, Art 9, (280, 218), Gebaeude 88 - gleiche Ursache, damals als "Arbeiter im Weg" notiert.
Kern 149: 5 Zeilen "Arbeiter ... ist auf dem Weg" (251 viermal, 233 einmal). Die Vorhersage (kein Arbeiterschaden wie Takt 2701 in Messlauf 138)
ist NICHT geprueft - der Lauf hielt vorher. Nebenbefund, offen: 136 Plaene bis Takt 2537, 210 lange Aufrufe; Arbeiter 251 loest viermal aus
(2178, 2267, 2475, 2491) - pruefen, ob der Ausloeser pendelt.
Offen (Daniels Entscheidung): was die Einheit tun soll, wenn eine feindliche Figur am Sammelpunkt steht.

### Kern 150 - eine stehende feindliche Figur haelt den Sammelpunkt fern (23.11. 20:29); nicht im Spiel gelaufen

Daniel 23.11.2026 20:22 "Ja, so bauen" auf "Soll der Sammelpunkt von einer feindlichen Figur wegruecken, sobald eine daneben steht?".
Gebaut (gruppe.rs, lib.rs VERSION 150, gruppenplan.py; samurai_kern_150.dll im Modulordner):
- Lage.figuren: feindliche lebende Einheiten, deren Art nicht in der Liste bewaffnet steht. Die Gruppe merkt je Figur Feld und Takt
  (figur_seit) und laesst nur die uebrig, die figur_steht Takte auf demselben Feld stehen (wandernde Arbeiter verlegten den Punkt im Lauf
  Kern 73 zwoelfmal - Kern 74 - und zaehlen deshalb weiter nicht).
- sammel_gefahr_rand: ein Punkt naeher als figur_abstand an einer stehenden Figur gilt als Gefahr - Plan und Verlegen benutzen dieselbe Pruefung.
- Werte: figur_abstand 5 (ERSATZ, gleich ARBEITER_R - ab welchem Abstand eine Einheit von selbst zuschlaegt, ist NICHT gemessen; gesehen 2,2 Felder),
  figur_steht 50 (eigene Wahl, gleich neu_nach).
- Halt KEIN FORTSCHRITT nennt jetzt den Gegner, auf den die Einheit schlaegt (nahziel): "- kaempft gegen <nr> (Art, Ort)".
Tests: sammelpunkt_rueckt_von_stehender_figur_weg_messlauf140_kern150, halt_kein_fortschritt_nennt_den_kampfgegner_kern150,
test_stehende_figur_haelt_den_sammelpunkt_fern_kern150 (Python). Negativlaeufe N1-N4 rot (kern150_negativ.py, Ergebnis in negativlauf_kern134.txt),
Python-Gegenprobe (figur_abstand 0 in der Werte-Zeile) rot. cargo test 172 bestanden, 4 uebersprungen; pytest 1317 bestanden.
Grenzen: eine Figur, die erst kurz vor der Ankunft erscheint, zaehlt erst nach 50 Takten Stehen; eine Figur auf dem WEG (nicht am Sammelpunkt)
wird nicht gemieden; der Stand am Zielgebaeude ist nicht geprueft.
Vorhersage naechster Messlauf: kein Halt KEIN FORTSCHRITT am Sammelpunkt (279, 216) wegen Figur 308; Zeile "Sammelpunkt ... liegt jetzt in
Gefahr - neu" fuer die Truppe an Gebaeude 88 nach Takt 2395. Widerlegt, wenn wieder eine Einheit am Sammelpunkt in einen Kampf geraet.

### Messlauf 141 (Kern 150, 23.11. 20:41) - Halt Takt 2795: ZIEL SPRINGT, weil alle rund 10 Takte neu geplant wird

Belege: data/research/sichtformel_20261122/messlauf141_{kernlog,spur,pfad}.txt (ab Byte 196801051 / 569540010 / 80883).
Halt: "ZIEL SPRINGT Einheit 219: (286, 260) <-> (263, 237) [Art 24]".
Gemessen (grep/awk ueber messlauf141_kernlog.txt und _spur.txt):
- Truppe 91 (Einheit 219, Ziel Gebaeude 91) plante von Takt 2699 bis 2795 zehnmal neu: 7-mal "Nahkaempfer in der Naehe", 3-mal "Arbeiter
  auf dem Weg" (240, 241, 240). Bei Takt 2729 stand im Umkreis nur Arbeiter 240 (Art 7, Arbeitsplatz 78) bei (268, 231).
- Jeder Plan gab eine etwas andere Wegkette: erster Wegpunkt mal nah ((259..263, 237..239)), mal fern ((279..287, 257..261)). Die Einheit
  ging dabei stetig weiter ((263, 229) -> (267, 236), ein Feld je 12 Takte) - sie pendelte nicht, nur ihr Laufziel wechselte.
- Ganzer Lauf: 206 Plaene bis Takt 2795, davon 113 "Nahkaempfer in der Naehe", 28 "Feind gezogen", 14 "Arbeiter auf dem Weg"; 293 lange Aufrufe.
Kern 150: die Regel griff einmal wie vorhergesagt - Figur 306 (Art 9) erschien Takt 2265 bei (280, 213), Takt 2315 "Sammelpunkt (280, 214)
liegt jetzt in Gefahr - neu (272, 221)". Kein Halt KEIN FORTSCHRITT mehr; der Lauf kam 258 Takte weiter als Messlauf 140.
Trotzdem schlug Speertraeger 215 auf Figuren ein: 284 (Takt 1874-1992, 98 Trefferzeilen, im Vorbeilaufen bei (278, 211)) und 306 (Takt
2346-2444, 99 Trefferzeilen, stehend bei (279, 211)) - die bekannte Grenze (Figur am Weg / am Standplatz wird nicht gemieden). 215 verlor nichts.
Kern 149: kein Halt UNERWARTETER SCHADEN; Einheit 216 verlor 600 Leben (12500 -> 11900), Ursache nicht untersucht.
Offen (Vorschlag): fuer Arbeiter mit gelesenem Wegplan nur neu planen, wenn sich ihr Wegplan aendert - nicht bei jedem Schritt.

### Kern 151 - Arbeiter mit gelesenem Weg loesen nur bei neuem Weg einen Plan aus; Waechter PLAN FLATTERT (23.11. 20:46); nicht im Spiel gelaufen

Daniel 23.11.2026 20:41 "Ja, so bauen" auf "Soll bei Arbeitern nur noch neu geplant werden, wenn sich ihr gelesener Weg aendert?".
Gebaut (gruppe.rs, lib.rs VERSION 151, gruppenplan.py; samurai_kern_151.dll im Modulordner):
- Die Menge "Nahkaempfer in der Naehe" (Signatur, "Feind gezogen", "Nahkaempfer in Reichweite") enthaelt keinen Arbeiter mehr, der einen
  gelesenen Wegplan hat - der Plan kennt seinen Weg (Kern 149). Steht er (kein Wegplan), gelten die alten Regeln.
- "Arbeiter auf dem Weg": gemerkt wird je Arbeiter das ENDE seines Wegplans beim letzten Plan (plan_wege: Nummer -> Feld). Ausgeloest wird,
  wenn ein Weg durch die Reichweite eines Mitglieds fuehrt und sein Ende ein anderes ist als gemerkt. Derselbe Weg loest nie zweimal aus.
- Waechter PLAN FLATTERT (Werte-Zeile "flattern 10 100"): 10 Plaene derselben Gruppe in 100 Takten -> Halt mit den Gruenden und ihrer Zahl.
  Grenze = eigene Wahl; gemessen (Plaene je Gruppe in 100 Takten, Kern-Protokolle): Messlauf 137 hoechstens 6, Messlauf 138-141 10 bis 15.
Pruefung der Annahme an den Daten (messlauf141_pfad.txt): Arbeiter 240 wechselte das Ende seines Wegs im ganzen Lauf 6-mal, 241 4-mal.
Tests: arbeiter_auf_bekanntem_weg_loest_keinen_plan_aus_messlauf141_kern151, plan_flattert_haelt_an_kern151, Python-Test um die Zeile
flattern erweitert. Negativlaeufe N1-N5 rot (kern151_negativ.py, Ergebnis in negativlauf_kern134.txt). cargo test 174 bestanden, 4 uebersprungen.
Grenzen: weicht ein Arbeiter von seinem gelesenen Weg ab (Messlauf 139: 6 von 153 Faellen um 10 Felder oder mehr), merkt das nur der
Halt UNERWARTETER SCHADEN. Die anderen Gruende ("Feind gezogen" 28-mal in Messlauf 141) sind nicht angefasst.
Vorhersage naechster Messlauf: "Nahkaempfer in der Naehe" ist nicht mehr der haeufigste Grund; kein Halt ZIEL SPRINGT. Widerlegt, wenn
"Nahkaempfer in der Naehe" wieder der haeufigste Grund ist oder PLAN FLATTERT mit Arbeiter-Gruenden haelt.

### Messlauf 142 (Kern 151, 23.11. 20:53) - Halt Takt 2308: PLAN FLATTERT (der neue Waechter fing meinen eigenen Fehler) -> Kern 152

Belege: data/research/sichtformel_20261122/messlauf142_{kernlog,spur,pfad}.txt (ab Byte 197109745 / 570245704 / 129440).
Halt: "PLAN FLATTERT 10 Plaene in 100 Takten (seit Takt 2246): 9 x Arbeiter auf dem Weg; ..." [Art 24], Truppe 69.
Gemessen: "Arbeiter 223 ist auf dem Weg" bei Takt 2246, 2252, 2256, 2260, 2268, 2276, 2284, 2292, 2300, 2308 - ab 2260 alle 8 Takte.
Arbeiter 223 wechselte das Feld alle 16 Takte (2260, 2276, 2292, 2308; awk ueber messlauf142_spur.txt), sein Laufziel blieb (292, 249)
(alle 6 Spurzeilen 2240-2308), in samurai_pfad.log steht in der Zeit kein neuer Wegplan fuer ihn.
Ursache: Kern 151 nahm als "neuer Weg" das aus dem Wegplan ERRECHNETE Ende. Das wechselt zweimal je Feld: der Zeiger im Wegplan rueckt beim
Beginn eines Schritts weiter (processUnitMove 0x00578C40, movementRelated == 8), der Ort (Feinort / 8) erst in der Mitte des Schritts - in
der ersten Haelfte fehlt dem errechneten Weg ein Schritt. Das erklaert auch den Befund aus Messlauf 139 "118 von 153 um genau 1 Feld daneben".
MEIN FEHLER: "Annahme an den Daten geprueft" (Kern-151-Eintrag oben) war falsch belegt - samurai_pfad.log schreibt nur bei neuem Laufziel,
nicht bei neuem errechneten Ende (Gedaechtnis feedback_gemessen_a_geurteilt_b ergaenzt).
Kern 152 (gebaut, nicht im Spiel gelaufen): Lage.wegziel = Laufziel des Spiels je feindlichem Arbeiter mit Wegplan (FAIRNESS F13);
"Arbeiter auf dem Weg" loest aus, wenn dieses Laufziel ein anderes ist als beim letzten Plan. Test erweitert (errechnetes Ende wechselt,
Laufziel bleibt -> kein Plan), Negativlauf N6 rot, N1-N5 weiter rot. cargo test 174 bestanden, 4 uebersprungen; pytest 1317 bestanden.
Bis zum Halt: 83 Plaene, Gruende: 25 Feind gezogen, 19 Arbeiter auf dem Weg, 15 erzwungen, 9 Nahkaempfer in der Naehe (Messlauf 141 bis
Takt 2795: 113) - die Regel aus Kern 151 fuer "Nahkaempfer in der Naehe" wirkt, soweit der Lauf kam.
Offen: der errechnete Weg ist in der ersten Schritthaelfte einen Schritt zu kurz (welt.rs weg_aus_plan) - betrifft die Schadensrechnung
aus Kern 149 um ein Feld; noch nicht behoben.

### Messlauf 143 (Kern 152, 23.11. 21:15) - Halt Takt 2483: PLAN FLATTERT, 8 x "Nahkaempfer in der Naehe" - Ausloeser nicht benennbar

Belege: data/research/sichtformel_20261122/messlauf143_{kernlog,spur,pfad}.txt (ab Byte 197333294 / 570782461 / 166606).
Halt: "PLAN FLATTERT 10 Plaene in 100 Takten (seit Takt 2427): 8 x Nahkaempfer in der Naehe; 1 x Losgehen vom Sammelpunkt; 1 x eigene Hilfe am Stand".
Truppe 75 (Einheit 213, bei (211..214, 224..225)). Die Plaene kommen in Paaren: Takt 2427/2428, 2433/2434, 2474/2475, 2482/2483.
Kern 152 wirkt: "Arbeiter auf dem Weg" 0-mal unter den haeufigsten Gruenden (Messlauf 142: 19); ganzer Lauf bis 2483: 90 Plaene, davon
29 Nahkaempfer in der Naehe, 28 Feind gezogen, 16 erzwungen.
Ursache NICHT gefunden. Gemessen (Wiedergabe der Spur je Einheit, python ueber messlauf143_spur.txt):
- im Umkreis 14 Felder um 213 hat von Takt 2420 bis 2483 keine fremde Einheit eine Spurzeile (kein Arbeiter in seiner Naehe-Weite 10);
- im Umkreis 60 Felder hat nur ein feindlicher Kaempfer eine Zeile: Speertraeger 229 (Art 24) bei Takt 2483, 36 Felder weit (Naehe-Weite 50).
Die Spur zeigt also keine Einheit, die an den acht Takten in die Menge kam oder sie verliess. Vermutung (ungeprueft): die Menge wechselt durch
etwas, das die Spur nicht schreibt - Sichtschranke (Einheit sichtbar / nicht sichtbar) oder Wegplan da / nicht da (Kern 151 nimmt Arbeiter
mit Wegplan aus der Menge; hat ein Arbeiter einen Takt lang keinen Wegplan, kommt er fuer einen Takt hinein - das wuerde die Paare erklaeren,
aber in Weite 10 stand keiner).
Es fehlt die Messung: der Grund nennt nicht, WELCHE Einheit dazukam oder ging. Vorschlag: jede Zeile "neu planen" nennt die Nummern, die
in die Menge kamen oder sie verliessen (Art, Ort, Abstand, Wegplan ja/nein).

### Kern 153 - nur Messung: der neue Plan nennt, wer in die Menge der Nahkaempfer kam oder ging (23.11. 21:43)

Daniel 23.11.2026 21:41 "Ja, bauen und messen". Zeile "gruppe tick T: Menge Nahkaempfer - dazu: [nr (Art, Ort, Felder, Wegplan ja/nein)];
weg: [nr (Art, alt -> jetzt, Felder, Wegplan) | nicht mehr in der Lage]" bei jedem neuen Plan, wenn sich die Menge geaendert hat. Kein
Verhalten geaendert. Test neuer_plan_nennt_die_nahkaempfer_die_kamen_und_gingen_kern153, Negativlaeufe N1/N2 (kern153_negativ.py);
cargo test 175 bestanden, 4 uebersprungen. samurai_kern_153.dll im Modulordner.

### Messlauf 144 (Kern 153, 23.11. 21:45) - Halt Takt 2731 PLAN FLATTERT; der Ausloeser hat jetzt einen Namen

Belege: data/research/sichtformel_20261122/messlauf144_{kernlog,spur,pfad}.txt (ab Byte 197579607 / 571416392 / 211511).
Bis zum Halt 117 Plaene, 55 davon "Nahkaempfer in der Naehe"; 63 Zeilen "Menge Nahkaempfer". Gezaehlt je Zeile (python ueber die 63 Zeilen):
- 20 Zeilen: eine Einheit "nicht mehr in der Lage - tot oder nicht sichtbar";
- 18 Zeilen: dieselbe Einheit ist hoechstens 3 Takte spaeter wieder da (Beispiel Truppe 91: Assassine 241, Art 73, 44-46 Felder weit,
  weg bei Takt 2709, wieder da bei Takt 2710);
- 17 Zeilen: ein Kaempfer kommt in die Naehe; 5: ein Arbeiter bleibt stehen oder kommt in die Naehe; 3: ein Arbeiter geht los
  (bekommt Wegplan, Kern 151 nimmt ihn heraus); 2: geht aus der Naehe.
Also: 38 von 63 Zeilen sind Einheiten, die der Liste fuer 1 bis 3 Takte fehlen und wiederkommen - jedes Mal zwei Plaene (das Paar-Muster
aus Messlauf 143). Fuer Schuetzen gibt es dagegen seit Kern 44/52 ein Gedaechtnis (gesehen, weg_nach Takte); fuer Nahkaempfer nicht.
Nebenbefund: Arbeiter am Arbeitsplatz neben der Einheit (Art 7: 237, 249, 239, 5-7 Felder) loesen beim Stehenbleiben und beim Losgehen
je einen Plan aus (8 Zeilen) - Folge von Kern 151.
Vorschlag: Nahkaempfer bekommen dasselbe Gedaechtnis wie Schuetzen (fehlt einer weniger als weg_nach Takte, zaehlt er mit seinem letzten
Stand weiter). Danach: Arbeiter loesen nur aus, wenn sie in Reichweite kommen (Ort oder Weg), nicht beim Stehenbleiben/Losgehen ausserhalb.

### Blindes Auge - Kern 154, nur Messung (23.11. 21:51); nicht im Spiel gelaufen

Daniel 23.11.2026 21:46 "sind sie tot/werden neu rekrutiert oder geht es um ein blindes auge?", 21:48 "Ja, am Auge beheben".
Belegt: Assassine 241 (Messlauf 144) steht laut Spur seit Takt 1452 unveraendert bei (217, 265), Leben 12500, Kennung 34279; zwischen Takt
2660 und 2731 keine Spurzeile. Sie fehlte der Lage des Planers bei Takt 2709 und war bei 2710 wieder da. Nicht tot, nicht neu - blindes Auge.
Welt.lesen ueberspringt einen Platz bei Art <= 0, logicalState (+0x8C) == 0 oder dying (+672) != 0; der Planer nimmt zusaetzlich nur
Zustand (+704) != 0. Welches davon einen Takt umspringt, ist NICHT gemessen. Bekannt seit Kern 41 (17.11.: 66.471-mal in Probe 33).
Kern 154 schreibt je ausgelassener Einheit, die im Takt davor da war, eine Zeile nach ucp/villagestudio/samurai_auge.log:
"takt nr art_vorher art logik stirbt zustand leben plaetze" (auch: Platz oberhalb der Plaetze-Zahl; Zustand 0 bei Einheit in der Liste).
Kein Verhalten geaendert. Test war_da_findet_nur_einheiten_des_letzten_lesens_kern154; cargo test 176 bestanden, 4 uebersprungen.
Das Lesen selbst (unsafe, Spielspeicher) ist NICHT durch einen Test gedeckt - geprueft wird es erst im Messlauf.
Totschlagtest vorab: Die Messung taugt nur, wenn samurai_auge.log fuer die Takte Zeilen hat, an denen "Menge Nahkaempfer ... nicht mehr
in der Lage" im Kern-Protokoll steht. Steht dort nichts, liegt das Verschwinden nicht im Lesen, sondern dahinter (Lage / Planer).

### Messlauf 145 (Kern 154, 23.11. 21:58) - blindes Auge gemessen; Kern 155 behebt es (nicht im Spiel gelaufen)

Belege: data/research/sichtformel_20261122/messlauf145_{kernlog,spur,pfad,auge}.txt. Halt Takt 2926 PLAN FLATTERT (10 x Nahkaempfer in der Naehe).
samurai_auge.log: 1.210 Zeilen bis Takt 2926 (awk ueber messlauf145_auge.txt):
- 1.202: Einheit lebt, steht in der Liste, Zustand (+704) fuer genau EINEN Takt 0 (alle Folgen Laenge 1; 775 davon Bogenschuetzen Art 22,
  70 Assassinen Art 73, 50 Speertraeger Art 24);
- 5: dying gesetzt, 3: Art <= 0 und logicalState 0 (Leben <= 0 - echte Tode).
Gegenprobe: 27 von 27 Meldungen "nicht mehr in der Lage" im Kern-Protokoll haben eine Auge-Zeile im selben oder vorigen Takt, alle Zustand 0.
Ursache (types.json, UnitState): 0 = US_DETERMINE_NEXT_STATE - die Einheit waehlt ihren naechsten Zustand; der Spielcode setzt ihn an 286
Stellen. Elf Filter im Kern (zustand != 0; gruppe.rs, bereit.rs, spur.rs) hielten 0 fuer "keine Einheit". Die Spur zeigt es nicht, weil
sie denselben Filter hat und kurzes Fehlen erst nach WEG_NACH (50) Takten schreibt.
Kern 155 (Daniel 21:48 "Ja, am Auge beheben"): an EINER Stelle (welt.rs zustand_lesen): ein Takt Zustand 0 nach einem anderen Zustand traegt
den Zustand davor weiter; zwei Takte 0 gelten als 0. An den Daten nachgerechnet: alle 1.202 Faelle haben im Folgetakt keine 0 - alle gedeckt.
Test zustand_null_fuer_einen_takt_traegt_den_zustand_davor_kern155, Negativlaeufe N1/N2 rot (kern155_negativ.py); cargo test 177 bestanden,
4 uebersprungen; pytest 1317 bestanden. samurai_kern_155.dll im Modulordner.
Alarm: samurai_auge.log schreibt weiter - nach Kern 155 duerfen dort nur noch echte Tode (dying / Art 0) und Zustand 0 laenger als einen Takt stehen.
Vorhersage naechster Messlauf: keine Meldung "nicht mehr in der Lage" mehr fuer lebende Einheiten, kein PLAN FLATTERT aus kurz fehlenden
Kaempfern. Widerlegt, wenn samurai_auge.log wieder lebende Einheiten mit Zustand 0 fuer einen Takt zeigt oder Kern-Protokoll und Auge
weiter gemeinsam "weg und wieder da" melden.

### Messlauf 146 (Kern 155, 23.11. 22:01) - blindes Auge behoben; Halt Takt 2455 ZIEL SPRINGT

Belege: data/research/sichtformel_20261122/messlauf146_{kernlog,spur,pfad,auge}.txt (ab Byte 198139323 / 572815557 / 307435 / 36787).
Wirkung Kern 155 (grep/awk): "nicht mehr in der Lage" im Kern-Protokoll 0-mal (Messlauf 145: 27-mal bis Takt 2926); samurai_auge.log 94 Zeilen
(Messlauf 145: 1.210): 3 stirbt, 4 Art 0 (echte Tode), 87 Zustand 0 laenger als einen Takt bei 66 Einheiten - ueberwiegend Arbeiter beim
Berufswechsel (Beispiel Einheit 199: Art 1 bis Takt 696, Zustand 0 ab Takt 729, ab Takt 762 Art 13). Plaene bis Halt: 77 (28 Feind gezogen,
18 Nahkaempfer in der Naehe, 16 erzwungen).
Neuer Halt: "ZIEL SPRINGT Einheit 213: (286, 278) <-> (288, 264)" (Truppe 19, Ziel Gebaeude 19, Sammelpunkt (284, 276)). Speertraeger 213
ging von (284, 252) nach Sueden; Laufziel laut Spur: 2425 (288, 264), 2432 (286, 278), 2435 (288, 264), 2455 (286, 278). Bei Takt 2424 kam
Arbeiter 181 (Art 3, ohne Wegplan) bei (282, 264) in die Menge, 10 Felder von 213 - danach der Wechsel.
NICHT feststellbar: welche Stelle im Kern welchen der beiden Befehle gab - die Zeile "Einheit N -> Auftrag" (gruppe.rs Zeile 3741) nennt
keine Quelle; im Sammeln geben vier Stellen Wege (befehle.push, gruppe.rs 3456, 3608, 3613, 3644), dazu der Plan selbst.
Vorschlag: jede Befehlszeile nennt ihre Quelle (Plan, Sammeln-Weg, neuer Weg wegen Festhaengen, Gefahr am Punkt ...). Danach derselbe Messlauf.

### Kern 156 - nur Messung: jeder Befehl der Gruppe nennt seine Quelle (23.11. 22:04)

Daniel 23.11.2026 22:01 "Ja, bauen und messen". Neue Zeile je neuem Befehl: "gruppe tick T: Einheit N - Laufziel (x, y) von \"<Quelle>\"";
Quellen: "Angriff - Weg des Plans", "Angriff - Verwundeter meidet das Feuer", "Sammeln - Weg wie gegeben", "Sammeln - neuer Weg zum
Sammelpunkt", "Reserve - Weg zum Treffpunkt". "Laufziel springt" und der Halt ZIEL SPRINGT nennen beide Laufziele mit ihrer Quelle.
Nicht erfasst: Befehle aus sicher_warten und dem Fernkampf-Teil (eigene Rueckgabe, laufen nicht durch den Waechter "Ziel springt").
Test ziel_springt_nennt_beide_quellen_kern156, Negativlaeufe N1/N2 (kern156_negativ.py); cargo test 178 bestanden, 4 uebersprungen.

### Messlauf 147 (Kern 156, 23.11. 22:07) - Halt Takt 2807 ZIEL SPRINGT; beide Befehle aus demselben Plan

Belege: data/research/sichtformel_20261122/messlauf147_{kernlog,spur,pfad,auge}.txt (ab Byte 198360913 / 573399724 / 347174 / 39478).
Halt: "ZIEL SPRINGT Einheit 214: (174, 315) <-> (173, 314) - (174, 315) von \"Angriff - Weg des Plans\", (173, 314) von \"Angriff - Weg des Plans\"".
Truppe 53: letzter Plan bei Takt 2768 ("Losgehen vom Sammelpunkt"). Danach KEIN neuer Plan, trotzdem neue Befehle an 214 bei Takt 2775, 2791,
2807, erster Wegpunkt abwechselnd (173, 314) / (174, 315), Kette abwechselnd 6 und 5 angehaengte Schritte. 214 lief dabei stetig von
(168, 291) nach (171, 294) (Spur) - kein Pendeln der Einheit, nur des Befehls.
Ursache laut Code (gelesen, nicht im Lauf gemessen): gruppe.rs baut die Angriffskette JEDEN Takt neu aus den Zellen des Plans
(r.wegpunkte(&s.zellen)); wegpunkte() setzt einen Punkt nur, wo die gerade Linie nicht frei ist, und "frei" haengt an Feuer, Brand und
Nahkaempfern dieses Takts (gerade_frei: feuer_an + brand_an + nah_an <= grenze). Bewegt sich ein Feind, verschiebt sich ein Wegpunkt um ein
Feld, die Kette ist eine andere, die Einheit bekommt einen neuen Befehl.
Weitere Zahlen: "nicht mehr in der Lage" 0 (Kern 155 haelt); 99 Plaene; Quellen der neuen Laufziele: 61 "Sammeln - neuer Weg zum
Sammelpunkt", 18 "Angriff - Weg des Plans".
Vorschlag: die Kette wird einmal beim Planen gebaut und bis zum naechsten Plan gehalten; aendert sich die Gefahr, plant die Gruppe ohnehin neu.

### Kern 157 - ein Plan, ein Weg (23.11. 22:12); nicht im Spiel gelaufen

Daniel 23.11.2026 22:09 "Ja, bauen und messen". Die Wegpunkte der Angriffskette werden einmal je Plan gebaut (wegpunkte_je_plan, Speicher
kette_cache mit Plan-Nummer plan_gen, die bei jedem "Plan neu" hochzaehlt) statt jeden Takt mit Feuer und Nahkaempfern dieses Takts.
Test ein_plan_ein_weg_messlauf147_kern157, Negativlaeufe N1/N2 rot (kern157_negativ.py); cargo test 179 bestanden, 4 uebersprungen; pytest 1317.
GRENZE des Tests: er prueft nur die Hilfsfunktion - dass der Gruppen-Takt sie benutzt, zeigt erst der Messlauf (Gegenprobe dort: kein
"Laufziel ... von \"Angriff - Weg des Plans\"" mit neuem Laufziel ohne vorangehendes "Plan neu" derselben Truppe).

### Messlauf 148 (Kern 157, 23.11. 22:14) - Halt Takt 3209 ZIEL SPRINGT; jetzt je neuer Plan, Ausloeser am Rand der Naehe

Belege: data/research/sichtformel_20261122/messlauf148_{kernlog,spur,pfad,auge}.txt (ab Byte 198644401 / 574138893 / 396217 / 41828).
Kern 157 wirkt: jeder neue Befehl an Speertraeger 214 (Takt 3125, 3137, 3185, 3197, 3209) kommt im selben Takt wie ein "Plan neu" - keiner
mehr ohne Plan. Der Lauf kam bis Takt 3209 (Messlauf 147: 2807). "nicht mehr in der Lage" 0.
Neuer Ablauf: Truppe 53 plante bei 3137, 3185, 3197, 3209 neu, Grund "Nahkaempfer in der Naehe". Die Mengen-Zeilen: 3137 Lord 3 (Art 55)
kam bei 50 Feldern dazu; 3185, 3197, 3209 verliessen die Assassinen 249, 246, 243 (Art 73) die Menge bei 51 Feldern - sie standen still bei
(217..218, 263..265), 214 lief von ihnen weg. Die Naehe-Weite ist 2 x nah_reichweite = 50 Felder. Jeder Plan legte den ersten Wegpunkt
etwas anders ((176, 319), (178, 324), (177, 322)) - das Laufziel sprang.
Ursache: die Grenze der Naehe hat keinen Abstand zwischen "kommt dazu" und "geht weg" - wer genau am Rand steht oder an dem eine Einheit
vorbeilaeuft, loest beim Ueberschreiten jedes Mal einen Plan aus, auch 50 Felder weit weg.
Vorschlag: dazu bei <= 50 Feldern wie bisher, weg erst bei mehr als 50 + neu_ab_feldern (8) - dieselbe Weite, ab der "Feind gezogen" zaehlt.
Gemessen (python ueber die 60 Zeilen "Menge Nahkaempfer", Abstand je genannter Einheit, 5er-Stufen): 60 von 95 Nennungen liegen bei 50-54
Feldern, also genau am Rand; 0-14 Felder: 14, 30-49: 18, ab 60: 3.

### Ganze 1v2-Partie (Grumpy Neighbors, Kern 158) - Zwischenstand 23.11. 22:30: Ruckeln, Tempo, Bogenschuetzen

Daniel 22:27 "Das spiel lagged hart und das ist nicht speed 100 bitte fixe beides", 22:27 "warum bogenschuetzen sich in den tod stuerzen", 22:28
"erklaere am besten jede einheit so wie es bugged".
Gemessen (Kern-Protokoll ab Byte 199023006, data/research/partie_1v2_20261123/kernlog_stand.txt, python ueber "Plan neu"/"Verteilung"):
- Kern-Aufruf im Mittel 14-43 ms, Spitze 1.232 ms; Takt im Mittel 18-49 ms. Echte Geschwindigkeit 18,9 Takte/s (10,2 s gemessen, Takt 8434->8626).
- Rechenzeit nach Quelle bis Takt ~6400: Verteilung Speertraeger 41,0 s in 150 Aufrufen (273 ms je Aufruf, bis 40 Planungen mit je einer
  Probe-Truppe), Plaene der Speertraeger-Gruppe 7,7 s (85 ms je Plan), Truppen 7,3 s (41 ms je Plan).
- Tempowert im Speicher 200 (Lenker meldet "Tempo 100 durchgehend"); 22:31 von Hand auf 100 gesetzt ("TEMPO: 200 -> 100"). Wer 200 setzte: NICHT gefunden.
Bogenschuetzen (Spieler 3, Art 22; Spur): 168 tot 5064, 165 tot 5316, 166 tot 5450; 167 und 169 leben (0 Treffer). Alle drei Toten bekamen ab
Takt 3938 vom Fernkampf-Teil den Stand (207, 133) "in Gefahr, erzwungen", Ziel wechselnd Lord 4 (Wert 1990) / Arbeiter 177 / Assassine 230;
getroffen ab 4297-4368 von Armbrust/Bogen (Art 23/22) und Arbeitern (Art 3); 166 war ab 4298 im Nahkampf mit Arbeiter 209 und der
Laufbefehl zum Stand wurde jeden Takt durchgesetzt. Ursache (Code gelesen, fern_takt): Zielwahl nur nach Wert je Weg, ohne eigenen Verlust.
Vorschlag Ruckeln: Rechenthread - Plaene und Verteiler auf einem eigenen Faden mit Kopie der Welt; der Spieltakt liest nur und setzt fertige Befehle.

### Kern 159 - Plan: Rechenfaden (23.11. 22:33, Daniel 22:32 "Ja, so bauen")

Ziel: der Spieltakt wartet nie auf Plaene. Messung danach: >= 95 Takte/s bei Tempo 100 (Takt-Zaehlung 10 s), kern_us_max < 10 ms.
Aufbau (lib.rs, welt.rs):
1. gruppe_takt wird geteilt: gruppe_rechnen(stand, welt, tick) -> Ergebnis {Zeilen, Halts, Befehle je Auftraggeber} rechnet Truppen, Verteiler
   und Gruppen OHNE Buch und ohne Protokoll; gruppe_anwenden(z, ergebnis) schreibt Zeilen, haelt/meldet, setzt Befehle ins Buch (aktuelle Welt).
2. Im Spiel: ist kein Faden unterwegs, nimmt der Takt den Gruppen-Stand (gruppen, trupps, verteilt, verteil_lage) aus dem Zustand, kopiert die
   Welt (ohne Grabenkarte) und startet einen Faden; ist er fertig, kommt der Stand zurueck und das Ergebnis wird angewandt.
3. Waehrend der Faden rechnet: Gruppen-Befehle aus Python (GRUPPE) warten in einer Liste und werden nach der Rueckkehr gesetzt; ein
   Partiewechsel verwirft das Ergebnis (Epoche); die Schalter halt/rechenzeit_nur_melden werden gemerkt.
4. Tests rufen weiter den gleichen Weg ohne Faden (gruppe_takt = rechnen + anwenden im selben Takt).
Folgen (bewusst): Befehle und Halts kommen so viele Takte spaeter, wie der Faden rechnet (gemessen bisher 40-1.200 ms = 4-120 Takte bei Tempo 100);
die Karte liest der Faden live aus dem Spielspeicher, waehrend das Spiel weiterlaeuft.
Nicht angefasst: Python-Lenker, Buch/Haende, andere Kern-Teile (Beschuss, Feuer, Ausweichen, Bereit, Spur).

### Kern 159 - Rechenfaden gebaut und in der laufenden 1v2-Partie geladen (23.11. 22:37)

Gebaut wie im Plan oben (gruppe_rechnen / gruppe_anwenden / gruppe_faden, Welt::kopie, Warteliste fuer GRUPPE-Befehle, Epoche verwirft).
Tests: cargo test 181 bestanden, 4 uebersprungen; kopie_fuer_den_rechenfaden_kern159 mit Gegenprobe (Kopie ohne Bodenfeuer -> rot). Der Faden
selbst ist ohne Spiel nicht testbar (die Karte liest den Spielspeicher) - geprueft im Spiel:
Gemessen in der laufenden Partie (Takt-Zaehlung ueber je 10 s, shc.zustand): Kern 158 17,8 Takte/s -> Kern 159 97,8 Takte/s bei Tempowert 100.
Waechter-Zeilen des Kerns danach: kern_us_mittel 984-1.063 us, kern_us_max 15.207-16.310 us, takt_ms_mittel 10,1; im Faden 279 Plaene,
151 Verteilungen, 640 Befehle, 0 FEHLER (Protokoll ab "KERN laden: geladen samurai_kern_159").
OFFEN: faden_alter_max 131-170 Takte - ein Ergebnis kommt bis 1,7 s nach seinem Takt an (der Verteiler rechnet weiter bis 0,6 s je Aufruf);
Spitzen bis 16 ms im Spieltakt (Quelle nicht gemessen).
Tempo: Wer den Tempowert auf 200 setzte, ist weiter NICHT gefunden.

### Ganze 1v2-Partie - Assassinen und berittene Bogenschuetzen (23.11. 22:43, Daniel 22:42/22:43 mit zwei Bildern)

Bilder: data/research/partie_1v2_20261123/daniel_2242_assassinen_unter_mauer.webp, daniel_2243_assassinen_als_gruppe.webp.
Gemessen (python ueber spur_stand.txt und kernlog_stand.txt dieser Partie, bis ~Takt 50.400):
- Assassinen (Spieler 3, Art 73): 156, davon 59 tot. Bei 45 der Toten kamen Treffer von Bogenschuetzen (Art 22), 19 Speer (24), 9 Armbrust (23).
  Tod-Orte vor allem (190-209, 110-129) = unter den Mauern. Angriff auf Gebaeude 312: Plan Takt 44710 "29 Mitglieder, 79 Schuetzen,
  0 Feuerwerte ... Schaden 6925, danach 23"; Plan 45177 "23 Mitglieder, 83 Schuetzen, 9 Feuerwerte ... Schaden 19468, danach 13".
  Wirklich tot zwischen Takt 44846 und 45998: 29 von 29.
  Danach Plaene mit 82 Mitgliedern, 84-85 Schuetzen, 0 Feuerwerte, "Schaden 4" (Takt 46127, 46305, 46449) - der Plan haelt das fuer sicher.
- Berittene Bogenschuetzen (Art 74): 19, davon 12 tot, getroffen von Armbrust (23), Lord (55), Assassinen (73), Speer (24); gefuehrt vom
  Fernkampf-Teil (Beispiel Einheit 555: Ziel Lord 138, Wert 2505, Stand (282, 114), danach Feuerwerfer 239, Wert 125; tot Takt 22061).
Ursachen (Code gelesen):
1. Assassinen: der Plan rechnet sie als unsichtbar (Werte-Zeile sicht 20, Kern 65): feindliche Schuetzen schiessen nur, wenn ein sichtbarer
   eigener Kaempfer hoechstens 20 Felder entfernt steht. Ohne ihn: 0 Feuerwerte. Im Spiel wurden sie trotzdem beschossen (45 von 59 Toten).
2. Der Plan nimmt vorhergesagte Tote in Kauf, wenn das Ziel mehr wert ist (Kern 59/61, Daniel 18.11. 00:15/00:17) - 6 bzw. 10 vorhergesagte
   Tote, Angriff trotzdem.
3. Bogen- und Pferdebogenschuetzen: Zielwahl nur nach Wert je Weg, ohne eigenen Verlust (fern_takt).

### Ganze 1v2-Partie - Ende (23.11. 22:46): Rattenfaenger tot, dann SamurAI verloren

Gemessen (Spur, Zeilen "weg" der Lords Art 55): Lord Rattenfaenger (Spieler 2) weg bei Takt 41.995; unser Lord (Spieler 3, Nr 140 bei (227, 289))
weg bei Takt 65.964 - Partie verloren (Endbildschirm). Gegnergold eingenommen (Untergrenze): Rotkaeppchen 7.167, Rattenfaenger 460 (bis zu seinem Tod).
Lord-Tod: erster Treffer Takt 65.316, 576 Trefferzeilen, 149.680 Schaden. Angreifer nach fester Kennung: 26 Einheiten von Rotkaeppchen
(24 Speertraeger, 2 Bogenschuetzen), alle aus ihrer Burg bei (150..199, 100..149). Erstmals hoechstens 60 Felder vom Lord: Takt 63.663 bis
64.432; hoechstens 30 Felder: 64.143 bis 65.229. Eigene Kaempfer bei Takt 65.300: 98 Assassinen, 9 Sklaven, 8 berittene Bogenschuetzen -
davon hoechstens 40 Felder vom Lord: 8 Assassinen.
Ursache: der Kern verteidigt nur eigene GEBAEUDE (Kern 120 Lage.bedrohung: feindliche Kaempfer an eigenen Gebaeuden); einen Trupp, der auf
den eigenen Lord zulaeuft, sieht keine Stelle. Hinweis Fairness: das Laufziel fremder Kaempfer (Takt 63.401 alle auf den Lord) darf der Kern
nicht lesen (R3) - erkennbar ist der Anmarsch nur am Ort (ab ~63.700 innerhalb 60 Feldern, rund 16 s vor dem ersten Treffer bei Tempo 100).
Lenker: KeyError 3 (erstes_spiel.py:2970) ab Takt 66.203 nach dem Tod - 52 Fehler-Runden, die Probe hielt an.

### Was "lohnt" heisst - Daniel 23.11.2026 22:50 (Wortlaut im Gedaechtnis project_samurai_lohnt_wirtschaft) - Vorschlag Wertrechnung

Heute (gruppenplan.gebaeude_wert, Kern 59/61): Ziel = fester Goldwert je Gebaeudeart, Einheit = Goldpreis; Tausch gegen Goldpreis der eigenen
Toten. Daniels Massstab: kuerzeste Zeit zum Lord-Kill ueber das Wirtschaftsrennen - ein Ziel ist so viel wert, wie der Gegnerwirtschaft dadurch
an Fluss fehlt, frueh mehr als spaet.
Vorschlag (noch nicht gebaut): Wert eines Ziels = (a) Ware, die es gerade traegt oder lagert (Einheit.ladung; Kornspeicher-Inhalt), plus
(b) Fluss je Takt, der bis zum Ersatz ausfaellt (Produktion des Gebaeudes bzw. des Arbeiters x Zeit bis Neubau/Ersatz), (c) gewichtet mit dem
Wachstum der Wirtschaft (fruehe Ware zaehlt mehr). Eigene Verluste genauso: Preis der Einheit plus die Zeit, bis sie ersetzt ist.
Angriff nur, wenn der Gegner mehr verliert als wir - und keiner, dessen Plan eigene Tote ohne diesen Gewinn sagt.
Offene Fairness-Frage: Kornspeicher-Inhalt des Gegners lesen (ein Mensch sieht volle Kornspeicher am Bild) - vor dem Bau klaeren.

### Plan Wertrechnung aus dem Arbeiter-Modell (23.11. 22:57; Daniel 22:53 "dafuer habe ich doch extra die wertewebseite erstellt", 22:57 "Arbeiter modell")

Quelle: Documents/DD-Berichte/SAI/SAI_2026-11-17_arbeiter-modell.html (gemessen Probe 33-35b) + ablaufanalyse.py + data/research/arbeitsgang_*.json.
Daraus je Arbeiterart: Takte je Feld (Apfelbauer 16, Steinbrecher 17,6, Eisentraeger 18,3, Jaeger 18,6, Holzfaeller 24), Menge je Gang
(Holzfaeller 18, Apfelbauer 4/5, Jaeger 22/23, Ochse 12, Eisen 2), Abladen je Stueck (5 Takte; Eisen 11, Ochse 1), Zyklus
(Holzfaeller = Wege x 24 + 5 je Stueck + ~2.126 Takte Arbeit; Apfelbaum 2.080 Takte).
Schritte:
1. wert.py (Python, eine Stelle): Wert eines feindlichen Arbeiters zum Zeitpunkt t = getragene Ware (Einheit.ladung x Warenwert) + Fluss, der
   bis zum Ersatz ausfaellt (Menge je Gang / Zyklus x Ersatzzeit). Wert eines Gebaeudes = Vorrat darin + Fluss bis Neubau. Fruehe Ware zaehlt
   mehr (Wachstumsfaktor - Grundwert eigene Wahl, als Regler einstellbar). Eigene Verluste gleich gerechnet.
2. Bester Zeitpunkt je Arbeiter: auf dem Weg zum Lager/Kornspeicher mit voller Ladung, ausserhalb der Gefahrenweite der Schuetzen (Sichtformel).
3. Diese Groessen gehen als Werte-Zeilen an den Kern (statt wert_gebaeude/gold fest) - Plan und Fernkampf vergleichen Gewinn gegen Verlust.
4. Wertungsseite: jede neue Groesse (vernichtete Ladung, entgangene Nahrung, entgangener Fluss, eigene Verluste in Fluss) wird ein Regler mit
   Gewicht, das Daniel setzt; die Seite rechnet fertige Partien damit.
5. Nachrechnen an der verlorenen 1v2-Partie: welche Angriffe die neue Rechnung nicht geschickt haette (29 Assassinen an Gebaeude 312,
   Pferdebogen am Lord), dann neue ganze Partie mit derselben Aufstellung.
Offen fuer Daniel: Kornspeicher-Inhalt des Gegners lesen (Fairness), Warenwert (Marktpreis?) und Wachstumsfaktor als Startwerte.

### Wertrechnung Schritt 1 gebaut (23.11. 23:05); Daniel 23:00 zu den Startwerten

Daniel 23:00: Lagerinhalt "nur das was er weiss also alle ressourcen die eindeutig rein oder rausgekommen sind"; Warenwert Marktpreis "kann sie
natuerlich"; fruehe Ware "Am Anfang natuerlich viel mehr spaeter immer noch wichtig aber viel weniger ... wie viel gold der gegner ... um es zu
ersetzen. Das muesste man kalibrieren". Echtes Gegnergold ist verborgen (FAIRNESS R3/F4) - Ersatzkraft wird aus Gesehenem geschaetzt.
Gebaut: data/research/arbeiter_modell_20261117.json (aus arbeiter_alle_probe33.txt mit arbeiter_modell_bauen.py; 7 Arten: Holzfaeller 18 Holz
je 3917 Takte, Apfelbauer 4,49 je 1037, Jaeger 22,2 Fleisch je 3857, Ochse 12 Stein je 4545, Eisentraeger 2 je 3426, Steinbrecher 1 je 281,
Art 52 1 Fleisch je 7902); src/selfaware/baukasten/wert.py (fluss_je_takt, gewicht, wert_arbeiter, vorrat_geschaetzt, wert_lager; Preise aus
strategy/bilanz.PREIS); tests/test_wert.py (4 Tests, Gegenproben "Ladung zaehlt nicht" und "Vorrat unter null" rot); Modulkarte nachgezogen.
pytest 1323 bestanden. EIGENE STARTWERTE, nicht gemessen: FRUEH 2,0, FRUEH_SKALA 500 Gold, ERSATZ_TAKTE 1500 - werden Regler.
Noch nicht: Kern anschliessen (Werte-Zeilen statt wert_gebaeude/gold), Regler auf der Wertungsseite, Nachrechnen an der 1v2-Partie.

### Kern 160 - Fernkampf mit Wertrechnung und Verlust-Seite (23.11. 23:11); nicht im Spiel gelaufen

Daniel 23:05 "Ja, weiter so". Gebaut: Werte-Zeilen arbeiter_wert <art> <preis> <fluss>, ersatz_takte, frueh (gruppenplan.werte_text aus
baukasten/wert.py); Werte::wert_arbeiter (wie wert.py); Fernkampf-Zielwahl nimmt fuer feindliche Arbeiter diesen Wert (Ersatzkraft = gesehener
Fluss aller feindlichen Arbeiter x Takt); neu: ein Ziel wird ausgelassen, wenn der erwartete eigene Verlust auf dem Weg zum Stand
(eigener Goldwert x Anteil Leben, den der Weg kostet) mindestens so gross ist wie sein Wert - Zeile "Fernkampf - Einheit N: Ziel ... ausgelassen".
Nachgerechnet an der 1v2-Partie (kernlog_ende.txt, spur_ende.txt): 2541 Fernkampf-Wahlen, 340 auf gemessene Arbeiterarten, 42 davon trugen etwas;
Wert im Median alt 10 -> neu 25,9 Gold - ohne Verlust-Seite waeren Arbeiter reizvoller geworden, darum die Verlust-Pruefung im selben Kern.
Tests: arbeiter_wert_aus_ladung_und_fluss_kern160, fernkampf_laesst_ziel_aus_wenn_der_weg_mehr_kostet_kern160 (Gegenproben rot),
test_werte_zeilen_fuer_den_kern_kern160; cargo test 183 bestanden, 4 uebersprungen; pytest 1324 bestanden.
Noch nicht: Plan der Gruppen (Beute/Tote, Assassinen-Sicht), Lager-/Kornspeicherwert aus gesehenen Lieferungen im Kern, Regler auf der Wertungsseite.

### Kern 161 - Wert eigener Einheiten (23.11. 23:16; Daniel 23:13); nicht im Spiel gelaufen

Daniel 23:13 "einheiten die schon beim gegner sind sind natuerlich besonder wertvoll ... wertigkeitsbonus je nachdem wie viel einheiten wir haben/
gold wir haben und wie nah sie am gegner sind ... moeglichst wenige sollten sterben ausser wenn es sich wirklich lohn. Spaeter wenn man mehr hat kann
man auch hoehere risk/rewards eingehen".
Gebaut: eigene Einheit = Goldpreis x (1 + Anlauf-Takte vom eigenen Lord / 2000) x (1 + 2 / (1 + Armeewert / 500)) - Werte-Zeile eigen_wert,
je Takt von der Gruppe gesetzt (Armeewert = Goldpreis aller eigenen Kaempfer, Anlauf = mittlerer Schachabstand Lord -> Gruppe x Tempo).
Wirkt ueberall, wo der Kern den Goldpreis eigener Einheiten nimmt (gold_eigen): Fernkampf-Verlust (Kern 160) und Tausch-Rechnung der Plaene.
Startwerte 2000 / 2 / 500 eigene Wahl (wert.py ANLAUF_SKALA, KNAPP, KNAPP_SKALA) - Regler.
Tests: eigener_wert_nach_anlauf_und_knappheit_kern161 (Gegenprobe rot), Python-Test um die Zeile erweitert; cargo test 184, pytest 1324.
Grenze: dass die Gruppe den Faktor je Takt setzt, prueft kein Test - nur der Lauf (Zeilen "Plan neu" mit anderer Tausch-Entscheidung).

### Fehlerliste mit Status (23.11. 23:19)

Daniel 23:18 "ja. wie gesagt die wertung ist alles". Blatt: Documents/DD-Berichte/SAI/SAI_2026-11-23_fehlerliste.html - 10 heute gemessene Fehler
mit Stand und alle 364 GitHub-Issues (142 offen, 222 geschlossen; gh issue list, data/research/fehlerliste_20261123/issues.json).
"geschlossen" heisst nur im Backlog geschlossen, nicht in einer Partie nachgemessen. Naechster Schritt: je offenem Fehler eine Groesse in der
Wertung (Waechter-Meldung oder Messgroesse der Wertungsseite), damit jede Partie zeigt, welcher Fehler noch auftritt.

### Fehler als Messgroessen je Partie (23.11. 23:22; Daniel 23:19 "Ja, so bauen")

Gebaut: src/selfaware/telemetry/fehler_wertung.py (Kern-Protokoll + Spur ab Partiestart) mit lord_bedroht_takte, tod_unerwartet, tempo_falsch,
befehl_alter_max, ziel_springt; tests/test_fehler_wertung.py (Gegenprobe rot); probe_1v2.py schreibt am Partieende eine Zeile "fehler_wertung".
Nachgerechnet an der 1v2-Partie (kernlog_ende.txt, spur_ende.txt, Spieler 3): lord_bedroht_takte 3.234, tod_unerwartet 166, tempo_falsch 5.621
(nur Rechenzeit-Zeilen - zaehlt nur langsame Takte, untere Grenze), befehl_alter_max 978 Takte, ziel_springt 515.
Startwerte eigene Wahl: LORD_WEITE 60 Felder, LORD_FEINDE 5, TEMPO_SOLL 100. pytest 1326 bestanden.
Noch nicht: diese Groessen als Regler auf der Wertungsseite (wertung.MESSGROESSEN ist je Einheit gebaut - Partie-Groessen brauchen eine eigene Zeile).

### Fehlergroessen als Regler auf der Wertungsseite (23.11. 23:24; Daniel 23:22 "Ja, weiter so")

wertung.py: 5 neue Messgroessen (lord_bedroht je 100 Takte, tod_unerwartet, tempo_falsch je 100 Zeilen, befehl_alter je 100 Takte, ziel_springt),
Startgewicht -1 (eigene Wahl); regler_lesen ergaenzt jede Messgroesse, die in regler.json noch fehlt, mit ihrem Startwert (gesetzte bleiben);
fehler_einheit() haengt je Partie eine Zeile "Partie (Fehler)" aus data/research/wertung/fehler_je_partie.json an (1v2-Partie eingetragen:
lage_20261123_222552_i2_sp3). probe_1v2.py schreibt die Datei am Partieende. Test test_wertung_zeigt_neue_groessen_als_regler_und_partie_zeile
(Gegenprobe ohne Ergaenzung rot); pytest 1327. NICHT am Bildschirm geprueft: wie die Wertungsseite die neue Zeile und die Regler anzeigt.

### Prioritaet (23.11. 23:26): Daniel 23:25 "lord verteidung ist nicht so wichtig fuers erste das ist ein anderes modul mir waere es wichtig mich auf das raiden zu fokussieren und den lord so frueh wie moeglich killen" - Lord-Verteidigung zurueckgestellt.

### Assassinen-Sicht korrigiert (23.11. 23:30; Daniel 23:27 "Ja, so bauen")

Gemessen (data/research/partie_1v2_20261123/assassinen_beschuss_messung.txt, python ueber spur_ende.txt): 13.776 Fernkampf-Treffer auf
eigene Assassinen; 13.103 (95 %) ohne sichtbaren eigenen Kaempfer hoechstens 20 Felder entfernt (die Melder-Regel sagte: kein Beschuss);
Abstand Schuetze-Assassine Median 25 Felder; Zustand beim Treffer 106: 7.263, 101 (laeuft): 5.313, 1: 1.071.
Geaendert: gruppenplan.UNSICHTBAR = {} - Assassinen sind fuer den Plan sichtbar wie jede Art (vorher sicht 20, Daniel 18.11. 19:19). Rueckweg
im Kommentar. Test kern65 umgeschrieben, Gegenprobe mit alter Regel rot; pytest 1327. Kein neuer Kern noetig (Werte-Zeile sicht 0).
Nicht nachgerechnet: wie der Plan bei Takt 44.710 mit sichtbaren Assassinen entschieden haette (der Plan laesst sich ohne Spiel nicht neu rechnen).
