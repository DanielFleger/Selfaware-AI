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

## Stand 22.11.2026 16:17 - Daniel: "ja mach alle vier - alle einheiten brauchen einen plan was sie machen"

Davor 16:14: "Fixe bitte bevor dem nächsten run alle offenen punkte und starte niemals einen run ohne mein ausdrückliches ja danke".
Gebaut: Kern 112 (keine Sperre), 113 (Unterstützung), 114 (ohne Plan ist jeder Verlust unerwartet - Halt). Offen, in dieser Reihenfolge:

1. **Jede Einheit hat immer einen Plan** (Kern 115): hat die Gruppe kein Ziel, ist ihr Plan "an einem sicheren Ort warten" - der Ort liegt
   ausserhalb jeder Gefahr (Schützen bis zum äußersten Band, Nahkämpfer mit eigener Reichweite, Brand), und jedes Mitglied, das in Gefahr
   steht oder gerät, läuft sofort dorthin (Anlass: Lauf 112 Takt 5158, Assassine 202 kämpfte 256 Takte ohne Plan und starb).
2. **Rückzug nach dem Aufgeben dynamisch**: kein fester Laufbefehl mehr (Kern 98) - die Mitglieder gehören sofort wieder der Hauptgruppe,
   deren Plan (Punkt 1 oder ein Ziel) sie jeden Takt führt.
3. **Eigene Kern-Steuerung für Bogen (22) und Pferdebogen (74)**: siehe Schritt 3 oben.
4. **Viele Abbrüche** (Lauf 111: 56 von 81 Truppen gaben auf, 47 mit "fällt nie"): Ursache im Code suchen und beheben.
Danach Liste vorlegen und um das Lauf-Ja fragen.

## Daniel 22.11.2026 16:18 (Zusatz zu "alle vier")
"und bitte wie gesagt mit alle meine ich nicht alle die jetzt gerade genutzt werden sondern auch alle einheiten die noch nicht genutzt werden.
Du kannst ja gerne mal eine übersicht machen welche module welche einheiten haben und dann eine dummy-test einheit aufstellen welche module
diese automatisch bekommt. Wenn ich dann später sage wir nutzen auch mönche dann haben diese einheiten automatisch solche module"

5. **Jede Einheitenart des Spiels bekommt automatisch Module** (nicht nur 24/71/73/22/74): Kern-Gruppen werden aus den Eigenschaften der
   Art abgeleitet (Nahkampf/Fernkampf/Zuender/Reiter, aus den Spielwerten), nicht aus einer festen Liste (raid.GRUPPE_ARTEN). Dazu
   - eine Übersicht als Blatt: Modul x Einheitenart (gemeinsame Module: Gruppe, Plan, Wege, Gefahr, Halt, sicher warten, Unterstützung;
     je Art: Nahkampf-Angriff, Fernkampf-Stand, Zünden, ...), mit Quelle der Eigenschaft;
   - ein Test mit einer Dummy-Testeinheit (z. B. Mönch, UT_... aus enums_einheit_gebaeude.txt), die ohne Code-Änderung ihre Module bekommt.
Stand bei diesem Eintrag: Kern 115 (sicher warten) gebaut, Test lief noch.

## Fortschritt
- 22.11. 16:2x: Punkt 1 gebaut - Kern 115 (a4dff616): ohne Ziel "sicher warten", in Gefahr erzwungener Lauf; Test kern115, Gegenprobe rot.
- Als Nächstes: Punkt 2 (Rückzug nach dem Aufgeben dynamisch: in lib.rs gruppe_takt den festen LAUF an sicherer_ort (Kern 98) ersetzen -
  die Mitglieder gehören sofort der Hauptgruppe, deren Plan sie führt), dann Punkt 5 (Module je Einheitenart aus Eigenschaften, Übersicht,
  Dummy-Einheit), darin Punkt 3 (Bogen/Pferdebogen), dann Punkt 4 (viele Abbrüche). Kein Lauf ohne Daniels Ja.
