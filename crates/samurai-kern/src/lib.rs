//! SamurAI-Kern (Backlog B-115, Daniel 19.10.2026 22:33: "ja bau es in Rust"; B-145, Daniel 20.10.2026 22:34:
//! "wir brauchen absolute Kontrolle in jedem Tick des Spiels").
//! Laeuft als 32-Bit-DLL im Spielprozess (geladen von logik.lua ueber core.openLibraryHandle, Aufruf cdecl) und liest die
//! Spielstrukturen direkt - ohne Datei-Kanal. Adressen und Felder: docs/research/Spielkarte.md Abschnitt 2.
//! Stufe 1 (B-115): Einheiten je Spieler zaehlen, alle 500 Takte eine Protokollzeile.
//! S0 (docs/plans/Plan_Kern.md): Taktwaechter, Messbasis, Fehlerfang - ein Fehler schaltet den Kern ab, nicht das Spiel.
//! S1: Augen - Einheiten, Gebaeude und Grabenwache in jedem neuen Takt (welt.rs); Weltbild auf Befehl ausschreiben.
//! S2: Haende - Auftraege an uebergebene Einheiten ueber den Befehlsweg des Spiels, ein Gruppenbefehl je Takt (haende.rs).
//! S3: Wege - Erreichbarkeit ueber das Wegnetz (wege.rs); Grabenreflex: Graben am Ziel einer Kern-Einheit -> sofort neues Ziel.
//! S4a: Leitung - Weltbild jeden neuen Takt in einen benannten gemeinsamen Speicher fuer Python (leitung.rs).
//! S4b: Auftragsring - Python schreibt Auftraege in denselben Speicher, der Kern arbeitet sie im naechsten Takt ab.
//! Beschusswache: eigene Kaempfer, die stehen und Leben verlieren, werden im Takt gemeldet (beschuss.rs) - Auge, kein Verhalten.
//! Zickzack (B-174): Trupps wechseln je Feld die Richtung und weichen so Pfeilen aus (ausweichen.rs), Auftrag kommt ueber den Ring.

mod beschuss;
mod feuer;
mod haende;
mod leitung;
mod waechter;
mod wege;
mod welt;
mod ausweichen;
mod spur;
mod bereit;
mod gruppe;
mod sicht;
mod goods;
mod bauen;
mod bau;
mod traeger;
mod worker_watch;
pub mod bauer_sim;
pub mod lauf_journal;
pub mod modell;
pub mod suche;
pub mod takt;
pub mod worker_model;

use std::fs::OpenOptions;
use std::io::Write;
use std::panic::{AssertUnwindSafe, catch_unwind};
use std::sync::Mutex;
use std::sync::atomic::{AtomicBool, Ordering};
use std::time::Instant;

use haende::{Anspruch, Auftrag, Blick, Buch};
use waechter::{Ereignis, Waechter};
use welt::Welt;

