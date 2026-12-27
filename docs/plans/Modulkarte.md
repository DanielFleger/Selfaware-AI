# Modulkarte

Erzeugt mit `python -m selfaware.baukasten.karte --schreiben`, nicht von Hand ändern. Quelle: `src/selfaware/baukasten/karte.py`. Plan: [Plan_Baukasten.md](Plan_Baukasten.md).

Gemessen: Der Lenker `runtime/live/erstes_spiel.py` hat 4585 Zeilen, `phase2` davon 1754. Er kennt 104 Schalter. 23 Klassen haben einen eigenen `schritt`, mit 19 verschiedenen Aufrufen.

Bausteine je Stand: Kern 1, eigene Datei 47, im Lenker 15, nicht benutzt 2, steckbar 21. Eine Stelle mit zwei Rollen zählt einmal.

| Stand | Bedeutung |
|---|---|
| steckbar | Eigene Klasse, der Lenker holt sie über den Steckplatz. Eine neue Version lässt sich per Aufstellung einsetzen. |
| nicht benutzt | Eigene Klasse, die der Lenker nie baut. |
| eigene Datei | Steht für sich, ist aber noch kein austauschbarer Baustein. |
| im Lenker | Steht noch in `erstes_spiel.py`. |
| Kern | Teil des Rust-Kerns. |

Ziel (Daniel 24.11.2026 20:11, `configs/modulziele.json`): dauerziel, zwischenziel, archiv oder offen. In der Partie: was `baukasten/leichen.py` mit der Aufstellung lobby_wie_partie34 aus dem Lenker liest - an, aus (mit Grund), im Spiel (erst dort entschieden), nicht im Lenker (ruft ein anderes Modul).

## Apfelwirtschaft

| Modul | Stand | Ziel | In der Partie | Stelle | Schalter |
|---|---|---|---|---|---|
| Apfelplaetze | eigene Datei | dauerziel | an | `macro/nahrungswahl.py:apfel_plaetze`, `macro/nahrungswahl.py:apfel_rate` |  |
| Apfelgruppen | eigene Datei | dauerziel | im Spiel | `macro/economy.py:apfel_gruppen` | `b_versatz` |
| Erste Plantagen | eigene Datei | dauerziel | im Spiel | `macro/eroeffnung.py:plane_essen` |  |

## Brotwirtschaft

| Modul | Stand | Ziel | In der Partie | Stelle | Schalter |
|---|---|---|---|---|---|
| Brotbau | steckbar | dauerziel | an | `macro/brotbau.py:BrotBau` |  |

## Bierwirtschaft

| Modul | Stand | Ziel | In der Partie | Stelle | Schalter |
|---|---|---|---|---|---|
| Bierkette | steckbar | dauerziel | im Spiel | `macro/bierkette.py:Bierkette` | `bier` |

## Nahrung gesamt

| Modul | Stand | Ziel | In der Partie | Stelle | Schalter |
|---|---|---|---|---|---|
| Nahrungswahl | eigene Datei | dauerziel | an | `macro/nahrungswahl.py` | `nahrung_ausbau` |
| Hoefe mischen | eigene Datei | dauerziel | im Spiel | `macro/farmen_mischen.py` |  |
| Hoefe packen | eigene Datei | offen | nicht im Lenker | `macro/farmen_packen.py` |  |
| Nahrungsmodell | eigene Datei | offen | nicht im Lenker | `macro/nahrungsmodell.py` |  |
| Jagd | steckbar | dauerziel | an | `macro/brotbau.py:JagdBau` |  |
| Vorrat kaufen | im Lenker | dauerziel | im Spiel | `Lenker nahrung_puffer`, `Lenker nahrung_notkauf`, `Lenker nahrung_auf_kante` | `rationen` |

## Waffenwirtschaft

| Modul | Stand | Ziel | In der Partie | Stelle | Schalter |
|---|---|---|---|---|---|
| Produktion | im Lenker | dauerziel | an | `Lenker Produktion`, `Lenker produktions_hofplaetze`, `Lenker hofplaetze_live`, `Lenker plaetze_live`, `Lenker hofvorrat_erschoepft` | `produktion`, `produktion_fenster` |
| Lederkette | im Lenker | zwischenziel | aus (V14) | `Lenker LederKette` |  |
| Waffenlager | im Lenker | dauerziel | an | `Lenker waffenlager_ueberhang`, `Lenker waffenlager_ausgleich` |  |