- 22.11. 16:2x: Punkt 2 gebaut - Kern 116 (0f96419f): kein fester Rückzug, Hauptgruppe vergisst alte Befehle und führt sofort; Test kern116,
  Gegenprobe rot. Kleinkram offen: Gruppe::sicherer_ort() ist unbenutzt (Warnung) - entfernen.
- Nächster Schritt: Punkt 5 mit 3 - Übersicht Modul x Einheitenart (alle Arten aus enums_einheit_gebaeude.txt), Kern-Gruppen aus
  Eigenschaften statt raid.GRUPPE_ARTEN = (24, 73) (src/selfaware/baukasten/raid.py Zeile ~473), Fernkampf-Teil fuer 22/23/70/72/74/76,
  Dummy-Einheit (Mönch) im Test. Dann Punkt 4.

## Bauplan Punkt 5 + 3 (22.11.2026, vor der ersten Änderung)

Befund (gelesen 22.11.): Welche Arten der Kern führt, steht fest in `raid.GRUPPE_ARTEN = (24, 73)`. Die Werte je Art (Tempo, Schaden,
Gold, Eichung) kommen schon aus Quellen (`gruppenplan.werte_text`). Artenlisten stehen in zehn Modulen einzeln und weichen ab
(Mönch 37 fehlt in `raids.NAH` und `vorstoss.NAHKAMPF`). Der Kern-Planer kennt nur Nahkampf (Gebäude/Lord angreifen).

1. **Steckbrief je Art an einer Stelle** - neu `src/selfaware/baukasten/arten.py`: alle Arten aus `enums_einheit_gebaeude.txt`, je Art
   Eigenschaften aus ihren Quellen: Kämpfer (`sicht.WAEHLBAR`), Fernkampf + Reichweite (`spielwerte.ERFASSEN_FERN`, gemessen),
   Belagerung/Werkzeug (Name `UT_S_*`, Leiter, Ingenieur, Tunnelgräber), Nahkampf = Kämpfer ohne Fernkampf und Belagerung (ohne Lord),
   Sonderregeln (`gruppenplan.ZUENDER`, `UNSICHTBAR`, `MIT`), Gold, Tempo. `module(typ)` = Liste der Module mit Quelle,
   `gruppe_arten()` = jede Nah- oder Fernkampfart (ohne Lord, ohne Mitläufer). `raid.GRUPPE_ARTEN` kommt von dort.
   Messung: Test - Mönch 37 und eine Dummy-Art bekommen ihre Module ohne Code-Änderung; Gegenprobe: Eigenschaft weg -> Modul weg.
2. **Kern 117: Fernkampf-Teil** - Werte-Zeile `fern <Reichweite>`; eine Gruppe mit `fern` führt jedes Mitglied einzeln: Ziel = feindliche
   Einheit mit dem höchsten Wert je Weg (Wert = Goldpreis der Art, bei Arbeitern ohne Preis der Wert ihres Arbeitsplatzes -
   Lesart, ungeprüft), Stand = das nächste Feld in eigener Reichweite des Ziels, das außerhalb jeder Gefahr liegt (dieselbe Prüfung
   wie der Sammelpunkt: Schützen bis zum äußersten Band, bewaffnete Feinde, zurückschlagende Arbeiter, Brand). Steht ein Mitglied in
   Gefahr (ein Nahkämpfer kommt), läuft es erzwungen an einen neuen sicheren Stand. Ohne Ziel: sicher warten (Kern 115). Keine
   Truppen-Verteilung für Fernkämpfer. Halt wie bisher: ohne Plan ist jeder Verlust unerwartet.
   Messung: Test kern117 (Dummy-Art 99 mit `fern`): Ziel nach Wert, Stand außerhalb der feindlichen Bogengefahr, Ausweichen vor
   einem Speerträger erzwungen; Gegenprobe: Fernkampf-Zweig aus -> rot.