pub const VERSION: u32 = 191;   // 191 (01.12.2026): worker state watch - with ucp/villagestudio/worker_watch.txt ("player <n>") a line in worker_watch.log whenever a peasant or worker of that player changes type, state or load, and when he is gone (Daniel 18:34 "baue das für alle mit allen status überhaupt für alle bauern"); 190 (30.11.2026): with "schritte 1" also every state change (+0x2C0) of the apple farmers (z tick farmer state x y) - what they do while they wait at home (Daniel 21:13 "Ja, nachbauen"); 189 (30.11.2026): the farmers' step lines only with a line "schritte 1" in the plan file, off by default (Daniel 21:03 "gut dann mache schalter dafür"); 188 (30.11.2026): a journal line each time an apple farmer is on a new tile (s tick farmer x y carrying) - walked paths, detours and picking measured (Daniel 20:55 "so nah wie möglich an 100% vorhersage"); 187 (30.11.2026): journal lines when an apple farmer starts carrying (voll) and is empty again (abgelegt) with places and ticks - how long the farmers really walk (Daniel 20:44 "Ja, messen"); 186 (30.11.2026): delivery lines count the worker reason only - 185 added hidden_in a second time (lauf40m: sum 1337, food 1318, hidden_in 19); 185 (30.11.2026): one journal line per apple delivery of the builder's player (tick, amount, running sum from the goods ledger) - to learn where the farmers lose time against the model (Daniel 20:26 "Ja, so" on lauf40m); 184 (30.11.2026): Bau-Zaehler (bau.rs, #368) - every build check, placement and preview of every player with the game's own fail/reason, the tiles of a refused real build with the branch of the tile check (Daniel 19:01 "ALLE gruende", 19:07 "Ja, so bauen"); 183 (30.11.2026): Takt-Bauer - campground clock full at 50 (measured in run lauf40, not 4000) and the units on the footprint of every refused build in the journal (next test for the refusal cause); 182 (30.11.2026): Takt-Bauer (bauen.rs, #367) - reads stock, gold, people, popularity and the campground clock every tick and builds the next plan entry in the first tick it can be paid, buys wood, sells apples down to a two-week reserve (Daniel 18:04 "bitte so bauen", 18:11 "Ja, in den Kern"); only with a plan file, without one the Kern runs as before; 181 (29.11.2026): Grund scenario_event - Szenario-Ereignis 0x1D nimmt Essen ueber applyFoodLossPercentageToPlayer (0x0041C240), vorher unbekannter Aufrufer; Ereignisse geben nie Ware (Daniel 17:30 "Lauf 3 Ereignisse"); 180 (29.11.2026): Warenzaehler laeuft auch ohne Einheiten (Siege That auf der Testkarte: keine Einheit, Kern sah keine Partie, Zaehler schrieb nichts; Daniel 17:24 "Ja nachprobe"); 179 (29.11.2026): Warenzaehler bucht Startgueter als eigenen Grund (PlayerData.startResources sinkt, UpdateStockpile bucht am Haken vorbei - vorher als Arbeiter) und Rueckgaben nach dem Aufrufer der Rueckgabe-Funktion (Haken 0x00421D70: Radierer mit Mauer / auf leerem Boden, Abriss Mensch / KI, Ueberbauen, Belagerungsgeraet vom Turm - vorher alles Abriss Gebaeude); Viertel Stein/Holz aus Radier-Rueckgaben je Grund mit Gegenprobe gegen stoneGainedFraction (Daniel 16:28 "Warenzaehler zuerst", 16:31 "Ja, so bauen"); 178 (29.11.2026): leere Aufrufe des Spiels (Ware 0 / Menge 0) eigens gezaehlt statt ungueltig; Bruchstein und Bruchpech (Ware 5/8) aus dem Spielerbestand gezaehlt wie Gold (Daniel 14:58 "mit bruchsteinen oder bruchpechen"); 177 (29.11.2026): Lauf-1-Befunde (#367) - eine von gemeldetem Essen verdeckte Ablieferung im selben Takt zaehlt als Arbeiter (hidden_in), Ware 0 ist keine Ware, die ersten 20 unmoeglichen Meldungen stehen im Bericht (Daniel 14:46 "Ja, so angehen"); 176 (29.11.2026): Gold-Gruende (#367) - Haken um neun Gold-Funktionen (Steuern, Soeldner, Rekrutieren, Markt Mensch/KI, Verbuendeter, KI-Belagerung, Gold-Spenden) melden die genaue Goldaenderung (samurai_goods_gold); 175: Gegenprobe mit der Endbildschirm-Tabelle ueber den Zuwachs seit dem Start der Zaehlung und nur gegen Arbeiter-Lieferungen (Daniel 14:18 "Ja so anfangen ... kritisch in die zukunft und arbeiten sauber"); 174 (29.11.2026): Gruende im Warenzaehler (#367) - Haken in logik.lua auf processResourceGain/Loss melden Spieler, Ware, Menge und Ruecksprungadresse (samurai_goods_event); der Aufrufer ergibt den Grund (Markt Mensch/KI, Verbuendeter, Abriss, gegessen, Bau, Rekrutieren ...), der Rest einer Lageraenderung ist ein Arbeiter, beim Gold unbekannt; unbekannte Aufrufer mit Adresse (Daniel 13:30 "das sollte es aber zeigen", 13:47 "ja gerne aber bitte auf englisch"); 173 (29.11.2026): Warenzaehler (goods.rs, #367) - jeden Takt jedes eigene Lager je Ware: rein, raus, mit dem Lager weg; Gold aus dem Spielerbestand; Gegenproben Lager-Summe = Spielerbestand und Endbildschirm-Tabelle; alle Spieler - messen ist nicht lesen, die Fairness filtert spaeter, was die KI sieht (Daniel 13:25); alle 100 Takte nach kern_goods.txt (Daniel 13:21 "ja kern bauen fuer alle ressourcen"); 172 (24.11.2026): Durchbruch - im Plan gefallene Gebaeude sind begehbar, gegen einen Lord prueft die Stufensuche feindliche Gebaeude zwischen Gruppe und Lord als Zwischenziel (Vorbild durchbruch.plane, B-170 im Archiv); fester Sammelpunkt je Ziel, hoechstens einmal wegen Gefahr verlegt (Versuch 7: sechs Sammelpunkte in 670 Takten; Daniel 23:46/23:51); 171 (24.11.2026): die Hauptgruppe schuetzt den bedrohten Lord - steht ein Feind an unserem Lord, greift jedes Mitglied den naechsten Feind am Lord an, statt auszuweichen (Versuch 7: Assassinen gingen weg, als der Lord zu ihnen lief; Daniel 23:39/23:40); 170 (24.11.2026): Lord-Pruefung immer - die Lord-Jagd ruht nur noch, wenn ein Feind an unserem Lord steht, nicht mehr bei jeder Bedrohung unserer Gebaeude (Versuch 7 Takt 59753-78345: 0 Lord-Pruefungen; Daniel 23:36/23:38); 169 (24.11.2026): Verteiler waehlt die Truppe mit den wenigsten Toten, bei gleich vielen die kleinste; Anwesende am Sammelpunkt gehen fuer jedes Ziel los, sobald es mit ihnen faellt und die Gruppe lebt (Versuch 6 Takt 119093: 193 Assassinen gegen einen Speertraeger, warteten auf den letzten; Daniel 23:05); 168 (24.11.2026): Lord-Schutz mit allen Einheiten - ein bewaffneter Feind bis 30 Felder am Lord ist Bedrohung ueberall auf der Karte (hoechster Wert); laufende Truppen gegen andere Ziele loesen sich auf, der Verteiler schickt jeder Art alle Freien (Versuch 6 Takt 82410: nur 1 Freier ging; Daniel 22:30/22:55); 167 (24.11.2026): Fernkaempfer beschiessen bei Bedrohung zuerst die Angreifer, der feindliche Lord ruht; ein Abwehr-Plan nimmt den Lord nicht als Zwischenziel (Versuch 6 Takt 56327: 16 Pferdebogenschuetzen auf Lord 138; Daniel 22:44/22:46); 166 (24.11.2026): Verluste erlaubt - Verteiler waehlt je Ziel die Truppe mit den geringsten Verlusten, mit denen es faellt; Truppe gibt nur auf, wenn das Ziel nicht faellt; bedroht ein Feind unseren Lord (30 Felder), gehen alle Freien, Verluste egal (Versuch 5: 0 Abwehr-Truppen gegen 168 Angreifer, Lord tot; Daniel 22:30); 165 (24.11.2026): Abwehr vor Lord-Jagd - solange lage.bedrohung (Anmarsch oder Feind am Gebaeude) besteht, ruht die Jagd auf den Lord, die Mitglieder gehen an die Abwehr-Truppen (Daniel 22:24); 164 (24.11.2026): Anmarsch ist Bedrohung - Laufziel bis anmarsch_r Felder an ein eigenes Gebaeude und naeher als der Feind selbst (Versuch 5 Takt 59617: 220 Truppen Rotkaeppchens, fuer Kern 120 unsichtbar; Daniel 22:20 'im keim ersticken'); 163 (24.11.2026): gegen einen feindlichen Lord gehen die Anwesenden los, sobald er in ihrem Plan faellt und die Gruppe lebt - Tote auf dem Weg in Kauf (Versuch 5 Takt 54089: 126 von 135 Assassinen warteten, weil 'alle da' nie eintrat; Daniel 22:09); 162 (24.11.2026): Lord zuerst - alle LORD_PRUEF Takte rechnet jede Gruppe den erreichbaren feindlichen Lord mit der vollen Simulation (Weg, Beschuss, Gegenwehr, Ueberleben), faellt er und lebt die Gruppe, jagt sie ihn vor jedem Hauptziel (Versuch 5: 134 Assassinen sammelten fuer den Kornspeicher, Lord mit 38.527 Leben nie gewaehlt; Daniel 22:08/22:09/22:13); 161 (23.11.2026): Wert eigener Einheiten = Goldpreis x Anlauf zum Gegner x Knappheit der Armee - gilt fuer Fernkampf-Verlust und Tausch-Rechnung der Plaene (Werte-Zeile eigen_wert; Daniel 23:13); 160 (23.11.2026): Fernkampf-Zielwahl bewertet feindliche Arbeiter nach dem Arbeiter-Modell - getragene Ware + Fluss bis zum Ersatz, frueh hoeher (Werte-Zeilen arbeiter_wert, ersatz_takte, frueh); Daniel 22:50/23:00/23:05; 159 (23.11.2026): Rechenfaden - Truppen, Verteiler und Gruppen rechnen auf einem eigenen Faden mit einer Kopie der Welt, der Spieltakt wartet nie; Ergebnis wird angewandt, sobald der Faden fertig ist (Partie 1v2 22:27: Kern-Aufruf bis 1.232 ms, 18,9 Takte/s; Daniel 22:27 'ich will keinen spuerbaren lag', 22:32 'Ja, so bauen'); 158 (23.11.2026): Werte-Zeile halt_nur_melden - die Waechter der Gruppen schreiben MELDUNG statt anzuhalten, fuer ganze Partien (Daniel 22:14 'du hast kein ganzes spiel gemacht', 22:17 ganze 1v2-Partie); 157 (23.11.2026): ein Plan, ein Weg - die Wegpunkte der Angriffskette werden einmal je Plan gebaut statt jeden Takt (Messlauf 147 Takt 2807: ZIEL SPRINGT ohne neuen Plan, Wegpunkt verschob sich um ein Feld; Daniel 22:09 'Ja, bauen und messen'); 156 (23.11.2026): nur Messung - jeder Befehl der Gruppe nennt seine Quelle (Angriff-Plan, Sammeln, Reserve ...), ZIEL SPRINGT nennt die Quellen beider Laufziele (Messlauf 146 Takt 2455; Daniel 22:01 'Ja, bauen und messen'); 155 (23.11.2026): blindes Auge behoben - Zustand 0 (US_DETERMINE_NEXT_STATE, das Spiel waehlt den naechsten Zustand) fuer einen Takt traegt den Zustand davor weiter; vorher liessen elf Filter die Einheit einen Takt aus (Messlauf 145: 1.202 Faelle, 27 von 27 'nicht mehr in der Lage'; Daniel 21:48 'Ja, am Auge beheben'); 154 (23.11.2026): nur Messung - was das Lesen der Einheiten auslaesst, obwohl es im Takt davor da war, mit den drei Merkmalen (Art, logicalState, dying) in samurai_auge.log (Messlauf 144: Assassine 241 fehlte einen Takt; Daniel 21:48 'Ja, am Auge beheben'); 153 (23.11.2026): nur Messung - jeder neue Plan nennt die Nahkaempfer, die in die Menge kamen oder sie verliessen (Messlauf 143 Takt 2483: PLAN FLATTERT, Ausloeser nicht benennbar; Daniel 21:41 'Ja, bauen und messen'); 152 (23.11.2026): 'Arbeiter auf dem Weg' erkennt einen neuen Weg am Laufziel des Spiels statt am errechneten Wegende (Messlauf 142 Takt 2308: PLAN FLATTERT, Arbeiter 223 loeste alle 8 Takte aus - das errechnete Ende wechselte zweimal je Feld); 151 (23.11.2026): ein Arbeiter mit gelesenem Wegplan loest mit seinen Schritten keinen neuen Plan mehr aus - nur ein anderes Ende seines Wegs, Stehenbleiben oder Losgehen; Waechter PLAN FLATTERT haelt an, wenn eine Gruppe zu oft neu plant (Messlauf 141 Takt 2795: ZIEL SPRINGT, 113 von 206 Plaenen 'Nahkaempfer in der Naehe'; Daniel 20:41 'Ja, so bauen'); 150 (23.11.2026): eine stehende feindliche Figur ohne Waffe haelt den Sammelpunkt figur_abstand Felder fern (figur_steht Takte auf demselben Feld), der Halt KEIN FORTSCHRITT nennt den Kampfgegner (Messlauf 139 Takt 2548, 140 Takt 2537: Speertraeger schlug vor dem Sammelpunkt auf Figur 308, Art 9; Daniel 20:22 'Ja, so bauen'); 149 (23.11.2026): der Plan rechnet den Wegplan feindlicher Arbeiter ein - Schaden fuer die Zeit, in der Gruppe und Arbeiter in Reichweite sind, sobald sein Weg dorthin fuehrt; neuer Plan, wenn ein Arbeiterweg neu durch die Reichweite eines Mitglieds fuehrt (Messlauf 138 Takt 2701, 139 Takt 2548; Daniel 19:43 'sobald er weiss dass er im weg kommen kann ... mit steigender wertigkeit', 19:48 'Ja, so bauen'); 148 (23.11.2026): nur Messung - der Kern liest den Wegplan nicht steuerbarer Einheiten (Arbeiter, Tabelle des Spiels DAT_UNIT_MOVABLE) und schreibt ihn in samurai_pfad.log (Messlauf 138 Takt 2701: Steinmetz 252 schlug Speertraeger 219 auf seinem Arbeitsweg; Daniel 19:46 'arbeiter sind ausdruecklich keine einheiten', 19:48 'Ja, so bauen'); 147 (23.11.2026): Hang - der Waechter 'kein Fortschritt' zaehlt den Ort in Achtelfeldern (Sammeln und Welle), die Laufzeit am Hang nach der Regel des Spiels in Wegsuche, Takten und Schaden fuer Arten mit der Werte-Zeile hang (belegt: Assassine), die Spur schreibt berechnetes Tempo und Hoehe der Einheit mit (Messlauf 136/137: Halt am Hang bei Takt 2134/2203; Daniel 22.11. 23:20 'Ja, so bauen'); 146 (22.11.2026): Sammelpunkt in Gefahr erzwingt keinen Plan mehr - die Gruppe verlegt ihn selbst auf das naechste erreichbare Feld hinter der Grenze (Rand sammel_r, bei grossen Gruppen ihr Platzbedarf), der Plan legt ihn gleich dorthin, wer am Punkt in Gefahr steht, laeuft auf den Punkt und zaehlt weiter als angekommen (Messlauf 136: 71 von 153 Plaenen, 22-mal derselbe Punkt wieder, 41-mal 1 bis 5 Felder daneben; Daniel 22:21 'Ja, Schleife zuerst'); 145 (22.11.2026): beim Sammeln haengt nur fest, wer neu_nach Takte auf demselben Feld steht - Ortswechsel ist Fortschritt (Messlauf 135 Takt 578: 214 lief waagerecht, die Schachdistanz blieb gleich); 144 (22.11.2026): Fortschritt beim Sammeln = Luftlinie ODER Restweg ueber die Wegpunkte wird kuerzer (Messlauf 134b Takt 456: drei Speertraeger auf einem Umweg galten als festhaengend); jede Stelle, die einen Plan erzwingt, nennt ihren Namen; 143 (22.11.2026): Werte-Zeile rechenzeit_nur_melden - im Messlauf schreibt der Rechenzeit-Waechter nur mit (Daniel 21:56 'Ja, Messlauf'); 142 (22.11.2026): neu geplant wird nur, wenn sich etwas aendert, das der Plan benutzt - Beschuss-Ausloeser nur fuer unsichtbare Gruppen, eigene Hilfe nur am Stand (vorher 25 Felder um jedes Mitglied); jeder neue Plan nennt seinen Grund (Lauf 133: 67 % der Plaene ergaben dasselbe; Daniel 21:49 'ja mach'); 141 (22.11.2026): Waechter 4 RECHENZEIT - ein Kern-Aufruf laenger als ein Takt beim Tempo des Spiels haelt an (Tempowert = Takte je Sekunde, gemessen; Lauf 133: bis 571 ms bei 10 ms je Takt; Daniel 21:41 'mach doch lieber 100'); 140 (22.11.2026): Waechter mit sofortigem Halt - Befehl ohne Wirkung (BEFEHL ABGELEHNT), kein Fortschritt (KEIN FORTSCHRITT), Laufziel springt (ZIEL SPRINGT); Zielfeld nie unbetretbar; Wegpunkte nur wo die gerade Linie nicht frei ist (Lauf 133: 219 stand 3.640 Takte, 218 4.000 Takte, 215 lief Zickzack; Daniel 21:24); 139 (22.11.2026): der Stand-Wegpunkt vor dem Angriff faellt nur weg, wenn die Einheit genau dort steht (Lauf 132 Takt 4829: Speertraeger 218 bekam am Sammelpunkt nur 'greif an' und landete neben Arbeiter 277); Arbeiter-Reichweite zurueck auf 5 (Python), Daniel 21:09 'Ja, bauen und messen'; 138 (22.11.2026): Raster 1 im Korridor - feine Wegsuche nur im Streifen um den groben Weg (Werte-Zeile korridor), Feuer je Feld fuer alle Plaene einer Gruppe im Takt geteilt (Daniel 20:53 'Ja, Korridor'; Probe 42: 29 ms je weiterem Plan, Planwert wie volles Raster 1 in 56 von 58 Lagen); 137 (22.11.2026): nur schneller, gleiche Plaene - Sichtlinien je Takt in der Karte geteilt, Platz Ring fuer Ring, Feldkosten und Zielzellen als Tabellen in der Wegsuche (Probe 42 Raster 1: 200 -> 91 ms je weiterem Plan, Daniel 20:44 'Ja, Raster 1'); 136 (22.11.2026): Platz der Gruppe nach der Stapel-Messung - bis stapel_max Koepfe auf einem Feld, darueber dichte_stand je Feld (Daniel 20:25 'gruppengroesse auf 1 ... alle auf dem selben ziel'); 135 (22.11.2026): Platz der Gruppe nach der Dichte der Werte (Einheiten je Feld, wie beim Sammeln) statt ein Feld je Kopf (Daniel 20:05 'stacken'); 134 (22.11.2026): Feuer am Stand fuer die ganze Gruppe - so viele Felder wie Koepfe, die naechsten um den Stand; ein Schatten, in den nur ein Kopf passt, gilt nicht mehr fuer sieben (Schatten-Vergleich, Daniel 19:54 'Ja, so bauen'); 133 nur Messtests; 132 (22.11.2026): ein Kopf, den ein Treffer toetet (Schaden je Treffer gemessen, Werte-Zeile treffer), laeuft nicht durchs Feuer - weder zum Rueckzugsort noch in den Angriff (Lauf 131 Takt 7356, Speertraeger 218); 131 (22.11.2026): Spur nennt einen Nahangreifer nur, wenn er als Feind hoechstens 3 Felder entfernt steht (Lauf 129: Brandschaden wurde Einheit 1 in 84 Feldern zugeschrieben); 130 (22.11.2026): Brand an einem Mitglied loest einen neuen Plan aus, wer im Brand am Ziel steht geht zuerst an die feuerfreie Seite, beim Aufgeben eines Ziels warten alle sofort sicher (Lauf 129 Takt 4232-4336); 129 (22.11.2026): Sichtlinie des Spiels (sicht.rs) - Hoehen je Feld und Gebaeudeart aus dem Speicher, frei in eine der beiden Richtungen, erhoehte Schuetzen nach der Formel; flach-Liste und 'erhoeht sieht alles' entfallen (Daniel 18:49); 128 (22.11.2026): Sichtfeld fuer jede Einheit - Nahkampf nach der Spielformel, Schuetzengefahr nur mit Sichtlinie, Fernkampf-Stand mit Sicht aufs Ziel (Daniel 17:48); 127 (22.11.2026): Sicht nach der Abstandsformel des Spiels, einmal beschossen bleibt beschossen bis die Sichtlinie bricht, jeden Takt neu (Daniel 17:43; Lauf 126 Takt 6664); 126 (22.11.2026): Fernkaempfer in Gefahr ohne Dauerbefehl, Vorhersage je Wahl einmal (Lauf 125 Takt 10522); 125 (22.11.2026): Reserve in Gefahr laeuft erzwungen, Weg-Schaden mit Nahkampf, Halt kennt die Reserve (Lauf 124 Takt 5974); 124 (22.11.2026): ohne Plan sagt der Schaden der gegebenen Wege (Rueckzug, Fernkampf-Stand) den Halt voraus (Lauf 123 Takt 9103); 123 (22.11.2026): Verteiler und neue Truppe kennen das Schuetzen-Gedaechtnis der Gruppe (Lauf 121 Takt 3895-3900); 122 (22.11.2026): Brand beim Fall (Ochsengespann-Anbindeplatz, Art 4) im Plan und im Halt erwartet (Lauf 121 Takt 4110); 121 (22.11.2026): Feuer/Brand am Startort im Plan, Truppe nur mit Spielraum des Halts (Lauf 120 Takt 3678/4361); 120 (22.11.2026): der Kern verteidigt - Feind an eigenen Gebaeuden ist ein Ziel mit Wert, Nahkaempfer schlagen im Plan zurueck (Daniel 16:50); 119 (22.11.2026): untaetiger Fernkaempfer bekommt seinen Befehl nach nachsehen Takten neu; 118 (22.11.2026): Verteiler bildet eine Truppe nur, wenn auch ihr eigener erster Plan ohne Tote aufgeht (Lauf 111: 20 Sofort-Abbrueche); 117 (22.11.2026): Fernkampf-Teil je Mitglied fuer jede Art mit Werte-Zeile fern (Daniel 16:07/16:17/16:18); 116 (22.11.2026): kein fester Rueckzug nach dem Aufgeben - die Hauptgruppe fuehrt sofort (Daniel 16:05); 115 (22.11.2026): jede Gruppe hat einen Plan - ohne Ziel sicher warten, in Gefahr hin (Daniel 16:17); 114 (22.11.2026): ohne Plan ist jeder Verlust unerwartet - Halt (Lauf 112 Takt 5158, Assassine 202); 113 (22.11.2026): eigene Unterstuetzung loest Neuplanung aus und teilt das Feuer am Stand (Daniel 16:07); 112 (22.11.2026): keine Zielsperre, Verteilen bei jeder Lageaenderung (Daniel 16:05/16:07); 111 (22.11.2026): Schuetzengefahr bis zum aeussersten Band (Lauf 110 Takt 8368, 3000 aus 45 Feldern); 110 (22.11.2026): neuer Weg fuer Festhaengende erzwungen (Fehler-Auge Lauf 109, Speertraeger 217); 109 (22.11.2026): Welle geht mit den Anwesenden, wenn deren Plan ohne Tote aufgeht (Fehler-Auge Lauf 88); 108 (19.11.2026): Halt mit Spielraum ueber einer Vorhersage groesser 0 (Lauf 108 Takt 3425); 107 (19.11.2026): neuer Plan, wenn ein Nahkaempfer in Reichweite kommt (Lauf 107 Takt 2622); 106 (19.11.2026): Verlust ab jedem neuen Plan gezaehlt (Lauf 105 Takt 3226 Fehlalarm); 105 (19.11.2026): Nahkaempfer an der Startzelle im Plan (Lauf 104 Takt 2716); 104 (19.11.2026): Halt auch bei mehr Schaden als vorhergesagt (Lauf 103 Assassine 203); 103 (18.11.2026): Nahkaempfer je ganzer Zelle statt Zellmitte, Brand nur mit Zuender in der Gruppe (Lauf 102 Takt 5455); 102 (18.11.2026): Brand nach dem eigenen Anzuenden im Plan, Halt erst bei laengerem Brand (Lauf 101 Takt 7169); 101 (18.11.2026): Sammelpunkt nicht in Reichweite zurueckschlagender Arbeiter (Lauf 100: Steinmetz am Sammelpunkt); 99 (18.11.2026): gelernte Eichung hoechstens das Doppelte der Basis (Lauf Kern 98: 7,53 statt 1,064, kein Ziel mehr machbar); 98 (18.11.2026): aufgeloeste Truppe - Mitglieder laufen sofort an ihren sicheren Ort, der alte Auftrag endet (Lauf Kern 96: Assassine 201); 97 (18.11.2026): aufgegebenes Ziel gilt als gescheitert (Lauf Kern 96: Ziele 21/24/59 im Kreis vergeben und aufgegeben); 96 (18.11.2026): Truppe gibt auf, sobald ihr Plan Tote vorhersagt (Lauf Kern 95: Speertraeger 217 starb in Truppe 22); 95 (18.11.2026): Arbeiter verteidigen ihr Gebaeude (im Plan), Standplatz meidet Nahkaempfer (Lauf Kern 94: Speertraeger 219 an Holzfaellerhuette 66); 94 (18.11.2026): Arbeiter, die zurueckschlagen, als Nahkaempfer mit eigener kleiner Reichweite (Lauf Kern 92: Steinmetze trafen Speertraeger); 93 (18.11.2026): Halt im selben Takt bei Tod oder unerwartetem Schaden eines Mitglieds (Pause-Schalter 0x1FEA054, Daniel 23:17 "1 tick"); 92 (18.11.2026): UNERWARTETER SCHADEN - Mitglied verliert Leben, obwohl der Plan keinen Schaden vorhersagt (Daniel 23:11); 91 (18.11.2026): kurz vor dem Ziel durch nur, wenn die Gruppe vorher mindestens die Haelfte der Arbeit schafft (Lauf Kern 90: Speertraeger starb 1 Feld vor dem Ziel); 90 (18.11.2026): neuer Plan, wenn feindliche Nahkaempfer dazukommen oder naeher ziehen (Daniel 23:07); 89 (18.11.2026): Bedarf je Art (offene unbewachte Ziele ohne freie Einheit) in gruppe_bedarf_<art>.txt fuer den Kauf (Daniel 22:59); 88 (18.11.2026): Verteiler merkt sich Ziele, die mit allen freien scheiterten (Lauf Kern 87: 40 Planungen, 0 Truppen); 87 (18.11.2026): Verteiler prueft die Erreichbarkeit am Rand des Gebaeudes, nicht an seiner Ecke (Lauf Kern 86: 17 frei, 0 Ziele); 86 (18.11.2026): Zielverteilung - je Ziel die kleinste Truppe, die es ohne Verlust schafft, das am wenigsten beschuetzte zuerst; der Rest buendelt in der Hauptgruppe (Daniel 22:32/22:34); 85 (18.11.2026): Fehler in einer Gruppe legt nur sie neu an statt den Kern abzuschalten; leere Kette ist kein Befehl (Lauf Kern 83: Kern aus ab Takt ~21906, Daniel 22:22 "failsafe"); 84 (18.11.2026): Umkreis "an einem Punkt" ein Feld weiter (Lauf Kern 83: Einheit 219 bei 3 Feldern zurueckgelassen); 83 (18.11.2026): Nahkampf-Gefahr im Plan und in den Wegkosten, dichtes Sammeln - los erst, wenn alle auf einem Punkt sind (Daniel 22:08 "Ja, alle drei bauen"); 82 (18.11.2026): gelernte Eichung ueber Partien hinweg (gruppe_eichung_<art>.txt) - Lauf 79/80 begannen wieder bei 1,064 und schickten 7 Speertraeger allein los; 81 (18.11.2026): Rueckzugsort weicht mit Abstand (sammel_r) aus, nicht Feld fuer Feld (Lauf Kern 80: 63 Wechsel an patrouillierenden Bogenschuetzen); 80 (18.11.2026): kein Warten im Brand - Sammelpunkt und Rueckzugsort im Brand gelten als Gefahr, Wartende im Feuer laufen heraus (Lauf Kern 79: 5 Sklaven verbrannt am heim neben dem selbst angezuendeten Haus 82; Daniel 21:49); 79 (18.11.2026): eine Welle aus Speertraegern und Sklaven (Werte-Zeile mit), Daniel 21:36-21:43; 78 (18.11.2026): festhaengend nur ohne Bewegung (Umweg um eine Mauer ist kein Festhaengen), Zaehlung neu nach dem Neuplanen; 77 (18.11.2026): Gruppen gehen gemeinsam los (Daniel 21:30, vier Laeufe Rotkaeppchen: 7 Speertraeger allein schaffen den Kornspeicher nicht); 76 (18.11.2026): Sperre nie auf der Zelle eines Mitglieds, Wegpruefung ab der zweiten Zelle (Lauf Kern 75: Assassinen standen still; Daniel 21:27); 75 (18.11.2026): Welle kommt neu_nach Takte nicht naeher -> Zellen vor ihr gesperrt, neu planen (Lauf Kern 74: Speertraeger fest bei (266, 266); Daniel 21:23); 74 (18.11.2026): Sammelpunkt nur gegen bewaffnete Feinde, kein Flackern; neue Mauer auf dem Weg = neu planen (Daniel 21:18); 73 (18.11.2026): lernt aus toter Welle (Eichung x verloren/vorhergesagt), Ausweichziel statt Warten, Sammelpunkt jeden Takt auf Gefahr geprueft (Daniel 21:10); 72 (18.11.2026): durchspammen - Schuetzen kein Ziel (nur Gebaeude, Lord); Sammelpunkt ausserhalb jeder Gefahrenweite und 25 Felder weg von Feinden und Wild (Daniel 21:00/21:01); 71 (18.11.2026): feste Kennung je Einheit (+0x98, gemessen) in Welt, Takt-Spur und Lageprotokoll; Treffer nennen Art und Kennung der Angreifer; neu vergebene Nummer = weg (Daniel 20:54); 70 (18.11.2026): wer neu_nach Takte nicht naeher zum Sammelpunkt kommt, bekommt einen neuen Weg (Lauf Kriegsfuerst Kern 69: 7 Speertraeger standen bis zum Ende am ersten Wegpunkt); 69 (18.11.2026): angekommen ist die ganze Menge am Punkt, Neue nach dem Festlegen blockieren nicht, brennendes Hauptziel gilt als gefallen (Lauf Kriegsfuerst Kern 68: 380 Assassinen gingen nie los; Daniel 20:32); 68 (18.11.2026): folgt_auf - die Sklaven gehen los, wenn die Speertraeger-Welle am Ziel steht (Daniel 19:52/20:21); 67 (18.11.2026): Sammeln ohne Frist - los erst, wenn alle Laufenden da sind; nur die Welle plant und greift an, Neue und Festhaengende warten am Sammelpunkt (Daniel 19:52/20:16); 66 nur Python (Eichung je Art); 65 (18.11.2026): Brand als Feuer je Feld (brennende Gebaeude + 3 Felder, Bodenfeuer), brennendes Gebaeude kein Ziel - 19 Assassinen verbrannt, Daniel 19:49/19:52; 64 (18.11.2026): Sammeln und Rueckzug um das Feuer herum (laufkette), nicht mehr ein Laufbefehl auf geradem Weg (Lauf Kriegsfuerst: 52 Sklaven tot, Daniel 19:38); 63 (18.11.2026): eine Gruppe je Einheitenart (Werte je Art in gruppe_werte_<art>.txt), Gruppe sucht auch mit Hauptziel 0 weiter (nach dem Rueckzug lag sie seit Kern 60 still) - Daniel 19:19/19:21; 62 (18.11.2026): Gegenwehr - ein Ziel schlaegt zurueck (Lord 150 je Takt), gemessener Schaden am Lord; keine Protokollflut ohne Mitglieder (Lauf Rotkaeppchen); 61 (18.11.2026): Lord als Ziel (Wert = alles, was mit ihm faellt), eine Folge lohnt, wenn ihre Beute die verlorenen Mitglieder uebersteigt - Warten zaehlt nicht mehr (Lauf Kriegsfuerst, Daniel 00:15/00:17); 60 (18.11.2026): nach dem Hauptziel die beste Folge aus Schuetzen und Gebaeuden mit Wert (wert_gebaeude), sonst Rueckzug an den Sammelpunkt (Daniel 00:04/00:06); 59 (17.11.2026): Tausch - Beute (Goldpreis getoeteter Schuetzen) zaehlt im Plan, Jagd nur wenn sie sich lohnt, je Stufe nur die beste Folge (Daniel 23:47); 58 (17.11.2026): Werte - Pennerhof und Ausbildungsplaetze flach, Eichung aus Probe 55-57 (Daniel 23:39); 57 (17.11.2026): Angriffsseite - jede Zelle des Gebaeudes ist Ziel, letzter Wegpunkt auf der Stand-Seite (Probe 56, Daniel 23:28); 56 (17.11.2026): eigene Eichung fuer Feuer auf die stehende Gruppe; nach dem Hauptziel den naechsten erreichbaren Schuetzen jagen (Daniel 23:17); 55 (17.11.2026): Gruppe spammt durch - jeder Laufbefehl wird durchgesetzt (Probe 54, Daniel 23:10); 54 (17.11.2026): Wegpunkt und Sammelpunkt auf ein begehbares Feld der Zelle, Wegpunkte nur vom Besitzer der Einheit (Probe 53); 53 (17.11.2026): beim Losgehen genau ein Befehl nach der Neuplanung, Laufziel auf dem Weg zaehlt als folgen (Probe 52); 52 (17.11.2026): Gruppe - Mitglieder flackern nicht mehr (weg_nach, Probe 51); 51 (17.11.2026): beim Losgehen neu planen, nie Wegpunkte hinter der Einheit, Meldung ENTFERNT SICH (Probe 50); 50 (17.11.2026): Sammelpunkt folgt dem neuen Weg, Nachzuegler-Frist aus dem Lauftempo statt sammel_max (P2.34); 49 (17.11.2026): Gruppe ohne feste Schuetzen-Grenze - Suche weiter, solange es den Plan verbessert (P2.34); Feuer bei der Arbeit an der Angriffsseite (Daniel 22:11); 48 (17.11.2026): Gruppe - Laufziel am Zielgebaeude zaehlt als folgt, Nachschieben nie zurueck an den Anfang (Probe 47); 47 (17.11.2026): Sammel-Wartezeit laeuft erst, wenn der Erste da ist (Probe 46); 46 (17.11.2026): Gruppe sieht nach, ob jedes Mitglied seiner Kette folgt, sonst noch einmal erzwungen (Probe 45); 45 (17.11.2026): Gruppe und Bereitschaft gehoeren zur Partie - beim Partiewechsel geloescht (Probe 44); 44 (17.11.2026): Gruppe - Schuetzen flackern nicht mehr (weg_nach), Sammelpunkt fest je Folge (Probe 43); 43 (17.11.2026): Gruppenangriff - Plan je Takt neu, wenn sich etwas aendert (gruppe.rs, Ring 28); 42 (17.11.2026): Bereitschaft - Startbefehl je Typ im selben Takt (bereit.rs, Ring 26/27); 41 (17.11.2026): Spur schreibt "weg" erst nach spur::WEG_NACH Takten Fehlen; 40 (17.11.2026): Spur aller Einheiten je Takt (spur.rs, samurai_spur.log); 39 (16.11.2026, #365): Angriff auf eine Einheit, den der Kern wiederholt (Art 25, Lord); 38 (16.11.2026, #362): ein Gebaeudeangriff an eine stehende Einheit ist kein Doppelt (Speertraeger stehen in Zustand 2); 37 (15.11.2026, #359): brennendes Gebaeude loest das Folgeziel aus; 36 (15.11.2026, #359): Folgeziel im Takt der Zerstoerung (Art 23/24); 35 (15.11.2026, B-184): Plaetze beim Partiewechsel leeren (2 SamurAIs); 34 (15.11.2026, B-184): Sperre und Schwaerzung nach SamurAIs Plaetzen statt dem Platz des Menschen; 33 (15.11.2026, S160): kaputter Auftragsring (Lese vor Schreib) wird geheilt; 32 (15.11.2026, S159): Wegpunktkette mit Angriff am Ende (Art 20-22); 31 (15.11.2026, S156): am Laufziel (AM_LAUFZIEL) nichts durchsetzen; 30 (15.11.2026, S155): Laufauftrag durchsetzen (Art 18) ausser gegen den erlaubten Gegner (Art 19); 29 (14.11.2026, S148): Gebiet des Wegnetzes je Einheit (Aufbau 8); 28 (14.11.2026, S143): field320_0x413 je eigener Einheit (Aufbau 7); 27 (14.11.2026, S139): Filterfelder des Marschbefehls je eigener Einheit (Aufbau 6); 26 (13.11.2026, S123): Gebaeudeangriff wirkt ueber das Ziel der Gruppe