## Grundwirtschaft

| Modul | Stand | Ziel | In der Partie | Stelle | Schalter |
|---|---|---|---|---|---|
| Wirtschaft | steckbar | dauerziel | an | `macro/economy.py:Wirtschaft` | `je_arbeiter`, `vollbeschaeftigung`, `lager_max` |
| Alter Ausbau | nicht benutzt | dauerziel | an | `macro/economy.py:Ausbau` |  |
| Alter Modulname wirtschaft | eigene Datei | archiv | an | `macro/wirtschaft.py` |  |
| Ertragsplaner | steckbar | dauerziel | an | `macro/ertragsplaner.py:Ertragsplaner` |  |
| Ochsenjoch am Steinhaufen (S168) | eigene Datei | dauerziel | im Spiel | `macro/joch.py`, `Lenker baue_joch` |  |
| Startsperre: Gefecht nur mit Daniels Aufstellung (S169) | eigene Datei | offen | nicht im Lenker | `execution/startsperre.py` |  |
| Spielende: Sieg oder Niederlage je Platz (1v2, 24.11.) | im Lenker | dauerziel | im Spiel | `Lenker spielende` |  |
| Alle Stein- und Eisenvorkommen nach Laufzeit (S170) | eigene Datei | dauerziel | im Spiel | `macro/rohstoffe.py`, `Lenker rohstoffe_bauen`, `Lenker rohstoffe_arbeiter` | `rohstoffe` |
| Aufbauplan | eigene Datei | dauerziel | an | `macro/aufbau_planer.py` | `v14` |
| Haushalt | eigene Datei | zwischenziel | aus (KASSE == 'haushalt') | `macro/haushalt.py` | `haushalt_rand`, `steuer_runter`, `steuer_ende`, `stufe2_beliebt`, `gute_dinge` |
| Lagerplatz | eigene Datei | dauerziel | im Spiel | `macro/standort.py` | `umzug` |
| Brandschutz: brennendes Gebaeude sofort abreissen (B1, 24.11.) | steckbar | dauerziel | an | `macro/brandschutz.py:Brandschutz` |  |
| Schlafwerbung: Gebaeude schlafen legen, Bauern anwerben, wecken (W1, 24.11.) | steckbar | dauerziel | an | `macro/schlafwerbung.py:Schlafwerbung` |  |
| Bauen und Platz | im Lenker | dauerziel | an | `Lenker freier_platz`, `Lenker haus_noetig`, `Lenker kosten_spiel`, `Lenker preis`, `Lenker platz_sauber`, `Lenker speicher_nachbauen`, `Lenker baue_schnell`, `Lenker baue_haus`, `Lenker lager_knapp`, `Lenker baue_lager`, `Lenker kosten_aller`, `Lenker wohnraum_fehlt`, `Lenker v14_sperrflaechen` | `abriss`, `huetten_voraus`, `neubau_sicher` |
| Holz und Stein | im Lenker | dauerziel | im Spiel | `Lenker v16_holzfaeller`, `Lenker haufen_hat_stein`, `Lenker stein_joche`, `Lenker v14_steinpflicht`, `Lenker stein_pflicht` | `holzfaeller_max`, `holzfaeller_je_baum`, `holzfaeller_vorab`, `holz_kaufen`, `holz_spam`, `stein_max`, `stein_parallel`, `steinbruch_zuerst`, `steinbrueche_frueh`, `joch_nach_stein` |
| Markt | im Lenker | dauerziel | im Spiel | `Lenker verkaufen`, `Lenker verkaufslose` |  |

## Bestellung Raid

