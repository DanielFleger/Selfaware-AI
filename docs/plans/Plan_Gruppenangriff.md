# Plan: group attack plan for the spearmen (#365)

Daniel 17.11.2026 20:45: "Die speerträger kamen nicht gebündelt vor sie sollen alle auf einen punkt und gebündelt vorgeschickt werden, und es
soll ein weg gefunden werden wo minimal beschuss erwartet wird, irognischerweise hat es schonmal funktioniert links runter und dann beim markt
nach oben nur dnan bene die drei bogenschützen killen und due hast freie fahrt in einem punk dann direkt auf die linke seite des kornspeichers
und in killen dann direkt weg nd die gebäude darunter killen".
20:47: "Dein Vorschlag für die speerträger wiederholt einfach nur meinen, dabei soll das spiel das ja schlaue berechnen was das beste ist kann
auch sien das meins nicht gut ist aber ich glaube schon". 20:55: "mach weiter mit der schlauen angriffswahl".

## Measured problem (probe 42, round 1, tick 984; korn_wert_schwelle.py, korn_wert_probe42.txt)
- Every spearman scores targets alone (nahkampf._werte -> wirkung.wert_je_takt): value x success / (walk + work ticks).
- Granary: value 100, 18 enemy archers in range of it (all erreichbar=1), success of ONE spearman 0.019, 1,515 ticks of work for one
  spearman (Arbeit der Assassine, Median-Schaetzung x Gebaeudeschaden 75/10). -> 0.00056 per tick; best target (archer 188) 0.0130.
  The granary would need ~2,300 instead of 100 to be chosen. Raising it does not bundle anyone: each spearman still goes alone.
- What is missing is not a number but the group: 7 spearmen share the fire, work 7x faster, and every archer they kill removes fire from
  the rest of the way.

## Design: baukasten/gruppenplan.py (brain first, then hands)
1. Fire map per killed set: sicht.Lage(L - killed shooters, G, sp).feuer_gesamt(cell centre) = expected HP loss per tick of a visible group
   in that cell (all shooters with range and free line, walls/towers count via linie_frei/erhoeht). Walkable cells from the path layer.
2. simulate(route): group HP, n alive; for each step: cheapest-damage path (Dijkstra, damage x ticks per cell) to the target; kill an archer
   in archer HP / (n x dps spear vs archer) ticks; granary in building ticks / n; fire on the group the whole time; killed archers leave the
   fire map. Result: tick the granary falls, HP left, damage per step.
3. Search: candidates = archers whose fire hits the no-kill path to the granary (top K by damage), sequences up to depth D, plus "straight".
   Best plan = earliest granary fall with the group alive (HP left >= one spearman). Then the buildings below/near it as next targets.
4. Gather point: the last cell of the first leg with zero fire; the group waits there until all are in, then one order to all in the
   same tick (kern group order).
5. Daniel's route as comparison case (Lesart, ungeprueft): left down, up at the market, kill the 3 archers on that way, granary from the
   left. Same simulate(); both numbers side by side.

## Check before hands
- Offline on probe 42 lage + path layer: planner output, Daniel's route, straight route - predicted damage and fall tick.
- Validate the fire model on a real game: predicted HP loss of the spearmen vs measured (spur) on the same way. If it is far off, fix the model
  first.
- Only then: NahkampfRaid uses the plan (gather, bundled orders), probe after Daniel's go.

## Three questions (P3.3)
1. All archers with range and line shoot the group: true when the group is the only target in range; with workers around they split fire
   - the model is the cautious side. OK for choosing a way.
2. Spearman dps vs archer (gefecht tabelle) and building ticks (median estimate, not measured for the granary) - the plan output names them
   UNGEMESSEN; measure granary work of spearmen from a game where they took one.
3. Plan changes while walking (archers move): replan each lenker round from the group's position; the gather/bundle stays.

## Not touched
Assassins, slaves, economy, kern.