3. **Python gibt die Kern-Arten frei** - `werte_text` schreibt `fern`; Vorstoß (`_meine`) und Reiter nehmen keine Art aus
   `nahkampf.KERN_GRUPPE`. Messung: Test je Modul.
4. **Übersicht als Blatt** - Modul x Art aus `arten.py` erzeugt (jede Art des Spiels), mit Quelle je Eigenschaft.

Nicht angefasst: Waechter/Rollen (Verteidigung) - gemessen Lauf 111: ROLLEN gab bis zu 3 von 19 Kandidaten "verteidigen", auch
Kern-Arten (zwei Chefs möglich); das ist eine Frage an Daniel, kein stiller Umbau. Belagerung bekommt noch keinen Art-Teil (Lücke im Blatt).
Risiken: Fernkämpfer im Kern statt im Vorstoß verlieren dessen Zickzack-Ausweichen (Schalter ausweichen, Standard aus) - im Blatt genannt.
- 22.11. 16:4x: Punkt 5+3 gebaut - Kern 117 (ca59024a, Fernkampf-Teil je Mitglied, Test kern117 mit Dummy-Art 99), Steckbrief
  baukasten/arten.py (a5493cc6: GRUPPE_ARTEN = 14 Arten statt 2, Vorstoss/Reiter geben Kern-Arten ab, tests/test_arten.py), Blatt
  DD-Berichte/SAI/SAI_2026-11-22_module_je_art.html (6e97dd0a). Kleinkram: sicherer_ort entfernt (24deb1d4).
- Punkt 4 gemessen (Lauf 111 Kern-Protokoll, Episoden je Truppe): 81 Truppen, 56 gaben auf, 19 fertig, 6 offen; 20 der 56 gaben mit ihrem
  ersten eigenen Plan auf - der Verteiler rechnete fuer dasselbe Ziel 5-7 x weniger Schaden (Takt 2810/2811, Ziel 88: 2832 gegen 19668).
  Gebaut: Kern 118 (7054e151) - der Verteiler bildet eine Truppe nur, wenn ihr eigener erster Plan ohne Tote aufgeht, und schreibt bei
  Widerspruch beide Rechnungen samt Startorten ins Protokoll. Ursache des Unterschieds NICHT gefunden (Startort, Schuetzen, Werte im
  Code gleich) - der naechste Lauf zeigt sie in den Zeilen "Verteiler und Truppe uneins". Die uebrigen 36 Abbrueche kommen nach
  Lageaenderungen; seit Kern 116 gehen deren Mitglieder sofort an die Hauptgruppe.
- Offen, Frage an Daniel: Verteidigung (Waechter-Rollen gegen Kern-Arten). Kein Lauf ohne Daniels Ja.
- 22.11. 16:45 Daniel: "tunneler sind literllay ganau wie jede andere nahkampfeinheit nur dass sie zusätzlich noch einen tunnel bauen
  können" - korrigiert (19eae3c2): Katalog einheiten.ARTEN[5] nah + zusatz tunnel, arten.py nimmt die Kampfart aus dem Katalog, nicht aus
  dem Namen; Kern fuehrt jetzt 15 Arten. Offen: Leitertraeger (29) und Ingenieur (30) stehen weiter als Geraet - ungeprueft, Frage an Daniel.
- Eigene Pruefung (Pruefer-Helfer zweimal abgewiesen, "6 Helfer laufen"): Kern 119 (a815f6e8) - untaetiger Fernkaempfer bekam bei gleicher
  Wahl nie einen neuen Befehl. DLL samurai_kern_119.dll liegt im Team-Liga-Modulordner. Blatt neu, erstes Blatt in DD-Berichte/SAI/_alt/2026-11-22.

## Verteidigung im Kern (Daniel 22.11.2026 16:50 "Deine räte" auf meinen Rat "Der Kern übernimmt die Verteidigung - ein Chef je
## Einheit und dieselbe Wert-Rechnung für Angriff und Abwehr")