| Modul | Stand | Ziel | In der Partie | Stelle | Schalter |
|---|---|---|---|---|---|
| Raid-Werbung | steckbar | dauerziel | an | `baukasten/raid.py:RaidBestellung`, `micro/tasks/raids.py:werbung`, `baukasten/bestellung.py` | `bestellung`, `raids`, `raid_reihenfolge` |
| Assassinen werben | im Lenker | dauerziel | an | `Lenker phase1`, `Lenker phase2`, `Lenker loewen_am_posten` |  |
| Kauf nach Wirkung | eigene Datei | dauerziel | an | `baukasten/wirkung.py:kaufen`, `baukasten/wirkung.py:Wissen`, `baukasten/einheiten.py`, `baukasten/eichung.py` |  |
| Obergrenze Kaempfer | eigene Datei | zwischenziel | aus (int(arg.get('einheiten_max', 0)) > 0) | `baukasten/obergrenze.py:Obergrenze` | `einheiten_max` |

## Bestellung Angriff

| Modul | Stand | Ziel | In der Partie | Stelle | Schalter |
|---|---|---|---|---|---|
| Streitkolben | im Lenker | dauerziel | im Spiel | `Lenker ruestung_kaufen`, `Lenker anwerbewelle`, `Lenker anwerbe_menge`, `Lenker werbung_freigegeben`, `Lenker werbung_gemerkt`, `Lenker abwanderer_zuerst`, `Lenker kaserne_am_feuer` | `streitkolben`, `schub`, `einzelkauf`, `aufloesen` |
| Bilanz | im Lenker | dauerziel | im Spiel | `Lenker bilanz_schritt`, `Lenker bestzeit_split`, `strategy/bilanz.py` |  |
| Heer | im Lenker | dauerziel | an | `Lenker phase2` | `heer_anteil` |
| Endspurt | eigene Datei | offen | aus (ENDSPURT; streitkolben) | `strategy/endspurt.py` | `endspurt` |

## Bestellung Verteidigung

| Modul | Stand | Ziel | In der Partie | Stelle | Schalter |
|---|---|---|---|---|---|
| Notwerbung | im Lenker | dauerziel | an | `Lenker phase2` | `notwerbung` |

## Einsatz Raid

| Modul | Stand | Ziel | In der Partie | Stelle | Schalter |
|---|---|---|---|---|---|
| Raid-Einsatz | steckbar | dauerziel | an | `baukasten/raid.py:RaidEinsatz` | `ohne_angriff` |
| Zielvergabe | eigene Datei | offen | nicht im Lenker | `baukasten/zielvergabe.py` |  |
| Wertrechnung (Wirtschaftsrennen, Arbeiter-Modell) | eigene Datei | dauerziel | an | `baukasten/wert.py` |  |
| Regler (Wertungsseite -> Handeln) | eigene Datei | offen | nicht im Lenker | `baukasten/regler.py` |  |
| Nahkampf-Raid | steckbar | dauerziel | an | `micro/tasks/nahkampf.py:NahkampfRaid` |  |
| Brandtrupp | steckbar | dauerziel | an | `micro/tasks/raids.py:Brandtrupp` |  |
| Reiterjagd | steckbar | dauerziel | an | `micro/tasks/raids.py:Reiterjagd` |  |
| Deckung | steckbar | dauerziel | an | `micro/tasks/raids.py:Deckung` |  |
| Vorstoss | steckbar | dauerziel | an | `micro/tasks/vorstoss.py:Vorstoss` | `vorstoss`, `vorstoss_bis` |
| Assassinen einzeln | steckbar | dauerziel | an | `micro/tasks/assassinen.py:Einzeln` | `assassinen`, `lord_sofort`, `heer_ueberschuss` |

## Einsatz Angriff

| Modul | Stand | Ziel | In der Partie | Stelle | Schalter |
|---|---|---|---|---|---|
| Feldzug | steckbar | dauerziel | an | `micro/tasks/feldzug.py:Feldzug` | `weg`, `angriff_ab` |
| Alter Angriffstrupp | nicht benutzt | dauerziel | an | `micro/tasks/assassinen.py:Angriffstrupp` |  |
| Lord-Anlauf der Assassinen | steckbar | dauerziel | an | `micro/tasks/assassinen.py:Einzeln` |  |

## Einsatz Verteidigung