/// DAT_UnitsState 0x01387F38: +0 maxUnitCount; Einheiten-Array ab +0x614 = 0x0138854C, je Einheit 1.168 Byte, 2.500 Plaetze
const UNITS_STATE: usize = 0x0138_7F38;
const UNITS: usize = 0x0138_854C;
const UNIT_GROESSE: usize = 1168;
const UNIT_PLAETZE: usize = 2500;
/// Felder einer Einheit (Spielkarte 2): logicalState +0x8C, unitType +0x8E, owner +0x96, dying +0x2A0
const F_ZUSTAND: usize = 0x8C;
const F_TYP: usize = 0x8E;
const F_BESITZER: usize = 0x96;
const F_STIRBT: usize = 0x2A0;
const PROTOKOLL: &str = "ucp/villagestudio/samurai_kern.log";
const WELT_EINHEITEN: &str = "ucp/villagestudio/kern_lagebild.txt";
const WELT_GEBAEUDE: &str = "ucp/villagestudio/kern_gebaeude.txt";
/// Kern 173: Warenzaehler, alle GOODS_EVERY Takte ueberschrieben
const GOODS_FILE: &str = "ucp/villagestudio/kern_goods.txt";
const GOODS_EVERY: i32 = 100;
/// Kern 43: Werte des Gruppenangriffs (schreibt der Lenker, baukasten/gruppenplan.werte_text). Kern 63: je Einheitenart eine Datei
/// gruppe_werte_<art>.txt (Tempo, Schaden, Gegenwehr, Gold sind je Art verschieden)
fn gruppe_werte_pfad(typ: i32) -> String {
    format!("ucp/villagestudio/gruppe_werte_{}.txt", typ)
}
/// Kern 89: Bedarf an Einheiten je Art (offene unbewachte Ziele) - liest der Lenker fuer den Kauf (gruppenplan.sklaven_soll)
fn gruppe_bedarf_pfad(typ: i32) -> String {
    format!("ucp/villagestudio/gruppe_bedarf_{}.txt", typ)
}
/// Kern 82: die gelernte Eichung je Art, ueber Partien hinweg (schreibt der Kern nach jedem Lernen, liest er beim Anlegen der Gruppe)
fn gruppe_eichung_pfad(typ: i32) -> String {
    format!("ucp/villagestudio/gruppe_eichung_{}.txt", typ)
}
const PROTOKOLL_ALLE: i32 = 500;
/// Kern 93: Pause-Schalter des Spiels (logik.lua: local PAUSE = 0x1FEA054, core.writeInteger(PAUSE, 1) = Spiel pausiert)
const PAUSE_ADRESSE: usize = 0x01FE_A054;
/// Kern 141: Tempowert des Spiels (logik.lua TEMPO) - Takte je Sekunde (gemessen 22.11.2026 im Sandkasten: Tempo 40 -> 25,0 ms je Takt,
/// 90 -> 11,0 ms, 100 -> 10,0 ms; data/research/stapel_20261122/taktdauer.json)
const TEMPO_ADRESSE: usize = 0x01FE_7DD8;
/// Kern 86: hoechstens so viele Planungen je Verteilung und Art - eine Planung kostet im Spiel 1-4 ms (Kern-Protokoll "Plan neu ... us"),
/// 40 also bis ~160 ms alle neu_nach Takte. STARTWERT, im Lauf messen (Zeile "Verteilung ... us")
const VERTEILEN_BUDGET: usize = 40;
/// So viele neue Grabenfelder werden je Meldung mit Ort genannt
const GRABEN_ORTE: usize = 5;
/// S3 Grabenreflex: Graben bis so viele Felder am Laufziel -> neues Ziel auf den Ringen GRABEN_RING_MIN..=MAX
const GRABEN_R: i32 = 2;
const GRABEN_RING_MIN: i32 = 3;
const GRABEN_RING_MAX: i32 = 10;
const SLOT_ICH: usize = 0x01A2_75DC;
/// Kaempfer fuer die Beschusswache: Bogen, Armbrust, Speer, Pike, Streitkolben, Schwert, Ritter, Lord, arabische Truppen
const KAEMPFER: [i16; 15] = [22, 23, 24, 25, 26, 27, 28, 55, 70, 71, 72, 73, 74, 75, 76];
/// samurai_test_fehler(TESTFEHLER) loest absichtlich einen Fehler aus (Gegenprobe zum Fehlerfang)
const TESTFEHLER: i32 = 0x5A4D;

/// Rueckgabe, wenn der Kern nach einem Fehler abgeschaltet ist
const AUS: i32 = -2;

static KAPUTT: AtomicBool = AtomicBool::new(false);

/// Summen und Hoechstwerte seit der letzten Protokollzeile
struct Messung {
    aufrufe: u64,
    kern_ns: u128,
    kern_ns_max: u128,
    takte: u64,
    takt_ns: u128,
    welt_ns: u128,
    karte_ns: u128,
    /// Kern 159: Runden des Rechenfadens und groesstes Alter (Takte) eines Ergebnisses beim Anwenden
    faden_runden: u64,
    faden_alter_max: i32,
}

impl Messung {
    const fn neu() -> Self {
        Messung { aufrufe: 0, kern_ns: 0, kern_ns_max: 0, takte: 0, takt_ns: 0, welt_ns: 0, karte_ns: 0, faden_runden: 0, faden_alter_max: 0 }
    }
}

struct Zustand {
    waechter: Waechter,
    welt: Welt,
    buch: Option<Buch>,
    /// S4a: None = noch nicht versucht; Some(None) = Anlegen fehlgeschlagen
    leitung: Option<Option<leitung::Leitung>>,
    graben_zahl: (u32, u32),
    beschuss: Option<beschuss::Wache>,
    feuer: Option<feuer::Wache>,
    /// 17.11.2026: Spur aller Einheiten je Takt (spur.rs) - nur fuer die Auswertung nach der Partie, nie fuer Entscheidungen
    spur: Option<spur::Spur>,
    /// Kern 42 (Plan_Taktstart.md): stehender Startbefehl je Einheitentyp
    bereit: Option<bereit::Bereit>,
    /// Kern 43 (Plan_Gruppenangriff.md): eine Gruppe mit Hauptziel, Plan je Takt
    /// Kern 63 (Daniel 18.11. 19:19 "es sollte niemals nur fuer eine einheit stimmen", 19:21 "Ja, so bauen"): eine Gruppe je Einheitenart
    gruppen: std::collections::BTreeMap<i32, gruppe::Gruppe>,
    /// Kern 86: Truppen - je Ziel die kleinste Gruppe, die es ohne Verlust schafft (Daniel 22:32)
    trupps: Vec<gruppe::Gruppe>,
    /// Kern 86: Takt der letzten Verteilung je Art
    verteilt: std::collections::BTreeMap<i32, i32>,
    /// Kern 112: Lage der letzten Verteilung je Art (freie Mitglieder, belegte Ziele, feindliche Kaempfer) - aendert sie sich, wird im selben
    /// Takt neu verteilt
    verteil_lage: std::collections::BTreeMap<i32, Vec<i32>>,
    /// Kern 159 (Daniel 23.11.2026 22:27 "Das spiel lagged hart", 22:32 "Ja, so bauen"): der Rechenfaden der Gruppen (Epoche beim Start, Faden)
    faden: Option<(u32, std::thread::JoinHandle<(GruppenStand, Ergebnis)>)>,
    /// Kern 159: Gruppen-Befehle aus Python, die kamen, waehrend der Faden rechnete (haupt, typ, spieler, auftraggeber, tick)
    gruppe_warte: Vec<(i32, i32, i32, i32, i32)>,
    /// Kern 159: Schalter halt und rechenzeit_nur_melden der Gruppen beim letzten Zurueckkommen (waehrend des Fadens ist z.gruppen leer)
    gruppen_schalter: (bool, bool),
    letzte_zeile: i32,
    letzter_takt: Option<Instant>,
    /// P5: Takt des letzten Gruppenbefehls vom Kern (logik.lua darf in diesem Takt keinen eigenen absetzen)
    sendetakt: i32,
    /// B-174: Trupps im Zickzack
    ausweichen: ausweichen::Schwarm,
    /// Kern 173 (#367): Warenzaehler je eigenem Spieler und Ware - nur Messung
    goods: goods::Ledger,
    goods_written: i32,
    /// Kern 180: last tick the ledger saw (it also runs without units)
    goods_tick: i32,
    /// Kern 182 (#367): Takt-Bauer, only while a plan file was loaded
    bauer: Option<bauen::Bauer>,
    /// Kern 182: last tick the builder looked for a plan file (once per tick, not per call)
    bauer_tick: i32,
    /// Kern 185: last seen count of apples workers delivered (for the delivery lines)
    liefer_alt: i64,
    /// Kern 187: carrying state of every apple farmer of the builder's player
    traeger: std::collections::BTreeMap<i32, traeger::Traeger>,
    /// Kern 191: last (type, state, load) of every watched worker, and the watched player (switch file worker_watch.txt)
    worker_seen: std::collections::BTreeMap<i32, worker_watch::Seen>,
    watch_player: Option<i32>,
    /// Kern 184 (#368): Bau-Zaehler - sums of all build checks
    bau: bau::Buch,
    m: Messung,
}