## Stand 17.11.2026 21:3x (Kern 43 gebaut, nicht im Spiel gemessen)
- crates/samurai-kern/src/gruppe.rs: Ring 28 GRUPPE (nr = Hauptziel, a = Typ, b = Spieler, Auftraggeber kernweg.GRUPPE = 5), Werte aus
  ucp/villagestudio/gruppe_werte.txt (gruppenplan.werte_text). Jeden Takt: neu planen, wenn Hauptziel, Mitglieder oder Schuetzen-Menge sich
  aendern oder ein Schuetze mehr als neu_ab_feldern (8, Startwert) gezogen ist; sammeln, dann alle dieselbe Kette im selben Takt; ohne Plan
  mit lebender Gruppe warten; Hauptziel gefallen -> naechstes feindliches Gebaeude mit Wert (Lesart von "die gebäude darunter").
- Bewertung (Rust und Python gleich): (Horizont 5000 - Fallzeit) x uebrige Mitglieder; Weg = Feuer + Zeitwert (Leben der Gruppe / Horizont)
  je Takt, A*; wer unterwegs faellt, arbeitet am Ziel nicht mit. Feuer x EICHUNG 0,36 (gemessen, feuer_modell_pruefen.py).
- Rechenzeit (Release, 32 Bit, tests/daten/gruppe_probe42_t1769.txt): 157 Folgen in 6,3 ms; Kern und Python waehlen denselben Plan
  (direkt zum Kornspeicher, faellt nach ~1550 Takten, 6 von 7 leben - Modell, nicht gemessen).
- Kern-Freigabe (Ring 2) nur noch vom eigenen Auftraggeber; Python schickt ihn mit (kernweg._freigeben).
- Lenker: gruppe_pruefen in der Eroeffnung und jeder Raid-Runde, Version frisch gelesen; nahkampf.KERN_GRUPPE laesst die Speertraeger los.
- Kern-42-Bereitschaft (Ring 26/27) wird nicht mehr gesetzt (Auftraggeber war der Spieler = Nummer von VORSTOSS).
- Offen: Probe mit samurai_kern_43.dll (Daniels Ja); dort messen: Planzeit je Neuplanung (us im Kern-Protokoll), Sammeln -> Angriff im selben
  Takt fuer alle, Schaden vorhergesagt vs. Spur.

## Kern 83 (18.11.2026 22:08, Daniel "Ja, alle drei bauen")

Auftrag (Daniel 21:59 / 22:02): Grund-Vorsicht ("dass sie feuer ausweichen oder anderen einheiten ... aber dann noch faktoren sind die
darueber stehen z.B. durchspammen oder wenn der vorteil hoeher ist als der nachteil"), Nahkampf-Gefahr (Lauf Kern 82: 7 Speertraeger bei
Gebaeude 16 von Nahkaempfern getoetet, Plan sagte 3003 Schaden), dichtes Sammeln ("bevor sie loslaufen muessen sie alle auf einem punkt sein";
Lauf 82 Takt 6722: einer 7 Felder vom Punkt blieb zurueck).

1. Nahkampf-Gefahr: Werte nahkampf <art> <Schaden je Takt an uns> (wirkung.Wissen.dps, Duell), nah_reichweite (sicht.HALTUNG_RADIUS
   aggressiv 25 - Annahme: Haltung je Feind-Einheit nicht gelesen). Lage.nah = feindliche Nahkaempfer (sicht.NAHKAMPF). Wegkosten je Zelle
   + Schaden der Nahkaempfer in Reichweite (Ausweichen); im Plan je Nahkaempfer Schaden x min(Zeit in Reichweite, Zeit bis wir ihn toeten),
   getoetete zaehlen als Beute.
2. Grund-Vorsicht: jeder Weg (Sammeln, Rueckzug, Welle) laeuft ueber dieselben Kosten (Feuer, Brand, Schuetzen, Nahkaempfer); Warteplaetze
   sicher (Kern 80/81). Darueber steht der Plan: Wert (Beute) gegen Verlust.
3. Dichtes Sammeln: da = hoechstens r(n) Felder vom Punkt, r aus Dichte 2,3 je Feld (gemessen Kern 69); wer nicht da ist, bekommt immer
   wieder den Lauf auf den Punkt; los erst, wenn alle Kandidaten da sind - zurueck bleibt nur, wer nach aufgeben_nach neuen Wegen nicht kam.

Messung je Punkt: Test im Kern mit Gegenprobe; danach Lauf Rotkaeppchen. Nicht angefasst: Eichung je Art (enthaelt bisher Nahkampf-Runden -
nach diesem Kern doppelt gezaehlt, offen: neu messen).