| Modul | Stand | Ziel | In der Partie | Stelle | Schalter |
|---|---|---|---|---|---|
| Waechter | steckbar | dauerziel | an | `micro/tasks/waechter.py:Waechter` | `waechter` |
| Lord-Steuerung (ein Befehlsgeber fuer den Lord, 24.11.) | steckbar | dauerziel | an | `micro/tasks/lord.py:Lord` |  |
| Lordwache | eigene Datei | archiv | aus (streitkolben) | `micro/tasks/lordwache.py` | `lord_feuer` |
| Fallenwache | steckbar | dauerziel | im Spiel | `micro/tasks/fallenwache.py:Fallenwache` | `fallen` |
| Kornring | steckbar | dauerziel | im Spiel | `macro/kornring.py:Kornring` | `kornring`, `gruben` |
| Graben | steckbar | dauerziel | an | `macro/kornring.py:Graben` | `graben` |
| Graben und Mauer setzen | im Lenker | dauerziel | im Spiel | `Lenker plane_graben`, `Lenker schicke_graeber`, `Lenker setze_mauer`, `Lenker setze_grube` |  |

## Werkzeugkasten

| Modul | Stand | Ziel | In der Partie | Stelle | Schalter |
|---|---|---|---|---|---|
| Ausweichen | eigene Datei | dauerziel | im Spiel | `baukasten/ausweichen.py`, `kern/ausweichen.rs`, `Lenker ausweichen_kern` | `ausweichen` |
| Breite Aufstellung | eigene Datei | offen | nicht im Lenker | `baukasten/formation.py:breit` |  |
| Stapeln | eigene Datei | dauerziel | an | `micro/tasks/assassinen.py:_stapel_rechnung` |  |
| Zuweisung | eigene Datei | offen | nicht im Lenker | `micro/zuweisung.py` |  |
| Wegfuehrung | eigene Datei | dauerziel | im Spiel | `micro/wegfuehrung.py` |  |
| Logbuch je Einheit | eigene Datei | dauerziel | an | `micro/unit_log.py` |  |
| Kettenpruefung je Befehl | eigene Datei | dauerziel | an | `micro/chain_audit.py` |  |
| Laufmodell je Art und Gelaende | eigene Datei | offen | nicht im Lenker | `services/laufmodell.py` |  |

## Scaling

| Modul | Stand | Ziel | In der Partie | Stelle | Schalter |
|---|---|---|---|---|---|
| Raid-Sollzahlen | eigene Datei | dauerziel | an | `micro/tasks/raids.py:werbung` | `sklaven_soll`, `reiter_soll`, `deckung_soll` |
| Bevoelkerung und Kasse | steckbar | dauerziel | an | `macro/economy.py:Wirtschaft` | `bevoelkerung_ziel`, `kasse`, `kasse_grenze`, `kasse_stufe`, `gold_ziel`, `wachstum_boden`, `penner` |

## Acceleration

| Modul | Stand | Ziel | In der Partie | Stelle | Schalter |
|---|---|---|---|---|---|
| Eroeffnung | eigene Datei | dauerziel | im Spiel | `macro/eroeffnung.py` | `eroeffnung` |
| Kausal-Entscheider | eigene Datei | dauerziel | im Spiel | `learning/kausal.py` | `entscheider`, `kausal_horizont`, `kausal_sparen` |

## Haende

| Modul | Stand | Ziel | In der Partie | Stelle | Schalter |
|---|---|---|---|---|---|
| Befehlsweg | eigene Datei | dauerziel | an | `execution/kernweg.py`, `game/kern_port.py`, `kern/haende.rs`, `kern/leitung.rs`, `kern/wege.rs`, `kern/lib.rs`, `Lenker kernweg_senden`, `Lenker raid_kern`, `Lenker steuer_zeile`, `Lenker erster_angriff`, `Lenker erster_angriff_uebergeben`, `Lenker gruppe_pruefen`, `Lenker _gruppe_pruefen_art`, `Lenker _sklaven_nach_bedarf`, `baukasten/gruppenplan.py` | `kernweg`, `raid_kern`, `schnelle_steuerung` |
| Auftragsbuch | eigene Datei | dauerziel | an | `execution/auftragsbuch.py`, `execution/ledger.py` |  |
| Lord-Sperre | eigene Datei | dauerziel | an | `execution/lordschutz.py` |  |
| Kampfschutz | eigene Datei | dauerziel | an | `execution/kampfschutz.py` |  |
| Rollen je Einheit | eigene Datei | dauerziel | an | `micro/rollen.py` |  |
| Steckbrief je Einheitenart | eigene Datei | dauerziel | im Spiel | `baukasten/arten.py` |  |
| Spielbefehle | eigene Datei | dauerziel | an | `game/ucp/befehl.py`, `game/ucp/shared_file.py`, `game/ucp/instanzen.py`, `game/ucp/bauen.py`, `game/ucp/drehwert.py` |  |

