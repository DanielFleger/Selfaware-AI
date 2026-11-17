# Plan: start orders per tick in the kern (kern 42, #365)

Daniel 17.11.2026 20:31: "nicht alle speertraeger auf einmal losgelaufen genauso wenig wie viele bogenschuetzen, sofort sofort meine ich
sobald sie aus dem keep rauskommen, nicht erst 1 frame danach ... die sollen 1 tick jeden tick passieren"; 20:32 "Ja, beides".
Part 1 (done, e94a2b3a): shooters only as target when erreichbar == 1.

## Problem
The lenker decides once per round (~45-200 ticks). Units leaving the keep get their order in the next round, one after another.
Only the kern (Rust DLL) runs every tick.

## Design
- Kern 42: standing order per unit type ("Bereitschaft"), new ring arts:
  - 26 BEREIT_GEBAEUDE: nr = unit type, a = building number (attack), b unused.
  - 27 BEREIT_LAUF: nr = unit type, a, b = field (walk).
  - a = 0 and b = 0 clears the standing order of that type.
  The kern keeps `bereit: HashMap<typ, Auftrag>` and `gesehen: HashSet<nr>`. Every tick in haende_takt: each own unit of a type with a
  standing order that is not yet in `gesehen` gets the order in the same tick through the same path as ring orders (buch.auftrag_mit,
  VORRANG_LAUFEN), then goes into `gesehen`. Units seen before the standing order was set are also ordered once (gesehen is per order).
  Log line: "bereit tick T: Einheit N (Typ X) -> <Auftrag>".
- Lenker (erstes_spiel / raid): as soon as the raid target of the start spearmen is known (nahkampf target building, Pennerhof target),
  send BEREIT_GEBAEUDE for typ 24 (and the vorstoss archers: BEREIT_LAUF to their staging point). Clear when the target falls.
- Python side: kern_leitung gets `bereit(typ, art, a, b)`; befehlsbuch logs it (ring line with quelle).

## Tests / negative runs
- Rust: unit appears in tick T -> order in tick T, not T+1; second unit of the same type in a later tick also gets it; a unit already
  ordered is not ordered again; clear stops it. Negative: disable the hook -> red.
- Python: lenker sends the standing order when the raid target exists (test with a fake kern).
- Probe like probe 33 (Daniel's go for the probe series 19:59 "gerne", 5 probes - 38-41 done, 41 paused by Daniel 20:31):
  measure tick difference between appearance (spur) and first order (kern log "bereit tick") per start unit; expect 0.

## Not touched
Target choice, Wegfuehrung, economy.

## Stand 17.11.2026 20:4x
- Kern 42 gebaut: crates/samurai-kern/src/bereit.rs (Ring 26 BEREIT_GEBAEUDE, 27 BEREIT_LAUF, nr = Typ, a/b, Auftraggeber = Spieler),
  lib.rs bereit_takt vor haende_takt, Log "bereit tick T: Einheit N (Typ X) -> Auftrag ...". Rust 62 gruen, Gegenprobe rot.
  DLL installiert als ucp/modules/villagestudio-0.1.0/samurai_kern_42.dll. NICHT committet.
- Offen: Python - Lenker sendet beim Partiestart ueber KernLeitung.auftrag(26, 24, <Gegner-Kornspeicher-Nr>, 0, ..., auftraggeber=SP)
  und (27, 22, <Vorstoss-Sammelpunkt x>, <y>); Test mit Fake-Kern; dann Probe mit samurai_kern_42.dll, messen: Takt Erscheinen (Spur)
  vs "bereit tick" je Starteinheit.

## Stand 17.11.2026 20:5x
- Python: baukasten/raid.py `bereitschaft(leitung, G, sp, bergfried)` setzt Ring 26 fuer Typ 24 auf den feindlichen Kornspeicher, der dem
  eigenen Bergfried am naechsten liegt; erstes_spiel.erster_angriff ruft es einmal, sobald der Kern offen ist. tests/test_bereitschaft.py
  (3 Tests, Gegenprobe Ring-Art 27 statt 26 -> rot).
- Bogenschuetzen (Ring 27) NOCH NICHT: der Vorstoss rechnet seine Stellung aus der Lage (vorstoss._stellung), es gibt keinen festen
  Sammelpunkt vor dem Erscheinen. Erst die Speertraeger in einer Probe messen (eine Aenderung je Versuch), dann die Schuetzen.