static ZUSTAND: Mutex<Zustand> = Mutex::new(Zustand {
    waechter: Waechter::neu(),
    welt: Welt::neu(),
    buch: None,
    leitung: None,
    graben_zahl: (0, 0),
    beschuss: None,
    feuer: None,
    spur: None,
    bereit: None,
    gruppen: std::collections::BTreeMap::new(),
    trupps: Vec::new(),
    verteilt: std::collections::BTreeMap::new(),
    verteil_lage: std::collections::BTreeMap::new(),
    faden: None,
    gruppe_warte: Vec::new(),
    gruppen_schalter: (false, false),
    letzte_zeile: -1,
    letzter_takt: None,
    sendetakt: -1,
    ausweichen: ausweichen::Schwarm::neu(),
    goods: goods::Ledger::new(),
    goods_written: -1,
    goods_tick: -1,
    bauer: None,
    bauer_tick: -1,
    liefer_alt: 0,
    traeger: std::collections::BTreeMap::new(),
    worker_seen: std::collections::BTreeMap::new(),
    watch_player: None,
    bau: bau::Buch::neu(),
    m: Messung::neu(),
});

unsafe fn i16_bei(adresse: usize) -> i16 {
    unsafe { std::ptr::read_volatile(adresse as *const i16) }
}

unsafe fn i32_bei(adresse: usize) -> i32 {
    unsafe { std::ptr::read_volatile(adresse as *const i32) }
}

/// Lebende Einheiten je Spieler 0..8 (Zustand != 0, Typ > 0, stirbt nicht) - wie der Filter im Lagebild von logik.lua.
pub fn einheiten_je_spieler() -> [u32; 9] {
    let mut je = [0u32; 9];
    let max = unsafe { i32_bei(UNITS_STATE) }.clamp(0, UNIT_PLAETZE as i32) as usize;
    for i in 1..max {
        let u = UNITS + i * UNIT_GROESSE;
        unsafe {
            if i16_bei(u + F_TYP) > 0 && i16_bei(u + F_ZUSTAND) != 0 && i16_bei(u + F_STIRBT) == 0 {
                let b = i16_bei(u + F_BESITZER);
                if (0..9).contains(&b) {
                    je[b as usize] += 1;
                }
            }
        }
    }
    je
}

fn schreibe(zeile: &str) {
    if let Ok(mut f) = OpenOptions::new().create(true).append(true).open(PROTOKOLL) {
        let _ = writeln!(f, "{}", zeile);
    }
}

fn zustand() -> std::sync::MutexGuard<'static, Zustand> {
    ZUSTAND.lock().unwrap_or_else(|e| e.into_inner())
}

/// Fuehrt `f` aus; ein Fehler (panic) schaltet den Kern ab und wird protokolliert, das Spiel laeuft weiter.
fn geschuetzt(was: &str, f: impl FnOnce() -> i32) -> i32 {
    if KAPUTT.load(Ordering::Relaxed) {
        return AUS;
    }
    match catch_unwind(AssertUnwindSafe(f)) {
        Ok(n) => n,
        Err(e) => {
            KAPUTT.store(true, Ordering::Relaxed);
            let text = e
                .downcast_ref::<&str>()
                .map(|s| s.to_string())
                .or_else(|| e.downcast_ref::<String>().cloned())
                .unwrap_or_else(|| "unbekannt".to_string());
            schreibe(&format!("KERN AUS: Fehler in {} ({}) - Kern abgeschaltet, Spiel laeuft weiter", was, text));
            AUS
        }
    }
}

/// P5: Fortgang von Auftraegen in die Ergebnisfelder des Rings schreiben.
fn melden(leitung: &Option<Option<leitung::Leitung>>, liste: &[(u32, i32)]) {
    if let Some(Some(l)) = leitung {
        for &(ring, ergebnis) in liste {
            l.ergebnis_melden(ring, ergebnis);
        }
    }
}

/// S2: ein Gruppenbefehl je neuem Takt - erst wenn der letzte in seiner Gruppe steht (oder WARTEN_TAKTE vorbei sind).
/// P5: Welcher Auftrag drankommt, entscheidet das Buch nach Vorrang und Frist; der Fortgang geht in den Auftragsring.
/// Kern 42 (Daniel 17.11.2026 20:31 "sofort sobald sie aus dem keep rauskommen ... 1 tick"): jede eigene Einheit eines Typs mit stehendem
/// Startbefehl bekommt ihn im ersten Takt, in dem sie in der Welt steht - uebernehmen und beauftragen wie ein Ring-Auftrag (Vorrang Laufen).
fn bereit_takt(z: &mut Zustand, tick: i32) {
    let Some(br) = z.bereit.as_mut() else { return };
    let neu = br.neue(&z.welt);
    if neu.is_empty() {
        return;
    }
    let buch = z.buch.get_or_insert_with(Buch::default);
    for (nr, typ, auftrag, wer) in neu {
        buch.uebernehmen_fuer(nr, wer);
        let untaetig = z.welt.einheiten.iter().find(|e| e.nr == nr).is_none_or(|e| Buch::untaetig(e.zustand as i32, auftrag.art));
        let an = haende::Anspruch { vorrang: haende::VORRANG_LAUFEN, frist: 0, auftraggeber: wer, ring: None };
        let erg = buch.auftrag_mit(nr, auftrag, untaetig, an, tick).ergebnis();
        schreibe(&format!("bereit tick {}: Einheit {} (Typ {}) -> Auftrag {{ art: {}, a: {}, b: {} }}, Ergebnis {}", tick, nr, typ,
                          auftrag.art, auftrag.a, auftrag.b, erg));
    }
}

/// Kern 43: Ring 28 - nr = Hauptziel (Gebaeude, 0 = Gruppe aufloesen), a = Einheitentyp der Mitglieder, b = Spieler; die Werte liest der
/// Kern aus gruppe_werte.txt (schreibt der Lenker vorher). 1 = angenommen, -5 = Werte fehlen oder sind falsch.
fn gruppe_setzen(g: &mut std::collections::BTreeMap<i32, gruppe::Gruppe>, haupt: i32, typ: i32, spieler: i32, auftraggeber: i32,
                 tick: i32) -> i32 {
    if haupt == 0 {
        g.remove(&typ); // Kern 86: die Truppen der Art loesen sich im naechsten Takt auf (ohne Hauptgruppe gibt es keine Verteilung)
        schreibe(&format!("gruppe tick {}: Gruppe der Art {} aufgeloest", tick, typ));
        return 1;
    }
    let pfad = gruppe_werte_pfad(typ);
    match std::fs::read_to_string(&pfad).map_err(|e| e.to_string()).and_then(|t| gruppe::Werte::lesen(&t)) {
        Ok(w) => {
            schreibe(&format!("gruppe tick {}: gesetzt - Hauptziel {}, Typ {}, Spieler {}, Auftraggeber {}, Werte {:?}", tick, haupt, typ,
                              spieler, auftraggeber, w));
            let mut neu = gruppe::Gruppe::neu(w, haupt, typ, spieler, auftraggeber);
            if let Ok(t) = std::fs::read_to_string(gruppe_eichung_pfad(typ)) {
                match neu.gelernt_anwenden(&t) {
                    Some((e, es)) => schreibe(&format!("gruppe tick {}: Eichung aus frueheren Partien gelernt: {} / {} (Basis {} / {}) [Art {}]", tick, e, es,
                                                       neu.basis.0, neu.basis.1, typ)),
                    None => schreibe(&format!("gruppe tick {}: gelernte Eichung {} gilt nicht (andere Basis oder unlesbar) - Werte-Datei gilt [Art {}]",
                                              tick, gruppe_eichung_pfad(typ), typ)),
                }
            }
            g.insert(typ, neu);
            1
        }
        Err(e) => {
            schreibe(&format!("gruppe tick {}: Werte {} nicht lesbar: {}", tick, pfad, e));
            haende::ERG_UNBEKANNT
        }
    }
}

/// Kern 43 (Daniel 17.11.2026 21:04 "eigentlich je takt weil jeden takt ein spiel eine neue einheit bauen könnte"): jeden Takt - aendert
/// sich etwas am Plan, wird im selben Takt neu gerechnet; die Befehle gehen wie Ring-Auftraege ins Buch.
/// Kern 68 (Daniel 18.11. 19:52/20:21): darf die Gruppe der Art losgehen? Ohne folgt_auf immer; sonst erst, wenn die Gruppe der Art folgt_auf
/// am Ziel steht - oder wenn es sie nicht gibt bzw. sie keine Mitglieder hat (dann wartet keiner fuer immer)
fn vorgaenger_frei(gruppen: &std::collections::BTreeMap<i32, gruppe::Gruppe>, art: i32) -> bool {
    let Some(g) = gruppen.get(&art) else { return true };
    if g.werte.folgt_auf == 0 {
        return true;
    }
    gruppen.get(&g.werte.folgt_auf).is_none_or(|v| v.mitglieder_zahl == 0 || v.am_ziel)
}

/// Kern 77 (Daniel 18.11. 21:30 nach vier Laeufen gegen Rotkaeppchen: 7 Speertraeger allein starben jedes Mal vor dem Kornspeicher): eine Gruppe
/// geht erst los, wenn jede andere Gruppe mit Mitgliedern und einem ueberlebbaren Plan ebenfalls bereit ist oder schon angreift - so gehen
/// die Arten gemeinsam. Gruppen ohne ueberlebbaren Plan halten niemanden auf
fn andere_bereit(gruppen: &std::collections::BTreeMap<i32, gruppe::Gruppe>, art: i32) -> bool {
    gruppen.iter().filter(|(a, _)| **a != art).all(|(_, v)| {
        v.mitglieder_zahl == 0 || !v.kann_angreifen || v.bereit || v.phase == gruppe::Phase::Angriff
    })
}

/// Kern 159: alles, was die Gruppen zwischen zwei Takten behalten - auf dem Rechenfaden gehoert es ihm, danach wieder dem Zustand
#[derive(Default)]
struct GruppenStand {
    gruppen: std::collections::BTreeMap<i32, gruppe::Gruppe>,
    trupps: Vec<gruppe::Gruppe>,
    verteilt: std::collections::BTreeMap<i32, i32>,
    verteil_lage: std::collections::BTreeMap<i32, Vec<i32>>,
}

/// Kern 159: was eine Gruppen-Rechnung dem Spieltakt hinterlaesst - Protokollzeilen, Halts (Grund, Art, nur melden), Befehle je Auftraggeber
#[derive(Default)]
struct Ergebnis {
    tick: i32,
    zeilen: Vec<String>,
    halts: Vec<(String, i32, bool)>,
    befehle: Vec<(gruppe::Befehle, i32)>,
}

fn stand_nehmen(z: &mut Zustand) -> GruppenStand {
    GruppenStand { gruppen: std::mem::take(&mut z.gruppen), trupps: std::mem::take(&mut z.trupps), verteilt: std::mem::take(&mut z.verteilt),
                   verteil_lage: std::mem::take(&mut z.verteil_lage) }
}

fn stand_geben(z: &mut Zustand, st: GruppenStand) {
    z.gruppen = st.gruppen;
    z.trupps = st.trupps;
    z.verteilt = st.verteilt;
    z.verteil_lage = st.verteil_lage;
    z.gruppen_schalter = (z.gruppen.values().any(|g| g.werte.halt), z.gruppen.values().any(|g| g.werte.rechenzeit_nur_melden));
    for (haupt, typ, spieler, wer, t) in std::mem::take(&mut z.gruppe_warte) {
        gruppe_setzen(&mut z.gruppen, haupt, typ, spieler, wer, t);
    }
}

/// Kern 159: das Ergebnis im Spieltakt anwenden - Zeilen ins Protokoll, Halts, Befehle ins Buch (mit der Welt dieses Takts)
fn gruppe_anwenden(z: &mut Zustand, erg: Ergebnis, tick: i32) {
    for zeile in erg.zeilen {
        schreibe(&zeile);
    }
    for (grund, art, nur) in erg.halts {
        halt_oder_melden(erg.tick, &grund, art, nur);
    }
    for (befehle, wer) in erg.befehle {
        let buch = z.buch.get_or_insert_with(Buch::default);
        for zeile in gruppe::absetzen(buch, &z.welt, &befehle, wer, tick) {
            schreibe(&zeile);
        }
    }
}

/// Gruppen-Takt ohne Faden (Tests): rechnen und anwenden im selben Takt
#[allow(dead_code)]
fn gruppe_takt(z: &mut Zustand, tick: i32) {
    let mut st = stand_nehmen(z);
    let erg = gruppe_rechnen(&mut st, &z.welt, tick);
    stand_geben(z, st);
    gruppe_anwenden(z, erg, tick);
}

/// Kern 159: Gruppen-Takt im Spiel - ist der Faden fertig, kommt sein Stand zurueck und sein Ergebnis wird angewandt; ist keiner unterwegs,
/// startet einer mit einer Kopie der Welt. Der Spieltakt wartet nie (Daniel 22:27 "ich will keinen spuerbaren lag")
fn gruppe_faden(z: &mut Zustand, tick: i32) {
    if z.faden.as_ref().is_some_and(|(_, h)| !h.is_finished()) {
        return;
    }
    if let Some((epoche, h)) = z.faden.take() {
        match h.join() {
            Ok((st, erg)) if epoche == z.waechter.epoche => {
                let alter = tick - erg.tick;
                stand_geben(z, st);
                gruppe_anwenden(z, erg, tick);
                z.m.faden_alter_max = z.m.faden_alter_max.max(alter);
                z.m.faden_runden += 1;
            }
            Ok(_) => schreibe(&format!("gruppe tick {}: Ergebnis des Rechenfadens aus Epoche {} verworfen (Partiewechsel)", tick, epoche)),
            Err(_) => {
                schreibe(&format!("gruppe tick {}: FEHLER Rechenfaden abgestuerzt - Gruppen der Partie verloren, Python setzt sie neu", tick));
                for (haupt, typ, spieler, wer, t) in std::mem::take(&mut z.gruppe_warte) {
                    gruppe_setzen(&mut z.gruppen, haupt, typ, spieler, wer, t);
                }
            }
        }
    }
    if z.gruppen.is_empty() {
        return;
    }
    let mut st = stand_nehmen(z);
    let welt = z.welt.kopie();
    let epoche = z.waechter.epoche;
    z.faden = Some((epoche, std::thread::spawn(move || {
        let erg = gruppe_rechnen(&mut st, &welt, tick);
        (st, erg)
    })));
}

/// Kern 168 (Daniel 24.11.2026 22:30 "wenn dieser bedroht wird dann ist es egal ob alle einheiten sterben hauptsache der lord ueberlebt",
/// 22:55 "ja so umbauen"): steht ein Feind an unserem Lord, loest sich jede Truppe auf, deren Ziel kein Feind am Lord ist - ihre Mitglieder
/// verteilt der Verteiler im selben Takt gegen die Feinde am Lord (Versuch 6 Takt 82410: nur 1 Freier ging, Truppen liefen weiter)
fn lord_schutz_aufloesen(trupps: &mut [gruppe::Gruppe], welt: &Welt, tick: i32) -> Vec<String> {
    let mut zeilen = Vec::new();
    for t in trupps.iter_mut().filter(|t| !t.erledigt) {
        let feinde = gruppe::lord_feinde(welt, &t.werte, t.spieler);
        if feinde.is_empty() || (t.ziel_nr() < 0 && feinde.contains(&-t.ziel_nr())) {
            continue;
        }
        t.erledigt = true;
        zeilen.push(format!("gruppe tick {}: LORD BEDROHT - Truppe fuer Ziel {} aufgeloest, {} Feinde am Lord (Kern 168) [Art {}]", tick,
                            t.ziel_nr(), feinde.len(), t.typ));
    }
    zeilen
}