## Augen

| Modul | Stand | Ziel | In der Partie | Stelle | Schalter |
|---|---|---|---|---|---|
| Lagebild | im Lenker | dauerziel | an | `Lenker lords`, `Lenker lage`, `Lenker betriebe`, `Lenker karte_laden`, `Lenker pruefe_begehbar`, `Lenker wegtest`, `Lenker lies_mauer`, `Lenker lies_logik`, `Lenker lies_haltung`, `Lenker runde_lesen`, `Lenker eigene_gebaeude`, `Lenker steht_bei` |  |
| Weltbild des Kerns | Kern | dauerziel | an | `kern/welt.rs`, `kern/beschuss.rs`, `kern/feuer.rs`, `kern/waechter.rs`, `kern/spur.rs`, `kern/bereit.rs`, `kern/gruppe.rs`, `kern/sicht.rs`, `kern/goods.rs`, `game/kern_leitung.py` |  |
| Dienste | eigene Datei | dauerziel | an | `services/bedrohung.py`, `services/gefahrenzone.py`, `services/gefecht.py`, `services/schussfeld.py`, `services/sicht.py`, `services/spielwerte.py`, `services/uebersicht.py`, `services/wegkarte.py`, `services/balance.py`, `services/sichtlinie_spiel.py` |  |
| Spiel lesen | eigene Datei | offen | nicht im Lenker | `game/ucp/aufbau.py`, `game/ucp/steuerkarte.py` |  |

## Lernen

| Modul | Stand | Ziel | In der Partie | Stelle | Schalter |
|---|---|---|---|---|---|
| Lernkreis | eigene Datei | offen | nicht im Lenker | `learning/lernen.py`, `learning/lernen_1v1.py`, `learning/partie_lernen.py` | `trainingsstand`, `trainingsstand_ab` |
| Gezielte Tests | eigene Datei | offen | nicht im Lenker | `learning/task_catalogue.py` |  |

## Rahmen

| Modul | Stand | Ziel | In der Partie | Stelle | Schalter |
|---|---|---|---|---|---|
| Start und Ablauf | im Lenker | dauerziel | an | `Lenker signal_da`, `Lenker s32`, `Lenker schreib`, `Lenker partie_pruefen`, `Lenker warte_bis`, `Lenker saat_laden`, `Lenker saat_lesen`, `Lenker saat_merken`, `Lenker gefecht_starten`, `Lenker ki_aus`, `Lenker angleichen`, `Lenker eins_gegen_eins_start`, `Lenker anhaengen`, `Lenker uebernehmen_start`, `Lenker phase1`, `Lenker phase2`, `Lenker main` | `angleich_tick`, `anhaengen`, `bis_tick`, `eins_gegen_eins`, `experiment`, `fehlerprobe`, `gegner`, `gegner_erwartet`, `gegner_ki`, `karte`, `kurz`, `leere_ki`, `mensch`, `mensch_gegner`, `minuten`, `nur_phase2`, `pauseprobe`, `plan`, `plaetze`, `regel50`, `start`, `startliste`, `stopp_tote`, `tempo`, `uebernehmen`, `verbuendet`, `ziel_tick`, `zuschau_tempo` |
| Wachen | eigene Datei | dauerziel | an | `runtime/live/partner.py`, `runtime/live/stillstand.py`, `runtime/live/zielwaechter.py`, `runtime/live/samurai_wache.py` |  |
| Laden und Speichern | eigene Datei | dauerziel | an | `game/ucp/laden.py`, `game/ucp/speichern.py` |  |
| Spielmechanik: Start, Lobby, Speichern/Laden, Sandkasten (Daniel 15.11.) | eigene Datei | offen | nicht im Lenker | `game/ucp/shc.py` |  |
| Baukasten | eigene Datei | dauerziel | an | `baukasten/aufstellung.py`, `baukasten/karte.py`, `baukasten/leichen.py` | `aufstellung` |