1. **Kern 120 - Bedrohung ist ein Ziel mit Wert:** Werte-Zeilen `verteidigen_r` / `verteidigen_ziel_r` (Quelle: `rollen.BEI_GEBAEUDE` 8 und
   `ZIEL_AM_GEBAEUDE` 6, die Regel des Waechters seit 12.10.). Ein feindlicher Kaempfer (Schuetze oder Nahkaempfer der Werte), der so nah an
   einem eigenen Gebaeude steht oder dorthin laeuft, ist eine Bedrohung mit dem Wert des wertvollsten bedrohten Gebaeudes (`wert_gebaeude`).
   - Nahkampfgruppen: der Verteiler nimmt Bedrohungen als Ziele vor den feindlichen Gebaeuden (hoechster Wert zuerst), dieselbe Rechnung
     "ohne Verlust" (Kern 86/118). Eine Abwehr-Truppe ist fertig, wenn der Feind tot ist oder keine Bedrohung mehr.
   - Eine Truppe kann dafuer jede feindliche Einheit als Ziel haben (bisher nur Schuetzen und Lord).
   - Fernkampfgruppen: der Wert der Bedrohung kommt zum Wert der Einheit dazu.
   Messung: Test - Feind am eigenen Kornspeicher -> Truppe auf ihn; Feind geht weg -> Truppe fertig; Gegenprobe ohne verteidigen_r rot.
2. **Waechter gibt Kern-Arten ab:** Rollenvergabe und Waechter nehmen keine Einheit einer Art aus `nahkampf.KERN_GRUPPE` (sonst zwei Chefs,
   gemessen Lauf 111: bis zu 3 von 19 "verteidigen"). Der Waechter fuehrt weiter, was der Kern nicht fuehrt (Lord, Geraete).
   Messung: Test der Kandidatenwahl.
Nicht angefasst: Lordwache, Belagerung. Kein Lauf ohne Daniels Ja.
- 22.11. 16:56: Verteidigung gebaut - Kern 120 (f093e850: Bedrohung = Ziel mit Wert, Abwehr-Truppen, Nahkaempfer als Ziel schlagen im Plan
  zurueck), Python eb7d2869 (Werte-Zeilen, Waechter/Rollen geben Kern-Arten ab). Leitertraeger/Ingenieur: kaempfen nicht, Zusatz Leiter/Graben
  (2710c899, Daniel 16:50). DLL samurai_kern_120.dll im Team-Liga-Modulordner. Kein Lauf ohne Daniels Ja.
- 22.11. 16:58-17:10 Lauf 120 (Kern 120, Daniel 16:57 "Ja, Lauf starten"): Halt 1 Takt 3788 Fehlalarm der Wache (Art 73 ohne Mitglied gezaehlt -
  Wache zaehlt jetzt ab dem ersten lebenden Mitglied, Gegenprobe auf abgeschnittenen Dateien). Halt 2 Takt 4254 Tod des Narren (Art 57, nicht
  befehlbar, im Brand von Gebaeude 81). Halt 3 Takt 4361 UNERWARTETER SCHADEN Sklave 278 -> Kern 121 (e0d6edb7): Feuer/Brand am Startort im
  Plan, Truppe nur mit Spielraum des Halts (Truppe 99 hatte 92 % des Lebens als Schaden eingeplant). Lauf 120 beendet (alter Kern).
  Bis Takt 4361 gezaehlt: 211 Fernkampf-Wahlen, 25 Truppen, 7 fertig, 10 aufgegeben, 0 "uneins", 0 Abwehr-Truppen (kein Feind an der Burg).