fn gruppe_rechnen(st: &mut GruppenStand, welt: &Welt, tick: i32) -> Ergebnis {
    let mut erg = Ergebnis { tick, ..Default::default() };
    if st.gruppen.is_empty() {
        return erg;
    }
    erg.zeilen.extend(lord_schutz_aufloesen(&mut st.trupps, welt, tick));
    // Kern 63: jede Gruppe jeden Takt - auch mit Hauptziel 0. Vorher sprang der Takt bei Hauptziel 0 heraus; seit Kern 60 setzt der Rueckzug
    // es auf 0, die Gruppe suchte danach nie wieder (Lauf Kriegsfuerst: ab Takt 6576 kein Angriff mehr, Daniel 00:15)
    let karte = gruppe::SpielKarte::neu();
    let arten: Vec<i32> = st.gruppen.keys().copied().collect();
    // Kern 86: die Truppen zuerst - erledigte loesen sich auf, ihre Mitglieder fuehrt ab jetzt wieder die Hauptgruppe
    let mut i = 0;
    while i < st.trupps.len() {
        let t = &mut st.trupps[i];
        let art = t.typ;
        let schon_aufgeloest = t.erledigt; // Kern 168: keinen Befehl mehr an das alte Ziel
        if let Some((befehle, log)) = if schon_aufgeloest { None } else { gruppe_geschuetzt(t, welt, &karte, tick) } {
            for zeile in log {
                erg.zeilen.push(format!("{} [Art {} Truppe {}]", zeile, art, t.ziel_nr()));
            }
            if let Some(grund) = t.halt_grund.take() {
                erg.halts.push((grund, art, t.werte.halt_nur_melden));
            }
            let wer = t.auftraggeber;
            if !befehle.is_empty() {
                erg.befehle.push((befehle, wer));
            }
        }
        if st.trupps[i].erledigt {
            let t = st.trupps.remove(i);
            // Kern 112 (Daniel 22.11.2026 16:05 "niemals eine sperre"): ein aufgegebenes Ziel wird nicht mehr gesperrt (vorher Kern 97) - die
            // Mitglieder sind sofort frei und werden im selben Takt von ihrem Standort aus neu verteilt
            erg.zeilen.push(format!("gruppe tick {}: Truppe fuer Ziel {} aufgeloest ({} Mitglieder frei) [Art {}]", tick, t.ziel_nr(),
                              t.nur.as_ref().map_or(0, |n| n.len()), art));
            // Kern 116 (Daniel 22.11.2026 16:05 "warum sie nicht dynamisch beim zurueck zum sicheren ort gehen jeden takt neu berechnen"): kein
            // fester Lauf an den sicheren Ort mehr (Kern 98) - die Mitglieder gehoeren sofort wieder der Hauptgruppe; sie vergisst, was sie ihnen
            // frueher gab, und ihr Plan (Sammelpunkt, Reserve, sicher warten seit Kern 115) fuehrt sie noch in diesem Takt. Kern 98s Anlass (der
            // alte Angriffsbefehl lief weiter, die Hauptgruppe ohne Plan gab keinen) deckt Kern 115: ohne Plan wartet sie sicher
            if let Some(g) = st.gruppen.get_mut(&art) {
                let nrs: Vec<i32> = t.nur.iter().flatten().copied().collect();
                g.vergessen(&nrs);
            }
            st.verteilt.remove(&art); // im selben Takt neu verteilen
        } else {
            i += 1;
        }
    }
    for art in arten.iter().copied() {
        let ohne: std::collections::HashSet<i32> = st.trupps.iter().filter(|t| t.typ == art).flat_map(|t| t.nur.iter().flatten().copied()).collect();
        if let Some(g) = st.gruppen.get_mut(&art) {
            g.ohne = ohne;
        }
    }
    // Kern 86: freie Mitglieder der Hauptgruppe auf Ziele verteilen - jede Art hoechstens alle neu_nach Takte (oder sofort nach einer
    // aufgeloesten Truppe); je Aufruf hoechstens VERTEILEN_BUDGET Planungen
    for art in arten.iter().copied() {
        let belegt: std::collections::HashSet<i32> = st.trupps.iter().map(|t| t.ziel_nr()).collect(); // Kern 120: Abwehr negativ
        let Some(g) = st.gruppen.get_mut(&art) else { continue };
        let frei = g.frei();
        // Kern 112 (Daniel 22.11.2026 16:07 "ein gegner kommt dazu (oder geht weg) - ODER unterstuetzung kommt dazu"): neu verteilt wird, sobald
        // sich die Lage aendert - wer frei ist, welche Ziele belegt sind, welche feindlichen Kaempfer es gibt -, sonst hoechstens alle
        // neu_nach Takte (Gebaeude brennen, Schuetzen ziehen: das faengt die Zeit)
        let mut lage: Vec<i32> = frei.iter().map(|m| m.0).collect();
        lage.sort_unstable();
        lage.push(-1);
        let mut b: Vec<i32> = belegt.iter().copied().collect();
        b.sort_unstable();
        lage.extend(b);
        lage.push(-2);
        let sp = g.spieler;
        let mut feinde: Vec<i32> = welt
            .einheiten
            .iter()
            .filter(|e| e.besitzer as i32 != sp && e.besitzer > 0 && e.leben > 0)
            .filter(|e| g.werte.schuetze.contains_key(&(e.typ as i32)) || g.werte.nahkampf.contains_key(&(e.typ as i32)))
            .map(|e| e.nr)
            .collect();
        feinde.sort_unstable();
        lage.extend(feinde);
        let gleich = st.verteil_lage.get(&art) == Some(&lage);
        if gleich && st.verteilt.get(&art).is_some_and(|t| tick - t < g.werte.neu_nach) {
            continue;
        }
        st.verteilt.insert(art, tick);
        st.verteil_lage.insert(art, lage);
        let t0 = Instant::now();
        let (neu, log, planungen, offen) = g.verteilen(welt, &karte, &frei, &belegt, VERTEILEN_BUDGET, tick);
        for zeile in log {
            erg.zeilen.push(format!("gruppe tick {}: {} [Art {}]", tick, zeile, art));
        }
        // Kern 89: der Bedarf geht jedes Mal in die Datei (auch ohne freie Mitglieder - dann ist er am groessten)
        if let Err(e) = std::fs::write(gruppe_bedarf_pfad(art), format!("offen {}\ntick {}\n", offen, tick)) {
            erg.zeilen.push(format!("gruppe tick {}: FEHLER Bedarf nicht geschrieben: {} [Art {}]", tick, e, art));
        }
        if !frei.is_empty() || !neu.is_empty() || offen > 0 {
            erg.zeilen.push(format!("gruppe tick {}: Verteilung - {} frei, {} Truppen neu, {} Planungen, offen {}, {} us [Art {}]", tick, frei.len(),
                              neu.len(), planungen, offen, t0.elapsed().as_micros(), art));
        }
        for (ziel, mitglieder, _) in neu {
            // Kern 123: dieselbe Stelle wie die Probe im Verteiler (Abwehr bei negativer Nummer, Kern 120; Schuetzen-Gedaechtnis der Gruppe)
            let t = g.truppe_aus(ziel, mitglieder.iter().map(|m| m.0).collect());
            st.trupps.push(t);
        }
        let ohne: std::collections::HashSet<i32> = st.trupps.iter().filter(|t| t.typ == art).flat_map(|t| t.nur.iter().flatten().copied()).collect();
        if let Some(g) = st.gruppen.get_mut(&art) {
            g.ohne = ohne;
        }
    }
    for art in arten {
        let frei = vorgaenger_frei(&st.gruppen, art) && andere_bereit(&st.gruppen, art);
        let Some(g) = st.gruppen.get_mut(&art) else { continue };
        g.vorgaenger_frei = frei;
        let Some((befehle, log)) = gruppe_geschuetzt(g, welt, &karte, tick) else { continue };
        for zeile in log {
            // Kern 65: welche Gruppe - die Zeilen der Arten standen gemischt im Protokoll (Auswertung Lauf Rotkaeppchen 18.11.)
            erg.zeilen.push(format!("{} [Art {}]", zeile, art));
        }
        if let Some(grund) = g.halt_grund.take() {
            erg.halts.push((grund, art, g.werte.halt_nur_melden));
        }
        if g.gelernt {
            g.gelernt = false;
            let pfad = gruppe_eichung_pfad(art);
            match std::fs::write(&pfad, g.gelernt_text()) {
                Ok(()) => erg.zeilen.push(format!("gruppe tick {}: gelernte Eichung fuer die naechste Partie nach {} [Art {}]", tick, pfad, art)),
                Err(e) => erg.zeilen.push(format!("gruppe tick {}: FEHLER gelernte Eichung nicht geschrieben ({}): {} [Art {}]", tick, pfad, e, art)),
            }
        }
        if befehle.is_empty() {
            continue;
        }
        let wer = g.auftraggeber;
        erg.befehle.push((befehle, wer));
    }
    erg
}

/// Kern 141, Waechter 4 (Daniel 22.11.2026 21:18 "ausserdem ruckelt das spiel", 21:24 "Ja, so bauen", 21:41 "mach doch lieber 100"): ein
/// Kern-Aufruf, der laenger dauert als ein Takt beim Tempo des Spiels, haelt das Spiel sichtbar auf (Lauf 133: bis 571 ms bei 10 ms je Takt).
/// Gibt die Taktdauer in ms zurueck, wenn der Aufruf laenger war
pub(crate) fn rechenzeit_zu_lang(dauer_ns: u128, tempo: i32) -> Option<f64> {
    if tempo <= 0 {
        return None;
    }
    let takt_ns = 1_000_000_000u128 / tempo as u128;
    (dauer_ns > takt_ns).then_some(takt_ns as f64 / 1.0e6)
}

/// Kern 93 (Daniel 18.11. 23:17 "immer die minimale pause moeglich nehmen merke dir das das ist 1 tick"): haelt das Spiel im selben Takt an
/// Kern 158: in einer ganzen Partie (Werte-Zeile halt_nur_melden) schreibt der Waechter nur eine Zeile "MELDUNG tick T: ..." und haelt nicht an
fn halt_oder_melden(tick: i32, grund: &str, art: i32, nur_melden: bool) {
    if nur_melden {
        schreibe(&format!("MELDUNG tick {}: {} [Art {}]", tick, grund, art));
    } else {
        anhalten(tick, grund, art);
    }
}

fn anhalten(tick: i32, grund: &str, art: i32) {
    unsafe { std::ptr::write_volatile(PAUSE_ADRESSE as *mut i32, 1) };
    schreibe(&format!("HALT tick {}: Spiel angehalten - {} [Art {}]", tick, grund, art));
}

/// Kern 85 (Daniel 18.11. 22:22 "du hast immer noch keinen failsafe wenn etwas nicht klappt"; Lauf Rotkaeppchen Kern 83: ein Fehler in
/// einer Gruppe schaltete den ganzen Kern ab, ab Takt ~21906 fuehrte niemand mehr, 184 Assassinen stauten sich): ein Fehler in einer Gruppe
/// legt nur diese Gruppe neu an (dieselben Werte samt Gelerntem, dasselbe Hauptziel) - der Kern und die anderen Gruppen laufen weiter
fn gruppe_geschuetzt<K: gruppe::Karte>(g: &mut gruppe::Gruppe, welt: &Welt, karte: &K, tick: i32) -> Option<(gruppe::Befehle, Vec<String>)> {
    match catch_unwind(AssertUnwindSafe(|| g.takt(welt, karte, tick))) {
        Ok(x) => Some(x),
        Err(e) => {
            let text = e
                .downcast_ref::<&str>()
                .map(|s| s.to_string())
                .or_else(|| e.downcast_ref::<String>().cloned())
                .unwrap_or_else(|| "unbekannt".to_string());
            schreibe(&format!("GRUPPE FEHLER tick {}: {} - Gruppe der Art {} neu angelegt (Hauptziel {}), der Kern laeuft weiter [Art {}]", tick, text,
                              g.typ, g.haupt, g.typ));
            let mut neu = gruppe::Gruppe::neu(g.werte.clone(), g.haupt, g.typ, g.spieler, g.auftraggeber);
            neu.basis = g.basis;
            *g = neu;
            None
        }
    }
}

fn haende_takt(z: &mut Zustand, tick: i32) {
    let buch = z.buch.get_or_insert_with(Buch::default);
    let welt = &z.welt;
    let mut meldung = buch.wirkung_pruefen(tick, |nr| {
        welt.einheiten.iter().find(|e| e.nr == nr).map(|e| Blick {
            gruppe: e.gruppe as i32,
            zieleinheit: e.zieleinheit as i32,
            zielgebaeude: e.zielgebaeude as i32,
            gruppenziel: welt.trupps.iter().find(|t| t.nr == e.gruppe as i32).map_or(0, |t| t.zielgebaeude as i32),
        })
    });
    meldung.extend(buch.verfallen.drain(..).map(|r| (r, haende::ERG_VERFALLEN)));
    melden(&z.leitung, &meldung);
    // S159: wer an seinem Wegpunkt ankommt, bekommt in diesem Takt den naechsten Schritt seiner Kette
    for w in buch.ketten_weiter(|nr| welt.einheiten.iter().find(|e| e.nr == nr).map(|e| (e.x, e.y))) {
        let nach = match w.nach.art {
            haende::LAUF => format!("Lauf ({},{})", w.nach.a, w.nach.b),
            haende::ANGRIFF_EINHEIT => format!("Angriff Einheit {}", w.nach.a),
            _ => format!("Angriff Gebaeude {}", w.nach.a),
        };
        schreibe(&format!("wegkette tick {}: Einheit {} am Wegpunkt ({},{}) - weiter: {}, danach noch {}", tick, w.nr, w.von.0, w.von.1,
                          nach, w.rest));
    }
    // Daniel 23:07: faellt das angegriffene Gebaeude, kommt das Folgeziel im selben Takt. Daniel 23:31 ("es brennt und sie verbrennen auch,
    // das ist aber erwartbar, bitte sofort ein neues Gebaeude auswaehlen"): ein brennendes Gebaeude (fireDuration > 0, B-150) gilt als gefallen
    for (nr, jetzt, f) in buch.folge_weiter(|g| welt.gebaeude.iter().any(|x| x.nr == g && x.feuer <= 0),
                                            |e| welt.einheiten.iter().any(|x| x.nr == e)) {
        schreibe(&format!("folge tick {}: Gebaeude {} faellt - Einheit {} sofort auf {} {}", tick, jetzt, nr,
                          if f.art == haende::ANGRIFF_GEBAEUDE { "Gebaeude" } else { "Einheit" }, f.a));
    }
    // S155: wer einen durchzusetzenden Laufauftrag hat und gegen einen anderen als den erlaubten Gegner kaempft, bekommt ihn in
    // diesem Takt neu in die Schlange
    let gegner = |nr: i32| welt.einheiten.iter().find(|e| e.nr == nr)
        .filter(|e| e.zustand as i32 == haende::KAMPF_EINHEIT)
        .map(|e| ([e.nahziel as i32, e.zieleinheit as i32], (e.x, e.y)));
    for m in buch.durchsetzen_pruefen(tick, gegner) {
        schreibe(&match m {
            haende::Durchsetzen::Beginn { nr, gegner, auftrag } => format!(
                "durchsetzen tick {}: Einheit {} kaempft gegen {} - Laufauftrag ({},{}) ab jetzt jeden Takt neu", tick, nr, gegner,
                auftrag.a, auftrag.b),
            haende::Durchsetzen::Ende { nr, takte, mal } => format!(
                "durchsetzen tick {}: Einheit {} kaempft nicht mehr gegen einen anderen - nach {} Takten, Laufauftrag {} mal neu",
                tick, nr, takte, mal),
        });
    }
    // Kern 39 (Daniel 16.11.2026 21:52): wer einen wiederholten Angriff hat und weder laeuft noch gegen das Ziel kaempft, bekommt ihn neu
    let zustand = |nr: i32| welt.einheiten.iter().find(|e| e.nr == nr).map(|e| (e.zustand as i32, e.nahziel as i32, e.zieleinheit as i32));
    for w in buch.angriff_wiederholen(tick, zustand, |g| welt.einheiten.iter().any(|e| e.nr == g)) {
        schreibe(&format!("angriff tick {}: Einheit {} (Zustand {}, Gegner {}) - Angriff auf {} wiederholt", tick, w.nr, w.zustand, w.gegner,
                          w.ziel));
    }
    if let Some((g, e, t)) = &buch.warten {
        if !haende::in_gruppe(*g, e) && tick - *t < haende::WARTEN_TAKTE {
            return;
        }
        buch.warten = None;
    }
    let Some(abgabe) = buch.naechster_mit(tick) else { return };
    let (a, einheiten) = (abgabe.auftrag, abgabe.einheiten.clone());
    let alle_mit = |ergebnis: i32| abgabe.ringe.iter().map(|&(_, r)| (r, ergebnis)).collect::<Vec<_>>();
    if !haende::absender_aktiv() {
        schreibe(&format!("haende tick {}: VERWEIGERT - Absender-Umbau von logik.lua fehlt, Befehle gingen an den Menschen \
                           ({} Einheiten, Auftrag {:?})", tick, einheiten.len(), a));
        melden(&z.leitung, &alle_mit(haende::ERG_FEHLER));
        return;
    }
    let platz = einheiten.iter().find_map(|nr| z.welt.einheiten.iter().find(|e| e.nr == *nr).map(|e| e.besitzer as i32));
    let Some(platz) = platz else {
        schreibe(&format!("haende tick {}: keine der {} Einheiten lebt - Auftrag {:?} verworfen", tick, einheiten.len(), a));
        melden(&z.leitung, &alle_mit(haende::ERG_EINHEIT_WEG));
        return;
    };
    // B-182 (10.11.2026, Fairness): Der Kern fuehrt nur Einheiten des eigenen Platzes. Ohne diese Sperre nahm er den Platz vom heutigen
    // Besitzer der Einheit - nach einem Partiewechsel trugen alte Nummern gegnerische Einheiten, und der Kern befahl sie (Reihen 13 bis 16).
    // B-184 (15.11.2026): "eigen" sind die Plaetze, die SamurAI uebernommen hat - nicht der Platz des Menschen am Rechner.
    // Partie 34 (Mensch 1, SamurAI 2): 65.473 Befehle an SamurAIs Einheiten verweigert, keiner ausgefuehrt.
    let maske = eigene_plaetze(&z.leitung);
    if !darf_fuehren(platz, maske) {
        schreibe(&format!("haende tick {}: VERWEIGERT - {} Einheiten von Spieler {}, wir sind Spieler {:?} (nie fremde Einheiten fuehren),                            Auftrag {:?} verworfen", tick, einheiten.len(), platz, plaetze_liste(maske), a));
        for nr in &einheiten {
            buch.freigeben(*nr);
        }
        melden(&z.leitung, &alle_mit(haende::ERG_FREMD));
        return;
    }
    match haende::absetzen(a, &einheiten, platz) {
        Ok((gruppe, gewaehlt)) => {
            if !(a.art == haende::LAUF && z.ausweichen.ist_wegpunkt((a.a, a.b))) {
                // S155: mit den Einheiten - die Auswertung (tools/analysis/befehle_greifen.py kern=) prueft je Einheit, ob er griff
                schreibe(&format!("haende tick {}: Gruppe {}, {} von {} Einheiten von Spieler {}, Auftrag {:?}, Vorrang {} - abgesetzt, \
                                   Einheiten {:?}", tick, gruppe, gewaehlt.len(), einheiten.len(), platz, a, abgabe.vorrang, gewaehlt));
            }
            buch.abgesetzt(a, &gewaehlt, gruppe, tick);
            buch.wirkung_beobachten(&abgabe, &gewaehlt, gruppe, tick);
            let stand: Vec<_> = abgabe.ringe.iter()
                .map(|&(nr, r)| (r, if gewaehlt.contains(&nr) { haende::ERG_ABGESETZT } else { haende::ERG_EINHEIT_WEG }))
                .collect();
            melden(&z.leitung, &stand);
            z.sendetakt = tick;
        }
        Err(e) => {
            schreibe(&format!("haende tick {}: Auftrag {:?} fuer {} Einheiten - FEHLER {}", tick, a, einheiten.len(), e));
            melden(&z.leitung, &alle_mit(haende::ERG_FEHLER));
        }
    }
}