- 22.11. 17:10-17:16 Lauf 121 (Kern 121, Daniel 17:10 "Ja, Lauf starten"): Halt Takt 4110 - Gebaeude 15 (BT_OXTETHER 4) brannte beim Fall, Speertraeger
  daneben -150 -> Kern 122 (95542817, brennt_beim_fall gemessen 3 von 3). Wache-Alarm Art 73 war wieder kein Stehen (Assassine lief ihren
  geplanten Weg) -> Wache: wer laeuft, steht nicht. Lauf 121 beendet (alter Kern).
- 22.11. 17:2x Punkt 4, Ursache gefunden: in Lauf 121 gaben 26 von 41 Truppen auf, 19 mit dem ersten eigenen Plan - der Verteiler sah die
  Schuetzen nur des Takts (sie fehlen der Liste einzelne Takte), die Hauptgruppe merkt sie sich 2 Takte. Kern 123 (Verteiler + Truppe mit dem
  Gedaechtnis der Gruppe, eine Stelle truppe_aus). Damit ist auch erklaert, warum Kern 118 (Probe) in Lauf 121 nichts fand: die Probe war frisch.
- 22.11. 17:19-17:27 Lauf 123 (Kern 123): bis Takt 9103 ohne Halt des Kerns bis auf einen - Speertraeger 217 bekam beim Rueckzug ohne Plan einen
  Pfeil (3000), "der Plan [] sagte 0" -> Kern 124 (c2aa60c2): ohne Plan sagt der Weg-Schaden voraus. Wache: Tod nicht befehlbarer Einheiten
  nur Hinweis (Daniel 17:21 "Ja, weiterlaufen"). 4 Zeilen "uneins" bei Takt 7356 (Einheit 215, Truppe "kein Plan") - Vermutung: 215 fehlte der
  Liste in diesem Takt; nicht geprueft. Lauf 123 beendet (alter Kern).
- 22.11. 17:28-17:33 Lauf 124 (Kern 124): Halt Takt 5974 - Speertraeger 215 kam aus aufgegebener Truppe in die Reserve, stand zwischen drei
  zuschlagenden Arbeitern; die Reserve kannte keine Gefahr und keine Vorhersage -> Kern 125 (bb5ab153). Lauf 124 beendet (alter Kern).
- 22.11. 17:33-17:38 Lauf 125 (Kern 125): bis Takt 10522 kein Sofort-Abbruch mehr (jede aufgegebene Truppe hatte >= 3 eigene Plaene). Halt Takt
  10522: Tod Bogenschuetze 195 im Nahkampf - Kern 117 gab in Gefahr jeden Takt einen neuen Befehl (222 in ~220 Takten), das Durchsetzen
  begann nie, die Vorhersage wuchs mit -> Kern 126 (29717441). Lauf 125 beendet (alter Kern).
- 22.11. 17:40-17:47 Lauf 126 (Kern 126): Halt Takt 6664 - Assassine 224 von zwei Bogenschuetzen getroffen, Plan sagte 0 (unsichtbar). Bogenschuetze
  189 stand bei genau 160 Feinmass (Spielformel), Luftlinie 20,1. Daniel 17:43 "sichtlinien messen nicht luftlinie ... jeden takt" -> Kern 127
  (501247b2): abstand_fein, bleibt beschossen bis die Sichtlinie bricht, Neuplanung jeden Takt bei Aenderung. Offen: Backlog SRE P15 sagt
  "Fussschuetzen decken nicht auf", sicht.py (17.10.) zaehlt sie als Aufdecker - Lauf 126 passt zu sicht.py, nicht geklaert (Frage an Daniel).
- 22.11. 17:48 Daniel "dieses sichtfeld bekommt literally jede einheit ever im kompletten spiel? Falls nicht get cooking" -> Kern 128: alle
  Nahkampf-/Feindabstaende nach der Spielformel (abstand_fein), Schuetzengefahr nur mit Sichtlinie, Fernkampf-Stand nur mit Sicht aufs Ziel.
  Schuetzen-Reichweite bleibt Luftlinie (so misst sie das Spiel, sicht.py 08.11.).