/// S3 Grabenreflex (Daniel 22:27: "sofort erkennen, wenn jemand einen Burggraben setzt - dann soll darauf nicht gegangen
/// werden, sondern einen anderen Weg"): liegt ein neues Grabenfeld bis GRABEN_R am Laufziel einer Kern-Einheit, sucht der Kern
/// das naechste Feld ohne Graben im Umkreis GRABEN_R, das die Einheit erreichen kann, und gibt den neuen Laufauftrag.
fn grabenreflex(z: &mut Zustand, tick: i32, neu: &[(i32, i32)]) {
    let Some(buch) = z.buch.as_mut() else { return };
    let welt = &z.welt;
    let zeilen = Welt::zeilen();
    let mut neue: Vec<(i32, (i32, i32))> = Vec::new();
    for (nr, ziel) in buch.lauf_ziele() {
        let Some(&(gx, gy)) = neu.iter().find(|&&(x, y)| (x - ziel.0).abs().max((y - ziel.1).abs()) <= GRABEN_R) else {
            continue;
        };
        let Some(e) = welt.einheiten.iter().find(|e| e.nr == nr) else { continue };
        let platz = e.besitzer as i32;
        // (gemessen 23:46: eine Einheit kann auf einem Feld mit Gebiet 0 stehen - dann zaehlt das naechste begehbare daneben)
        let von = match wege::gebiet(e.x, e.y) {
            g if g > 0 => g,
            _ => wege::ring_suche((e.x, e.y), (e.x, e.y), 1, 3, |x, y| wege::gebiet(x, y) > 0)
                .map_or(0, |(x, y)| wege::gebiet(x, y)),
        };
        let ersatz = wege::ring_suche(ziel, (e.x, e.y), GRABEN_RING_MIN, GRABEN_RING_MAX, |x, y| {
            !welt.graben_nahe(x, y, GRABEN_R, &zeilen) && wege::kann_hin(platz, von, wege::gebiet(x, y))
        });
        schreibe(&format!("grabenreflex tick {}: Graben bei ({},{}) am Ziel ({},{}) von Einheit {} -> {}", tick, gx, gy,
                          ziel.0, ziel.1, nr, ersatz.map_or("KEIN freies erreichbares Feld bis 10".to_string(),
                                                            |p| format!("neues Ziel ({},{})", p.0, p.1))));
        if let Some(p) = ersatz {
            neue.push((nr, p));
        }
    }
    for (nr, p) in neue {
        // eilig, aber keine Leihe: das alte Ziel liegt am Graben, dorthin soll die Einheit nicht zurueck
        let eilig = Anspruch { vorrang: haende::VORRANG_FLUCHT, ..Anspruch::default() };
        buch.auftrag_mit(nr, Auftrag { art: haende::LAUF, a: p.0, b: p.1 }, true, eilig, tick);
    }
}

/// B-184 (15.11.2026): Plaetze, die SamurAI fuehrt (Bit p = Platz p). Der Lenker schreibt sie in den gemeinsamen Speicher;
/// fehlen sie, gilt wie vor B-184 der Platz des Menschen (currentPlayerSlotID) - dort sass SamurAI vor der Lobby-Uebernahme.
fn eigene_plaetze(leitung: &Option<Option<leitung::Leitung>>) -> u32 {
    let maske = match leitung {
        Some(Some(l)) => l.eigene_plaetze(),
        _ => 0,
    };
    if maske != 0 { maske } else { 1u32 << unsafe { i32_bei(SLOT_ICH) }.clamp(0, 31) }
}

/// Der niedrigste eigene Platz - fuer die Wachen und die Schwaerzung, die genau einen Platz brauchen.
fn eigener_platz(leitung: &Option<Option<leitung::Leitung>>) -> i32 {
    eigene_plaetze(leitung).trailing_zeros() as i32
}

/// B-182 + B-184: Einheiten eines Platzes fuehren nur, wenn der Platz SamurAI gehoert.
pub fn darf_fuehren(platz: i32, maske: u32) -> bool {
    (0..32).contains(&platz) && maske & (1u32 << platz) != 0
}

fn plaetze_liste(maske: u32) -> Vec<i32> {
    (0..32).filter(|p| maske & (1u32 << p) != 0).collect()
}

/// Beschusswache: eigene Kaempfer ("ich"), die stehen und Leben verlieren - Beginn und Ende je Einheit ins Protokoll.
fn beschuss_takt(z: &mut Zustand, tick: i32) {
    let ich = eigener_platz(&z.leitung);
    let welt = &z.welt;
    let w = z.beschuss.get_or_insert_with(beschuss::Wache::default);
    let eigene = welt.einheiten.iter()
        .filter(|e| e.besitzer as i32 == ich && KAEMPFER.contains(&e.typ))
        .map(|e| (e.nr, e.leben, e.x, e.y));
    for m in w.sieh(tick, eigene) {
        match m {
            beschuss::Meldung::Beginn { nr, still } => {
                if let Some(e) = welt.einheiten.iter().find(|e| e.nr == nr) {
                    // (gemessen 00:07: die meisten Faelle sind Nahkaempfe - Nahziel = der Gegner; der Aergerfall ist "steht nur")
                    let art = beschuss::art(e.nahziel, e.zielart, e.mauerfeld, (e.x, e.y), (e.mauerx, e.mauery));
                    schreibe(&format!(
                        "beschuss tick {}: {} - Einheit {} (Typ {}, Zustand {}, Zielart {}, Nahziel {}) bei ({},{}) steht seit {} Takten und verliert Leben ({}) [Fenster {} / still {}]",
                        tick, art, nr, e.typ, e.zustand, e.zielart, e.nahziel, e.x, e.y, still, e.leben,
                        beschuss::SCHADEN_FENSTER, beschuss::STILL_TAKTE));
                }
            }
            beschuss::Meldung::Ende { nr } => schreibe(&format!("beschuss tick {}: Einheit {} - Ende", tick, nr)),
        }
    }
}

/// B-150 Feuer-Auge: brennende Gebaeude (Beginn/Ende) und eigene Kaempfer im Feuer ins Protokoll (feuer.rs, L177).
fn feuer_takt(z: &mut Zustand, tick: i32) {
    let ich = eigener_platz(&z.leitung);
    let welt = &z.welt;
    let w = z.feuer.get_or_insert_with(feuer::Wache::default);
    let haeuser: Vec<(i32, i32, i32, i16)> =
        welt.gebaeude.iter().map(|g| (g.nr, g.x as i32, g.y as i32, g.feuer)).collect();
    let eigene: Vec<(i32, i32, i32, i32)> = welt.einheiten.iter()
        .filter(|e| e.besitzer as i32 == ich && KAEMPFER.contains(&e.typ))
        .map(|e| (e.nr, e.leben, e.x, e.y)).collect();
    let boden = welt::Welt::bodenfeuer(&welt::Welt::zeilen());
    for m in w.sieh(&haeuser, &boden, &eigene) {
        let text = match m {
            feuer::Meldung::Brennt { nr, wert } => {
                let g = welt.gebaeude.iter().find(|g| g.nr == nr);
                g.map_or(String::new(), |g| format!("Gebaeude {} (Typ {}, Spieler {}) bei ({},{}) brennt (Wert {})",
                                                      nr, g.typ, g.besitzer, g.x, g.y, wert))
            }
            feuer::Meldung::Aus { nr } => format!("Gebaeude {} brennt nicht mehr", nr),
            feuer::Meldung::ImFeuer { nr, haus } => {
                let e = welt.einheiten.iter().find(|e| e.nr == nr);
                let wo = if haus == feuer::BODEN { "auf/neben Bodenfeuer".to_string() } else { format!("neben brennendem Gebaeude {}", haus) };
                e.map_or(String::new(), |e| format!("IM FEUER - Einheit {} (Typ {}) bei ({},{}) {}, Leben {} [r {}/{}]",
                                                      nr, e.typ, e.x, e.y, wo, e.leben, feuer::FEUER_R, feuer::BODEN_R))
            }
            feuer::Meldung::Raus { nr } => format!("Einheit {} raus aus dem Feuer", nr),
            feuer::Meldung::BodenAn { anzahl, bei } => format!("Bodenfeuer: {} Felder brennen, z. B. ({},{})", anzahl, bei.0, bei.1),
            feuer::Meldung::BodenAus => "Bodenfeuer aus".to_string(),
        };
        if !text.is_empty() {
            schreibe(&format!("feuer tick {}: {}", tick, text));
        }
    }
    // Kern 65: der Gruppenplaner rechnet das Bodenfeuer als Feuer je Feld (gruppe_takt laeuft nach feuer_takt, im selben Takt)
    z.welt.boden = boden;
}

/// S4b: Auftraege aus dem Ring - Art 1 uebernehmen (a = Auftraggeber), 2 freigeben, 17/4/9 Auftrag mit Vorrang und Frist.
/// Ergebnis je Eintrag; P5: spaeter schreibt der Kern dort auch abgesetzt, wirkt, verfallen hinein.
fn ring_abarbeiten(z: &mut Zustand, tick: i32) {
    let Some(Some(l)) = &z.leitung else { return };
    if let Some((w, r)) = l.ring_heilen() {
        schreibe(&format!("ring tick {}: LESEZAEHLER {} VOR SCHREIBZAEHLER {} - alte Auftraege kamen jeden Takt neu, Python fand den Ring                            voll; Lesezaehler auf {} gesetzt (S160)", tick, r, w, w));
    }
    let liste = l.auftraege();
    if liste.is_empty() {
        return;
    }
    let buch = z.buch.get_or_insert_with(Buch::default);
    let mut zahl = [0usize; 4];
    for &(i, art, nr, a, b, vorrang, frist, auftraggeber) in &liste {
        let ergebnis = match art {
            1 => {
                if buch.uebernehmen_fuer(nr, a) { 1 } else { haende::ERG_FREMD }
            }
            // Kern 43: nur der Auftraggeber, dem die Einheit gehoert (oder ein Eintrag ohne Auftraggeber, die alte Schnittstelle), gibt sie frei -
            // sonst loeschte ein Modul, das sie losgelassen hat, die Kette der Gruppe, die sie inzwischen fuehrt
            2 if auftraggeber != 0 && buch.eigene.get(&nr).is_some_and(|&b| b != 0 && b != auftraggeber) => haende::ERG_FREMD,
            2 => {
                buch.freigeben(nr);
                z.ausweichen.entfernen(nr);
                1
            }
            haende::GEGNER_ERLAUBT => buch.erlauben(nr, a),
            bereit::BEREIT_GEBAEUDE | bereit::BEREIT_LAUF => z.bereit.get_or_insert_with(Default::default).setzen(art, nr, a, b, auftraggeber),
            // Kern 159: rechnet der Faden, gehoeren ihm die Gruppen - der Befehl wartet und gilt, sobald er zurueck ist
            gruppe::GRUPPE if z.faden.is_some() => {
                z.gruppe_warte.push((nr, a, b, auftraggeber, tick));
                1
            }
            gruppe::GRUPPE => gruppe_setzen(&mut z.gruppen, nr, a, b, auftraggeber, tick),
            haende::WEGPUNKT | haende::DANACH_EINHEIT | haende::DANACH_GEBAEUDE => buch.anhaengen(nr, art, a, b, auftraggeber),
            haende::FOLGE_GEBAEUDE | haende::FOLGE_EINHEIT => buch.folge_setzen(nr, art, a, b),
            ausweichen::AUSWEICHEN => match buch.eigene.get(&nr) {
                None => haende::ERG_NICHT_UEBERNOMMEN,
                Some(&besitzer) if besitzer != 0 && auftraggeber != 0 && besitzer != auftraggeber => haende::ERG_FREMD,
                Some(_) => {
                    z.ausweichen.annehmen(vorrang, nr, (a, b), auftraggeber);
                    haende::ERG_ANGENOMMEN
                }
            },
            _ => {
                z.ausweichen.entfernen(nr);
                let untaetig = z.welt.einheiten.iter().find(|e| e.nr == nr).is_none_or(|e| Buch::untaetig(e.zustand as i32, art));
                let anspruch = Anspruch { vorrang, frist, auftraggeber, ring: Some(i) };
                buch.auftrag_mit(nr, Auftrag { art, a, b }, untaetig, anspruch, tick).ergebnis()
            }
        };
        zahl[match ergebnis { 1 | 4 => 0, 0 => 1, -4 => 2, _ => 3 }] += 1;
        l.quittieren(i, ergebnis);
    }
    schreibe(&format!("ring tick {}: {} Eintraege - angenommen {}, doppelt {}, nicht uebergeben {}, abgelehnt {}", tick,
                      liste.len(), zahl[0], zahl[1], zahl[2], zahl[3]));
}

/// B-174: Trupps, die ihren naechsten Wegpunkt brauchen, bekommen ihn als eiligen Laufauftrag: Das Spiel liest ihn erst in der
/// Feldmitte, ein Befehl, der zu spaet kommt, kostet den Wechsel auf diesem Feld.
fn ausweichen_takt(z: &mut Zustand, tick: i32) {
    if z.ausweichen.leer() {
        return;
    }
    let buch = z.buch.get_or_insert_with(Buch::default);
    let welt = &z.welt;
    let schritte = z.ausweichen.takt(tick,
        |nr| welt.einheiten.iter().find(|e| e.nr == nr)
            .map(|e| ausweichen::Stand { x: e.x, y: e.y, planx: e.planx as i32, plany: e.plany as i32 }),
        wege::laufziel_ok);
    for s in schritte {
        let eilig = Anspruch { vorrang: haende::VORRANG_FLUCHT, auftraggeber: s.auftraggeber, ..Anspruch::default() };
        for nr in s.einheiten {
            buch.auftrag_mit(nr, Auftrag { art: haende::LAUF, a: s.punkt.0, b: s.punkt.1 }, true, eilig, tick);
        }
    }
}

/// S4a: Weltbild dieses Takts in den gemeinsamen Speicher (beim ersten Mal anlegen und den Namen protokollieren).
fn leitung_schreiben(z: &mut Zustand, tick: i32) {
    if z.leitung.is_none() {
        let l = leitung::Leitung::oeffnen();
        schreibe(&format!("leitung tick {}: {}", tick, l.as_ref().map_or("FEHLER - gemeinsamer Speicher nicht angelegt".to_string(),
            |l| format!("gemeinsamer Speicher {} ({} Byte), Name in {}", l.name, leitung::GROESSE, leitung::NAME_DATEI))));
        z.leitung = Some(l);
    }
    let ich = eigener_platz(&z.leitung);
    if let Some(Some(l)) = &z.leitung {
        let beschuss = z.beschuss.as_ref().map_or(0, |w| w.betroffen() as u32);
        l.schreiben(&z.welt, tick, z.waechter.epoche, ich, z.graben_zahl.0, z.graben_zahl.1, VERSION, beschuss);
    }
}

/// 17.11.2026: Spur aller Einheiten (spur.rs) - je Takt die Zeilen der Einheiten, die sich geaendert haben, in eine eigene Datei.
fn spur_takt(z: &mut Zustand, tick: i32) {
    let zz = &mut *z;
    let text = zz.spur.get_or_insert_with(spur::Spur::neu).takt(&zz.welt, tick);
    if !text.is_empty() {
        spur_schreiben(&text);
    }
    // Kern 154, nur Messung: was das Lesen in diesem Takt ausgelassen hat (Zeile "takt nr art_vorher art logik stirbt zustand leben plaetze")
    if !zz.welt.blind.is_empty() {
        let mut text = String::new();
        for b in &zz.welt.blind {
            text.push_str(&format!("{} {} {} {} {} {} {} {} {}
", tick, b.nr, b.art_vorher, b.art, b.logik, b.stirbt, b.zustand, b.leben, b.plaetze));
        }
        if let Ok(mut f) = OpenOptions::new().create(true).append(true).open("ucp/villagestudio/samurai_auge.log") {
            let _ = f.write_all(text.as_bytes());
        }
    }
    // Kern 148: Wegplaene der Arbeiter in ihre eigene Datei
    let pfad = zz.spur.get_or_insert_with(spur::Spur::neu).pfad_takt(&zz.welt, tick);
    if !pfad.is_empty() {
        if let Ok(mut f) = OpenOptions::new().create(true).append(true).open(spur::PFAD_DATEI) {
            let _ = f.write_all(pfad.as_bytes());
        }
    }
}

/// Kern 173 (#367): Warenzaehler - jeden neuen Takt alle eigenen Lager lesen, alle GOODS_EVERY Takte den Stand schreiben.
/// Kern 174: reports of the Lua detours, collected apart from ZUSTAND so a detour never waits for (or deadlocks on) the core lock.
/// Kern 179: one queue for gains/losses and refund calls, so a refund call stays in front of the gains it causes.
static GOODS_EVENTS: Mutex<Vec<goods::Msg>> = Mutex::new(Vec::new());
/// Kern 176: gold reports of the Lua gold hooks: (reason id, player, signed change)
static GOLD_EVENTS: Mutex<Vec<(i32, i32, i32)>> = Mutex::new(Vec::new());

fn goods_takt(z: &mut Zustand, tick: i32) {
    // Daniel 29.11.2026 13:25: messen ohne Einschraenkung - alle Spieler; was die KI lesen darf, filtert spaeter die Fairness
    let mask = goods::ALL_PLAYERS;
    let events: Vec<goods::Msg> = match GOODS_EVENTS.lock() {
        Ok(mut q) => std::mem::take(&mut *q),
        Err(_) => Vec::new(),
    };
    for m in events {
        match m {
            goods::Msg::Goods(e) => {
                z.goods.event(e);
            }
            goods::Msg::GiveBack(g) => {
                z.goods.giveback(g);
            }
        }
    }
    z.goods.start_goods(&goods::read_start_left(), mask);
    z.goods.fractions(&goods::read_fractions(), mask);
    let gold: Vec<(i32, i32, i32)> = match GOLD_EVENTS.lock() {
        Ok(mut q) => std::mem::take(&mut *q),
        Err(_) => Vec::new(),
    };
    for (r, p, d) in gold {
        z.goods.gold_event(r, p, d);
    }
    let stores = goods::read_stores();
    let totals = goods::read_totals();
    z.goods.observe(tick, mask, &stores, &totals, &goods::read_table());
    if z.goods_written < 0 || tick < z.goods_written || tick - z.goods_written >= GOODS_EVERY {
        z.goods_written = tick;
        let text = z.goods.report(tick, mask);
        let _ = std::fs::write(GOODS_FILE, text);
    }
}

fn spur_schreiben(text: &str) {
    if let Ok(mut f) = OpenOptions::new().create(true).append(true).open(spur::DATEI) {
        let _ = f.write_all(text.as_bytes());
    }
}

fn ort(feld: usize) -> String {
    Welt::feld_xy(feld).map_or(format!("Feld {}", feld), |(x, y)| format!("({},{})", x, y))
}

fn takt(tick: i32, spieler: i32) -> i32 {
    let start = Instant::now();
    let je = einheiten_je_spieler();
    let leer = je.iter().all(|&n| n == 0);
    let mut z = zustand();
    let mut neuer_takt = false;
    match z.waechter.sieh(tick, leer) {
        Ereignis::NeuerTakt => {
            neuer_takt = true;
            if let Some(vorher) = z.letzter_takt {
                z.m.takt_ns += start.duration_since(vorher).as_nanos();
                z.m.takte += 1;
            }
            z.letzter_takt = Some(start);
            let t0 = Instant::now();
            z.welt.lesen();
            let t1 = Instant::now();
            let g = z.welt.graben_lesen();
            z.graben_zahl = (g.geplant as u32, g.ausgehoben as u32);
            z.m.welt_ns += t1.duration_since(t0).as_nanos();
            z.m.karte_ns += t1.elapsed().as_nanos();
            if !g.neu_geplant.is_empty() || !g.neu_ausgehoben.is_empty() || !g.zugeschuettet.is_empty() || g.plan_geloescht > 0 {
                let orte = |v: &Vec<usize>| v.iter().take(GRABEN_ORTE).map(|&f| ort(f)).collect::<Vec<_>>().join(" ");
                schreibe(&format!(
                    "graben tick {}: neu geplant {} [{}] | neu ausgehoben {} [{}] | zugeschuettet {} [{}] | Planung geloescht {} | jetzt geplant {} ausgehoben {}",
                    tick, g.neu_geplant.len(), orte(&g.neu_geplant), g.neu_ausgehoben.len(), orte(&g.neu_ausgehoben),
                    g.zugeschuettet.len(), orte(&g.zugeschuettet), g.plan_geloescht, g.geplant, g.ausgehoben));
            }
            if !g.neu_geplant.is_empty() || !g.neu_ausgehoben.is_empty() {
                let neu: Vec<(i32, i32)> = g.neu_geplant.iter().chain(g.neu_ausgehoben.iter())
                    .filter_map(|&f| Welt::feld_xy(f)).collect();
                grabenreflex(&mut z, tick, &neu);
            }
            beschuss_takt(&mut z, tick);
            feuer_takt(&mut z, tick);
            ring_abarbeiten(&mut z, tick);
            ausweichen_takt(&mut z, tick);
            bereit_takt(&mut z, tick);
            gruppe_faden(&mut z, tick);
            haende_takt(&mut z, tick);
            leitung_schreiben(&mut z, tick);
            spur_takt(&mut z, tick);
            goods_takt(&mut z, tick);
            z.goods_tick = tick;
        }
        Ereignis::Epoche { von, nach } => {
            if let Some(Some(l)) = &z.leitung {
                l.eigene_plaetze_leeren(); // B-184: Plaetze der alten Partie gelten nicht weiter
            }
            schreibe(&format!("epoche {} tick {} von {} (Sprung {})", z.waechter.epoche, nach,
                              von.map_or("-".to_string(), |v| v.to_string()),
                              von.map_or("-".to_string(), |v| (nach as i64 - v as i64).to_string())));
            z.letzter_takt = Some(start);
            z.letzte_zeile = -1;
            z.welt.epoche();
            z.ausweichen.leeren();
            z.goods.reset(); // Kern 173: Warenzaehler gehoert zur Partie
            z.goods_written = -1;
            z.goods_tick = -1;
            // Kern 45 (Probe 44: die Gruppe aus Probe 43 lief in der neuen Partie weiter, nahm Gebaeude 5 als Ziel und schickte die
            // Speertraeger an einen falschen Sammelpunkt): Gruppe und Bereitschaft gehoeren zur Partie wie Buch und Ring
            z.trupps.clear();
            z.verteilt.clear();
            z.faden = None; // Kern 159: ein Ergebnis aus der alten Partie gilt nicht (der Faden endet von selbst)
            z.gruppe_warte.clear();
            if !z.gruppen.is_empty() {
                z.gruppen.clear();
                schreibe(&format!("gruppe epoche {}: Gruppen der alten Partie geloescht", z.waechter.epoche));
            }
            z.bereit = None;
            // B-182 (10.11.2026, Fairness): Buch und Ring gehoeren zur Partie. Ohne Leeren setzte der Kern nach einem Partiewechsel alte
            // Auftraege an die Einheiten ab, die die alten Nummern jetzt tragen - auch an gegnerische.
            if let Some(b) = z.buch.take() {
                schreibe(&format!("haende epoche {}: Buch geleert - {} uebernommene Einheiten, {} offene Auftraege verworfen",
                                  z.waechter.epoche, b.eigene.len(), b.offen_zahl()));
            }
            if let Some(Some(l)) = &z.leitung {
                let alt = l.auftraege();
                for &(i, _, _, _, _, _, _, _) in &alt {
                    l.quittieren(i, haende::ERG_VERFALLEN);
                }
                if !alt.is_empty() {
                    schreibe(&format!("ring epoche {}: {} Auftraege aus der alten Partie verworfen", z.waechter.epoche, alt.len()));
                }
            }
            if let Some(w) = z.beschuss.as_mut() {
                w.leeren();
            }
            if let Some(w) = z.feuer.as_mut() {
                w.leeren();
            }
            if let Some(s) = z.spur.as_mut() {
                s.leeren();
            }
            spur_schreiben(&format!("spur epoche {} tick {}\n", z.waechter.epoche, nach));
            z.welt.lesen();
            let g = z.welt.graben_lesen();
            schreibe(&format!("graben tick {}: Aufnahme der Epoche - geplant {} ausgehoben {}", tick, g.geplant, g.ausgehoben));
        }
        Ereignis::Pause => {}
        Ereignis::KeinePartie => {
            // Kern 180 (#367 Lauf 4, 29.11.2026 17:24): the goods ledger does not need units - in Siege That on our test map no
            // player had a unit, the core saw "keine Partie" and the ledger wrote nothing. Goods move anyway, so the ledger runs on
            // every tick that goes forward; a tick that goes back is a new game.
            if tick < z.goods_tick {
                z.goods.reset();
                z.goods_written = -1;
            }
            if tick > z.goods_tick {
                goods_takt(&mut z, tick);
            }
            z.goods_tick = tick;
        }
    }
    // Kern 182 (#367): Takt-Bauer - on every tick that goes forward, also without units (the castle builder starts with none,
    // Kern 180); the plan file is looked for once per tick, a builder that stopped (new game) makes room for the next file
    // Kern 184 (#368): Bau-Zaehler - reports of this tick into the journal and the sums (every 100 ticks into the sum file)
    if tick != z.bau.tick {
        if tick < z.bau.tick {
            z.bau = bau::Buch::neu();   // a tick that goes back is a new game
        }
        z.bau.tick = tick;
        let neu: Vec<(bau::Meldung, Option<String>)> = match bau::MELDUNGEN.lock() {
            Ok(mut q) => std::mem::take(&mut *q),
            Err(_) => Vec::new(),
        };
        let mut zeilen = Vec::new();
        for (m, f) in &neu {
            z.bau.zaehlen(m);
            if let Some(l) = bau::zeile(tick, m, f) {
                zeilen.push(l);
            }
        }
        bau::journal(&zeilen);
        if !z.bau.summe.is_empty() && (z.bau.geschrieben < 0 || tick - z.bau.geschrieben >= GOODS_EVERY) {
            z.bau.geschrieben = tick;
            let _ = std::fs::write(bau::SUMME, z.bau.bericht(tick));
        }
    }
    if tick != z.bauer_tick {
        z.bauer_tick = tick;
        // Kern 191 (Daniel 01.12.2026 18:34 "baue das für alle mit allen status"): worker state watch, on while the switch file exists
        if std::path::Path::new(worker_watch::WATCH_FILE).exists() {
            if z.watch_player.is_none() {
                z.watch_player = std::fs::read_to_string(worker_watch::WATCH_FILE).ok().and_then(|t| worker_watch::player_from(&t));
            }
            if let Some(p) = z.watch_player {
                worker_watch::tick(&mut z.worker_seen, p, tick);
            }
        } else if z.watch_player.is_some() {
            z.watch_player = None;
            z.worker_seen.clear();
        }
        if z.bauer.is_none() && std::path::Path::new(bauen::PLANDATEI).exists() {
            z.bauer = bauen::Bauer::laden(tick);
        }
        if let Some(b) = z.bauer.as_mut() {
            b.takt_im_spiel(tick);
            if b.ist_aus() {
                z.bauer = None;
            }
        }
        // Kern 185: every apple delivery of the builder's player (goods ledger, worker reason) as a journal line
        if let Some(sp) = z.bauer.as_ref().map(|b| b.spieler as usize).filter(|&s| s < goods::PLAYERS) {
            const APFEL: usize = 13; // source: goods::FOOD (RT_APPLE = 13)
            // Kern 186: worker reason only - hidden_in is already inside it (lauf40m: sum 1337 = food 1318 + hidden_in 19)
            let neu = z.goods.in_by[sp][APFEL][goods::Reason::Worker as usize];
            if let Some(zeile) = bauen::lieferung(tick, &mut z.liefer_alt, neu) {
                bauen::journal_zeile(zeile);
            }
            let schritte = z.bauer.as_ref().is_some_and(|b| b.plan.schritte); // Kern 189: step lines only when the plan asks
            for zeile in traeger::takt(&mut z.traeger, sp as i32, tick, schritte) { // Kern 187: measurement only
                bauen::journal_zeile(zeile);
            }
        }
    }
    let letzte = z.letzte_zeile;
    if letzte < 0 || tick < letzte || tick - letzte >= PROTOKOLL_ALLE {
        z.letzte_zeile = tick;
        schreibe(&format!("tick {} einheiten {:?}", tick, je));
        let m = &z.m;
        let je_aufruf = |ns: u128| if m.aufrufe > 0 { ns as f64 / m.aufrufe as f64 / 1000.0 } else { 0.0 };
        let je_takt = |ns: u128| if m.takte > 0 { ns as f64 / m.takte as f64 / 1000.0 } else { 0.0 };
        let w = &z.waechter;
        schreibe(&format!(
            "waechter tick {} version {} epoche {} neu {} pause {} wechsel {} keine_partie {} | aufrufe {} kern_us_mittel {:.1} \
             kern_us_max {:.1} | takte {} takt_ms_mittel {:.3} | welt_us {:.1} karte_us {:.1} einheiten {} gebaeude {} max {} | kern_einheiten {} \
             auftraege_offen {} | faden_runden {} faden_alter_max {}",
            tick, VERSION, w.epoche, w.neu, w.pause, w.wechsel, w.keine_partie, m.aufrufe, je_aufruf(m.kern_ns),
            m.kern_ns_max as f64 / 1000.0, m.takte, je_takt(m.takt_ns) / 1000.0, je_takt(m.welt_ns), je_takt(m.karte_ns),
            z.welt.einheiten.len(), z.welt.gebaeude.len(), z.welt.einheiten_max,
            z.buch.as_ref().map_or(0, |b| b.eigene.len()), z.buch.as_ref().map_or(0, |b| b.offen_zahl()), m.faden_runden, m.faden_alter_max));
        if z.ausweichen.befehle > 0 || !z.ausweichen.leer() {
            schreibe(&format!("ausweichen tick {}: {} Trupps, Wegpunkte {}, am Ziel {}, festgelaufen {}", tick, z.ausweichen.zahl(),
                              z.ausweichen.befehle, z.ausweichen.fertig, z.ausweichen.fest));
        }
        z.m = Messung::neu();
    }
    let dauer = start.elapsed().as_nanos();
    z.m.aufrufe += 1;
    z.m.kern_ns += dauer;
    z.m.kern_ns_max = z.m.kern_ns_max.max(dauer);
    // Kern 141, Waechter 4: nur in einem laufenden Takt und nur, wenn eine Gruppe den Halt eingeschaltet hat (Werte-Zeile halt)
    if neuer_takt && (z.gruppen.values().any(|g| g.werte.halt) || z.gruppen_schalter.0) {
        let tempo = unsafe { std::ptr::read_volatile(TEMPO_ADRESSE as *const i32) };
        if let Some(takt_ms) = rechenzeit_zu_lang(dauer, tempo) {
            let text = format!("RECHENZEIT {:.1} ms in einem Aufruf - ein Takt bei Tempo {} dauert {:.1} ms", dauer as f64 / 1.0e6, tempo, takt_ms);
            // Kern 143: im Messlauf (Werte-Zeile rechenzeit_nur_melden) nur die Zeile, kein Halt
            if z.gruppen.values().any(|g| g.werte.rechenzeit_nur_melden) || z.gruppen_schalter.1 {
                schreibe(&format!("rechenzeit tick {}: {}", tick, text));
            } else {
                anhalten(tick, &text, 0);
            }
        }
    }
    if (0..9).contains(&spieler) { je[spieler as usize] as i32 } else { -1 }
}

/// Kern 174 (#367): one call of processResourceGain (into_store 1) or processResourceLoss (0), reported by the detour in logik.lua.
/// ret = return address of the call (tells the caller), probe = 1 for a dry run of processResourceLoss. Returns the number of
/// queued reports, -3 if the queue is unavailable. Measurement only.
#[unsafe(no_mangle)]
pub extern "C" fn samurai_goods_event(into_store: i32, player: i32, ware: i32, amount: i32, ret: i32, probe: i32) -> i32 {
    geschuetzt("samurai_goods_event", || match GOODS_EVENTS.lock() {
        Ok(mut q) => {
            if q.len() < 100_000 {
                q.push(goods::Msg::Goods(goods::Event { into_store: into_store != 0, player, ware, amount, ret: ret as u32, probe: probe != 0 }));
            }
            q.len() as i32
        }
        Err(_) => -3,
    })
}

/// Kern 179 (#367): one call of giveBackResourceForDestroyedBuilding (0x00421D70), reported by the detour at its entry:
/// caller = return address, kind = building id or -1 stone / -2 wood (eraser), percent as passed; for the eraser the tile's
/// height above ground and building layer (else -1). Returns the number of queued reports, -3 if the queue is unavailable.
#[unsafe(no_mangle)]
pub extern "C" fn samurai_goods_giveback(caller: i32, kind: i32, player: i32, percent: i32, tile_height: i32, tile_building: i32) -> i32 {
    geschuetzt("samurai_goods_giveback", || match GOODS_EVENTS.lock() {
        Ok(mut q) => {
            if q.len() < 100_000 {
                q.push(goods::Msg::GiveBack(goods::GiveBack { caller: caller as u32, kind, player, percent, tile_height, tile_building }));
            }
            q.len() as i32
        }
        Err(_) => -3,
    })
}

/// Kern 176 (#367): the gold of `player` changed by `delta` inside the gold function `reason` (ids in goods::gold_reason),
/// measured by the Lua hook before and after the call. Returns the number of queued reports, -3 if the queue is unavailable.
#[unsafe(no_mangle)]
pub extern "C" fn samurai_goods_gold(reason: i32, player: i32, delta: i32) -> i32 {
    geschuetzt("samurai_goods_gold", || match GOLD_EVENTS.lock() {
        Ok(mut q) => {
            if q.len() < 100_000 {
                q.push((reason, player, delta));
            }
            q.len() as i32
        }
        Err(_) => -3,
    })
}

/// Kern 184 (#368): one build check (art 1) or placement (art 2) reported by the hooks in logik.lua, with the game's own result.
/// ctx 1 = inside placeBuilding (a real build), 2 = cursor preview, 0 = other (AI search, quarry pile). For every real build check
/// (refused or not - the cross-check needs both) the tiles are read here, in the same call, while the map is exactly what the
/// game checked. A panic is caught; the reads are the same addresses the game itself reads.
#[unsafe(no_mangle)]
pub extern "C" fn samurai_bau_event(art: i32, player: i32, x: i32, y: i32, cbt: i32, size: i32, fail: i32, reason: i32, ctx: i32,
                                    placed: i32) -> i32 {
    let r = catch_unwind(|| {
        if !(1..=2).contains(&art) || !(0..=8).contains(&player) {
            return -2;
        }
        let m = bau::Meldung { art, spieler: player, x, y, bau: cbt, groesse: size, fail, grund: reason, zusammenhang: ctx, gebaut: placed };
        let felder = if art == 1 && ctx == 1 { Some(bau::felder_lesen(&m)) } else { None };
        match bau::MELDUNGEN.lock() {
            Ok(mut q) => {
                if q.len() < 200_000 {
                    q.push((m, felder));
                }
                q.len() as i32
            }
            Err(_) => -3,
        }
    });
    r.unwrap_or(-9)
}

#[unsafe(no_mangle)]
pub extern "C" fn samurai_version() -> u32 {
    VERSION
}

/// Jeden Aufruf aus logik.lua (nach jedem Takt und in der Pause): gibt die Zahl lebender Einheiten von `spieler` zurueck,
/// -1 bei ungueltigem Spieler, -2 wenn der Kern nach einem Fehler abgeschaltet ist.
#[unsafe(no_mangle)]
pub extern "C" fn samurai_takt(tick: i32, spieler: i32) -> i32 {
    geschuetzt("samurai_takt", || takt(tick, spieler))
}

/// Zahl lebender Einheiten eines Spielers, ohne Protokoll (fuer Pruefungen).
#[unsafe(no_mangle)]
pub extern "C" fn samurai_einheiten(spieler: i32) -> i32 {
    geschuetzt("samurai_einheiten", || {
        let je = einheiten_je_spieler();
        if (0..9).contains(&spieler) { je[spieler as usize] as i32 } else { -1 }
    })
}

/// S1: liest das Weltbild jetzt neu und schreibt es im Lagebild-Format nach ucp/villagestudio/kern_lagebild.txt und
/// kern_gebaeude.txt (Vergleich mit {"lagebild": true} im selben, angehaltenen Takt). Rueckgabe: Zahl der Einheiten, -3 bei
/// einem Schreibfehler.
#[unsafe(no_mangle)]
pub extern "C" fn samurai_welt_schreiben(tick: i32) -> i32 {
    geschuetzt("samurai_welt_schreiben", || {
        let mut z = zustand();
        z.welt.lesen();
        let ich = eigener_platz(&z.leitung);
        z.welt.erreichbar_berechnen(ich);
        match z.welt.schreiben(tick, WELT_EINHEITEN, WELT_GEBAEUDE) {
            Ok(()) => z.welt.einheiten.len() as i32,
            Err(_) => -3,
        }
    })
}

/// S2: Einheit `nr` dem Kern uebergeben (ein Schreiber je Einheit). Rueckgabe 1.
#[unsafe(no_mangle)]
pub extern "C" fn samurai_uebernehmen(nr: i32) -> i32 {
    geschuetzt("samurai_uebernehmen", || {
        zustand().buch.get_or_insert_with(Buch::default).uebernehmen(nr);
        1
    })
}

/// S2: Einheit `nr` zurueckgeben - offene Auftraege fuer sie verfallen. Rueckgabe 1.
#[unsafe(no_mangle)]
pub extern "C" fn samurai_freigeben(nr: i32) -> i32 {
    geschuetzt("samurai_freigeben", || {
        zustand().buch.get_or_insert_with(Buch::default).freigeben(nr);
        1
    })
}

/// S2: Auftrag fuer eine uebergebene Einheit - art 17 Laufen nach (a, b), 4 Angriff auf Einheit a, 9 auf Gebaeude a.
/// Abgesetzt wird im naechsten neuen Takt. Rueckgabe: 1 angenommen, 0 doppelt (laeuft schon), -4 nicht uebergeben,
/// -5 unbekannte Art.
#[unsafe(no_mangle)]
pub extern "C" fn samurai_auftrag(art: i32, nr: i32, a: i32, b: i32) -> i32 {
    geschuetzt("samurai_auftrag", || {
        let mut z = zustand();
        let untaetig = z.welt.einheiten.iter().find(|e| e.nr == nr).is_none_or(|e| Buch::untaetig(e.zustand as i32, art));
        z.buch.get_or_insert_with(Buch::default).auftrag(nr, Auftrag { art, a, b }, untaetig).ergebnis()
    })
}

/// P5: Takt des letzten Gruppenbefehls vom Kern (-1 = noch keiner). logik.lua fragt das, bevor es selbst einen absetzt -
/// zwei Gruppenbefehle im selben Takt verschmelzen zu einer Gruppe (Wissensregister S57).
#[unsafe(no_mangle)]
pub extern "C" fn samurai_sendetakt() -> i32 {
    geschuetzt("samurai_sendetakt", || zustand().sendetakt)
}

/// Gegenprobe zum Fehlerfang: mit TESTFEHLER loest der Kern absichtlich einen Fehler aus; danach liefert jeder Aufruf -2.
/// Jeder andere Wert kommt unveraendert zurueck.
#[unsafe(no_mangle)]
pub extern "C" fn samurai_test_fehler(code: i32) -> i32 {
    geschuetzt("samurai_test_fehler", || {
        if code == TESTFEHLER {
            panic!("absichtlicher Testfehler (Gegenprobe B-145)");
        }
        code
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    // (Nur Funktionen ohne Spielspeicher - takt/welt lesen feste Adressen und duerfen hier nicht laufen.)
    #[test]
    fn rechenzeit_laenger_als_ein_takt_kern141() {
        // gemessen 22.11.2026: Tempowert = Takte je Sekunde (Tempo 100 -> 10,0 ms, 40 -> 25,0 ms)
        assert_eq!(rechenzeit_zu_lang(9_900_000, 100), None, "9,9 ms bei Tempo 100: im Takt");
        assert_eq!(rechenzeit_zu_lang(10_100_000, 100), Some(10.0), "10,1 ms bei Tempo 100: zu lang");
        assert_eq!(rechenzeit_zu_lang(20_000_000, 40), None, "20 ms bei Tempo 40 (25 ms je Takt): im Takt");
        assert_eq!(rechenzeit_zu_lang(571_000_000, 100), Some(10.0), "Lauf 133 Takt 7414");
        assert_eq!(rechenzeit_zu_lang(571_000_000, 0), None, "ohne Tempo keine Aussage");
    }

    #[test]
    fn fehlerfang_schaltet_kern_ab_statt_abzustuerzen() {
        assert_eq!(samurai_test_fehler(7), 7);
        assert_eq!(samurai_test_fehler(TESTFEHLER), AUS);
        assert!(KAPUTT.load(Ordering::Relaxed));
        assert_eq!(samurai_test_fehler(7), AUS);
        assert_eq!(samurai_einheiten(1), AUS);
    }

    /// Kern 68 (Daniel 18.11. 19:52/20:21): die Sklaven gehen erst los, wenn die Speertraeger-Welle am Ziel steht - gibt es keine
    /// Speertraeger (oder keine Gruppe), wartet keiner
    #[test]
    fn folgende_art_wartet_auf_die_welle_am_ziel_kern68() {
        let w = |t: &str| gruppe::Werte::lesen(t).unwrap();
        let mut g: std::collections::BTreeMap<i32, gruppe::Gruppe> = std::collections::BTreeMap::new();
        g.insert(71, gruppe::Gruppe::neu(w("zelle 4\ntempo 12\nfolgt_auf 24\n"), 7, 71, 2, 5));
        assert!(vorgaenger_frei(&g, 71), "ohne Speertraeger-Gruppe: los");
        g.insert(24, gruppe::Gruppe::neu(w("zelle 4\ntempo 12\n"), 7, 24, 2, 5));
        assert!(vorgaenger_frei(&g, 71), "Speertraeger-Gruppe ohne Mitglieder: los");
        g.get_mut(&24).unwrap().mitglieder_zahl = 7;
        assert!(!vorgaenger_frei(&g, 71), "Speertraeger unterwegs: warten");
        g.get_mut(&24).unwrap().am_ziel = true;
        assert!(vorgaenger_frei(&g, 71), "Speertraeger am Ziel: los");
        assert!(vorgaenger_frei(&g, 24), "die Speertraeger folgen keinem");
    }

    /// Kern 168: steht ein Feind am Lord, loest sich jede Truppe mit einem anderen Ziel auf; die gegen den Feind am Lord bleibt
    #[test]
    fn lord_bedroht_truppen_loesen_sich_auf_kern168() {
        let w = gruppe::Werte::lesen("zelle 4\ntempo 12\nlord 55\nnahkampf 24 25\nbewaffnet 24\n").unwrap();
        let mut welt = Welt::neu();
        welt.einheiten = vec![
            welt::Einheit { nr: 3, besitzer: 2, typ: 55, x: 100, y: 300, leben: 20000, zustand: 1, ..Default::default() },
            welt::Einheit { nr: 40, besitzer: 1, typ: 24, x: 105, y: 300, leben: 1000, zustand: 1, ..Default::default() },
        ];
        let truppe = |ziel: i32| {
            let g = gruppe::Gruppe::neu(w.clone(), 0, 24, 2, 5);
            g.truppe_aus(ziel, [10].into_iter().collect())
        };
        let mut t = vec![truppe(77), truppe(-40), truppe(-99)];
        let z = lord_schutz_aufloesen(&mut t, &welt, 5);
        assert!(t[0].erledigt && !t[1].erledigt && t[2].erledigt, "Gebaeude 77 und Feind 99 aufgeloest, Feind 40 am Lord bleibt {:?}", z);
        assert_eq!(z.len(), 2);
        // Gegenprobe: Lord weit weg - keine Truppe wird aufgeloest
        welt.einheiten[0].x = 250;
        let mut t = vec![truppe(77)];
        assert!(lord_schutz_aufloesen(&mut t, &welt, 5).is_empty() && !t[0].erledigt);
    }

    /// Kern 85 (Daniel 18.11. 22:22 "failsafe"): ein Fehler in einer Gruppe legt nur sie neu an - der Kern bleibt an
    #[test]
    fn fehler_in_einer_gruppe_legt_nur_sie_neu_an_kern85() {
        struct Leer;
        impl gruppe::Karte for Leer {
            fn link(&self, _x: i32, _y: i32) -> u8 {
                0xFF
            }
            fn geb(&self, _x: i32, _y: i32) -> i32 {
                0
            }
            fn erreichbar(&self, _s: i32, _a: (i32, i32), _b: (i32, i32)) -> bool {
                true
            }
        }
        let mut g = gruppe::Gruppe::neu(gruppe::Werte::lesen("zelle 4
tempo 12
eichung 2
").unwrap(), 7, 24, 2, 5);
        g.werte.eichung = 3.5; // gelernt
        g.testfehler = true;
        let welt = Welt::neu();
        assert!(gruppe_geschuetzt(&mut g, &welt, &Leer, 10).is_none(), "der Fehler wird gefangen");
        assert!(!g.testfehler && g.haupt == 7 && g.typ == 24 && g.werte.eichung == 3.5 && g.basis.0 == 2.0, "neu angelegt, Gelerntes bleibt");
        assert!(gruppe_geschuetzt(&mut g, &welt, &Leer, 11).is_some(), "danach laeuft sie weiter");
        // eine leere Kette setzt nichts ab und stuerzt nicht
        let mut buch = Buch::default();
        assert!(gruppe::absetzen(&mut buch, &welt, &vec![(1, Vec::new(), false)], 5, 12).is_empty());
    }

    /// Kern 77 (Daniel 18.11. 21:30): die Gruppen gehen gemeinsam los - eine wartet, solange eine andere mit ueberlebbarem Plan noch sammelt
    #[test]
    fn gruppen_gehen_gemeinsam_los_kern77() {
        let w = || gruppe::Werte::lesen("zelle 4
tempo 12
").unwrap();
        let mut g: std::collections::BTreeMap<i32, gruppe::Gruppe> = std::collections::BTreeMap::new();
        g.insert(24, gruppe::Gruppe::neu(w(), 7, 24, 2, 5));
        g.insert(73, gruppe::Gruppe::neu(w(), 7, 73, 2, 5));
        for v in g.values_mut() {
            v.mitglieder_zahl = 5;
            v.kann_angreifen = true;
        }
        g.get_mut(&24).unwrap().bereit = true;
        assert!(!andere_bereit(&g, 24), "die Assassinen sammeln noch - die Speertraeger warten");
        g.get_mut(&73).unwrap().bereit = true;
        assert!(andere_bereit(&g, 24) && andere_bereit(&g, 73), "beide bereit: los");
        g.get_mut(&73).unwrap().bereit = false;
        g.get_mut(&73).unwrap().kann_angreifen = false;
        assert!(andere_bereit(&g, 24), "eine Gruppe ohne ueberlebbaren Plan haelt niemanden auf");
        g.get_mut(&73).unwrap().kann_angreifen = true;
        g.get_mut(&73).unwrap().mitglieder_zahl = 0;
        assert!(andere_bereit(&g, 24), "eine Gruppe ohne Mitglieder haelt niemanden auf");
    }
}

#[cfg(test)]
mod platz_tests {
    use super::{darf_fuehren, plaetze_liste};

    #[test]
    fn samurai_auf_platz_2_fuehrt_eigene_und_nie_fremde_einheiten() {
        // B-184: Mensch auf 1, SamurAI auf 2 - die Maske kommt vom Lenker.
        let maske = 1u32 << 2;
        assert!(darf_fuehren(2, maske));
        assert!(!darf_fuehren(1, maske), "die Einheiten des Menschen bleiben gesperrt (B-182)");
        assert!(!darf_fuehren(3, maske));
        assert!(!darf_fuehren(-1, maske) && !darf_fuehren(40, maske));
    }

    #[test]
    fn zwei_samurais_im_zwei_gegen_zwei() {
        let maske = (1u32 << 2) | (1u32 << 4);
        assert!(darf_fuehren(2, maske) && darf_fuehren(4, maske) && !darf_fuehren(3, maske));
        assert_eq!(plaetze_liste(maske), vec![2, 4]);
    }
}
