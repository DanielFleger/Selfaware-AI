# -*- coding: utf-8 -*-
"""Erstes Spiel (M14, Daniel 04.10.2026 21:54): Eroeffnung nach Plan, dann Echtzeit mit Tempo 40.

Phase 1 (Spiel steht bei Tick 600): Startholz nach data/research/eroeffnung_plan.json verbauen (Holzfaeller, Kornspeicher,
Apfelplantagen, Steinbruch + Ochsenjoch, Huetten), dann das leere Lager abreissen und am geplanten Platz neu
setzen (Daniels Regel). Jeder Bau mit Erfolgskontrolle; Stand wird gesichert.
Phase 2 (Echtzeit): Tempo 40, laeuft. Alle paar Sekunden: Lage mitschreiben und zwei Regeln anwenden -
  - Haeuser (Daniel): liegt die Zahl der Arbeiter, die alle eigenen Betriebe brauchen, ueber den Wohnplaetzen,
    wird eine Huette gebaut (5 Holz), so nah wie moeglich am Bergfried.
  - Lager (Daniel): ein Lagerteil fasst je Rohstoff ~48; wird der Platz knapp, wird ein 4er-Block angebaut
    (kostet nichts), damit kein Traeger warten muss oder seine Ware verliert.
Fehlerkontrolle (Daniel): vorab Gefecht/Mensch/gameOver; laufend: steht die Spielzeit oder ist gameOver 1 -> Abbruch.

Waechter (M15, Daniel 22:42): mit waechter=ja liest jede Runde das Lagebild und schickt Verteidiger (waechter.py).
Aufruf:  uv run python -m selfaware.runtime.live.erstes_spiel [minuten=10] [tempo=40] [nur_phase2=nein] [waechter=nein] [start=<Spielstand>] [bis_tick=N] [assassinen=N lebende, Tote werden ersetzt; -1 = ohne Grenze] [trainingsstand=<Name>] [trainingsstand_ab=40]
         Tests mit Hoechstgeschwindigkeit (Daniel 22:55): tempo=1000 bis_tick=...
Stop von aussen: Datei var/legacy/STOP anlegen.
"""

from selfaware import workspace as _workspace
import json, math, os, re, sys, time

from selfaware.baukasten import aufstellung as AF
from selfaware.macro import joch as JO     # S168: Platz der Ochsenjoche
from selfaware.baukasten import einheiten as EH
from selfaware.baukasten import raid as RB
from selfaware.micro.tasks import nahkampf as NK
from selfaware.execution import kampfschutz  # B-182 S118
from selfaware.baukasten.bestellung import Bestellung
from selfaware.game.ucp.laden import lade_stand, befehl, peek
from selfaware.macro.schlafwerbung import ARTEN as SCHLAF_ARTEN, BEFEHL_SCHLAF, schlaf_adresse
from selfaware.game.ucp.steuerkarte import laufe, tick, spielzustand
from selfaware.game.ucp.bauen import NACH_TYP, gebaeude_von, vorrat, baue_irgendwo
from selfaware.micro.tasks.waechter import Waechter, lies_lagebild, lies_gebaeude
from selfaware.micro.tasks.assassinen import Angriffstrupp, Einzeln
from selfaware.game.ucp.befehl import sende, neue_id, ABZUG, INSTANZ, SPIELER, PARTNER
from selfaware.macro.wirtschaft import Wirtschaft, apfel_gruppen
from selfaware.macro.ertragsplaner import Ertragsplaner
from selfaware.micro.tasks.lord import Lord  # noqa: F401 - Steckplatz "lord"; die Code-Kennung folgt den Importen (test_baukasten)
from selfaware.macro.brandschutz import Brandschutz  # noqa: F401 - Steckplatz "brandschutz" (Code-Kennung)

HIER = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(_workspace.DATA)
SP = SPIELER         # 19.10. (1v1): SHC_SPIELER waehlt den Spieler dieses Lenkers, sonst 1
# 18.10. (1018g: beide Lenker starteten Phase 2 in derselben Sekunde und schrieben in DIESELBE lage_..._i4.jsonl.gz):
# Laufdateien tragen je Spieler eine eigene Endung
LAUF_ENDUNG = "_i%d%s" % (INSTANZ, "" if SP == 1 else "_sp%d" % SP)
PD = 0x0115BDF8 + SP * 0x39F4
ARBEITER_JE = {3: 1, 32: 1, 30: 1, 31: 1, 33: 1, 20: 3, 4: 1, 5: 2, 7: 1, 6: 1, 16: 1, 13: 1}   # Betrieb -> Arbeiter (Steinbruch 3, Mine 2: Annahme)
LAGERWAREN = ("holz", "hopfen", "stein", "eisen", "pech", "weizen", "mehl")
LOG = os.path.join(D, "erstes_spiel_log%s%s.txt" % ("" if INSTANZ == 1 else INSTANZ, "" if SP == 1 else "_sp%d" % SP))   # je Instanz (und Spieler) ein Protokoll
# 19.10. (Daniel: "1v1 Selfaware gegen sich selbst", "Start angleichen: gleiche Waren, gleiches Gold, gleiche Starttruppen"):
# eins_gegen_eins=ja (Lenker von Spieler 1): Gefecht mit startpause 1, die KI der Gegner-Plaetze sofort aus (currentAIArray,
# PlayerData.aiType, Mensch-Eintrag), bis ANGLEICH_TICK laufen lassen (die Startwaren treffen bis ~Tick 600 ein, gemessen),
# dann angleichen (Waren und Gold wie Spieler 1, Truppen je Art auf den groesseren Bestand) und pausiert warten, bis der
# Lenker von Spieler 2 (anhaengen=ja, SHC_SPIELER=2) bereit ist - erst dann laufen beide gleichzeitig los.
PROZESS_START = time.time()     # 19.10. (1v1): Signale aelter als dieser Lenker gelten nicht (alte Dateien eines frueheren Laufs)


def signal_da(datei):
    return os.path.exists(datei) and os.path.getmtime(datei) >= PROZESS_START - 1


import selfaware.runtime.live.partner as PT
# 18.10. (Daniel 22:22 "fixe diese und alle moeglichen auftretenden Fehlermeldungen"): Ende-Meldungen der beiden 1v1-Lenker
ENDE = PT.Ende(_workspace.STATE, INSTANZ, SP, PROZESS_START)
START_FERTIG = False      # 1v1: Startsignal ausgetauscht - erst danach laeuft ein Fehler in Phase 1 in Phase 2 weiter
FEHLERPROBE, PAUSEPROBE = None, None   # Pruefschalter (Tick): einmal einen Rundenfehler werfen / das Spiel anhalten


MENSCH, MENSCH_GEGNER = False, False   # 19.10. 19:30: mensch=ja (Starter fuer Spieler 1), mensch_gegner=ja (KI gegen einen Menschen)
UEBERNEHMEN = False  # 19.10. 20:05 uebernehmen=ja: der Mensch hat das Gefecht in der Lobby gestartet, wir spielen den Platz der Ratte
                     # (samurai_wache.py) - nie pausieren, nie Tempo oder Kamera aendern (es ist SEIN Spiel)
EINS_GEGEN_EINS, ANHAENGEN, ANGLEICH_TICK = False, False, 150   # 150: beide Lords stehen (mit zwei Menschen ist der Start gleich)
BARRIERE_START = os.path.join(_workspace.STATE, '.eins_gegen_eins_start%s.json' % ('' if INSTANZ == 1 else INSTANZ))
BARRIERE_BEREIT = os.path.join(_workspace.STATE, '.eins_gegen_eins_bereit%s.json' % ('' if INSTANZ == 1 else INSTANZ))
WARE_NR = {"Holz": 2, "Hopfen": 3, "Stein": 4, "Eisen": 6, "Pech": 7, "Weizen": 9, "Brot": 10, "Kaese": 11, "Fleisch": 12,
           "Apfel": 13, "Bier": 14, "Gold": 15, "Mehl": 16, "Bogen": 17, "Armbrust": 18, "Speer": 19, "Pike": 20, "Keule": 21,
           "Schwert": 22, "Leder": 23, "Ruestung": 24}     # abgelesen logik.lua (vorrat)
TRUPPEN_ARTEN = {22, 23, 24, 25, 26, 27, 28, 29, 30, 70, 71, 72, 73, 74, 75, 76}

def s32(v): return v - 0x100000000 if v > 0x7FFFFFFF else v

def schreib(text):
    print(text)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(time.strftime("%H:%M:%S ") + text + "\n")

def partie_pruefen():
    """Fehlerkontrolle (Daniel 04.10.) OHNE Tempo zu aendern: laeuft das Gefecht, ist der Mensch eingetragen, gameOver 0?
    (plantagen_lauf.vorab() stellt Tempo 1000 - in einer Live-Partie ein sichtbarer Sprung, Daniel 22:54.)"""
    zustand = {"Ansicht": peek(0x01FE7D1C)[0], "gameOver": peek(0x0117D500)[0],
               "Mensch": s32(peek(0x0191DE10 + SP * 4)[0]), "Platz": peek(0x01A275DC)[0]}
    if zustand != {"Ansicht": 14, "gameOver": 0, "Mensch": 1, "Platz": SP}:
        raise SystemExit("TESTBEDINGUNG FEHLT: %s" % zustand)
    return zustand

def warte_bis(bedingung, text, sekunden=90, pflicht=True):
    """Bei LAUFENDEM Spiel warten, bis bedingung() wahr ist (keine Tick-Pause - Daniel 22:54 "ohne komische Pausen").
    pflicht=False: bei Zeitablauf None statt Abbruch."""
    ende = time.time() + sekunden
    while time.time() < ende:
        if bedingung():
            return tick()
        time.sleep(0.02)        # unter einem Tick (Daniel 23:01: keine festen Wartezeiten)
    if not pflicht:
        return None
    raise SystemExit("ZEIT UM beim Warten auf: %s (Tick %s)" % (text, tick()))

TEAM_ADRESSE = 0x01A275B5   # Team-Byte je Platz (Partie-starten.md 2b, gemessen 15.11.2026: Sitze 2+3 -> 00 01 01)


def spielende(getoetet, sp, lebende_lords, team=None):
    """getoetet: Spieler -> wer seinen Lord toetete (0 = lebt oder Platz leer). ('niederlage', Toeter), ('sieg', [Gegner]) oder None.
    Gegner = jeder andere Platz mit lebendem oder getoetetem Lord (leere Plaetze zaehlen nicht), ausser er sitzt im selben Team
    (team: Platz -> Team-Byte, 0 = ohne Team). Daniel 24.11.2026 20:05: "dann ist es egal wie viele samurai im spiel sind und welche sonst da sind"."""
    team = team or {}
    if getoetet.get(sp, 0) > 0:
        return ("niederlage", getoetet[sp])
    mein = team.get(sp, 0)
    feinde = sorted(s for s in ({s for s, t in getoetet.items() if t > 0} | set(lebende_lords)) - {sp}
                    if not (mein and team.get(s, 0) == mein))
    if feinde and all(getoetet.get(f, 0) > 0 for f in feinde):
        return ("sieg", feinde)
    return None


def lords():
    return [tuple(int(v) for v in m) for m in re.findall(r"LORD \d+: Spieler (\d+) bei \((\d+),(\d+)\)",
                                                          " ".join(befehl({"lords": True}, 1.0, bis="LORDS")))]

SAAT_DATEI = os.path.join(D, "saat_liga.json")
SAAT_FELDER = ("karte", "partie", "wert1", "wert2", "zaehler1", "zaehler2")
GEGNER_ZAHL = 1
LIGA_GEFECHT = {"eigenesGefecht": True, "karte": "Liga_Grumpy Neighbors", "ki": 1, "gegner": 1, "ausgleich": 3,
                "startliste": [0, 1, 246, 246, 246, 246, 246, 246]}   # aus dem M19-Stand gelesen: Mensch Platz 0, Rotkaeppchen 1

def saat_laden(datei=SAAT_DATEI):
    """Feste Saat (Daniel 23:13): gleiche Zufallswerte bei jedem Start -> gleiche Partie, solange unser Lenker gleich spielt."""
    return json.load(open(datei, encoding="utf-8")) if os.path.exists(datei) else None

def saat_lesen(zeilen):
    """Die SAAT-Zeile des Moduls (jeder Gefecht-Start schreibt sie) als dict, sonst None."""
    m = re.search(r"SAAT " + " ".join(f + r"=(-?\d+)" for f in SAAT_FELDER), " ".join(zeilen))
    return dict(zip(SAAT_FELDER, map(int, m.groups()))) if m else None

def saat_merken(gelesen, datei=SAAT_DATEI):
    """Die erste Partie legt die Saat fest; die Karten-Saat liest der Start nicht mit - die Partie-Saat dient fuer beide."""
    saat = dict(gelesen, karte=gelesen["partie"])
    json.dump(saat, open(datei, "w", encoding="utf-8"), indent=1)
    return saat

LEERE_KI = False      # leere_ki=ja: Rotkaeppchen (Spieler 2) bekommt jede Runde alle Waren und Gold auf 0 (Modul leereKI)

def gefecht_starten(tempo):
    """Frisches Liga-Gefecht ab Tick 0 mit festem Tempo und fester Saat, ohne Pausen (Daniel 22:52-23:13). Wartet bei
    laufendem Spiel auf beide Lords und prueft Startplatz + Testbedingung. Gibt den Tick, ab dem beide Lords da sind.
    Tempo VOR dem Start (live_1: das Gefecht startete mit altem Tempo, erst bei Tick 3.250 kam unser erster Befehl)."""
    import selfaware.game.ucp.befehl as kanal
    from selfaware.tools.experiments.serie import zuruecksetzen       # Endbildschirm/laufende Partie -> Hauptmenue (bremse_1: "Menue 41" allein beendete die alte Partie nicht)
    schreib("Zuruecksetzen: %s" % zuruecksetzen())
    befehl({"tempo": tempo}, 1.0, bis="TEMPO")
    kanal.sende({"player": SP, "pause": False}, 0.5)
    saat = saat_laden()
    if EINS_GEGEN_EINS:
        for f_ in (BARRIERE_START, BARRIERE_BEREIT):
            if os.path.exists(f_):
                os.remove(f_)
    # 19.10. (1v1): zwei menschliche Plaetze, keine KI (gleicher Start fuer beide, logik.lua "menschen")
    zeilen = kanal.sende(dict(LIGA_GEFECHT, **({"saat": saat} if saat else {}),
                              **({"startpause": 1, "gegner": 0, "menschen": 1 + GEGNER_ZAHL} if EINS_GEGEN_EINS else {})),
                         4, bis="LaunchSkirmishGame zurueck")
    if EINS_GEGEN_EINS:
        ki_aus()
    gelesen = saat_lesen(zeilen)
    if saat:
        schreib("SAAT fest aus %s (Modul meldet %s)" % (os.path.basename(SAAT_DATEI), gelesen))
    elif gelesen:
        schreib("SAAT neu festgelegt: %s -> %s" % (saat_merken(gelesen), os.path.basename(SAAT_DATEI)))
    else:
        schreib("SAAT nicht gelesen: %s" % zeilen[-3:])
    befehl({"tempo": tempo}, 1.0, bis="TEMPO")
    t_lords = warte_bis(lambda: len(lords()) >= 1 + GEGNER_ZAHL, "alle %d Lords" % (1 + GEGNER_ZAHL))
    zustand = partie_pruefen()
    # Erst im laufenden Gefecht setzen: Im Hauptmenue hat eine frisch gestartete Instanz noch keinen AIV-Slot und der
    # Menue-Haken deutet leereKI sonst als Bauplanwechsel (Instanz 3, 08.10.: "Spieler 1 hat keinen AIV-Slot").
    # Der Zustand wird bei jedem neuen Gefecht ausdruecklich gesetzt oder geloescht, damit keine Messbedingung durchsickert.
    leer = [2] if LEERE_KI else False
    z = kanal.sende({"befehle": [{"player": SP, "id": kanal.neue_id(), "leereKI": leer}]}, 3.0, bis="LEERE KI")
    if not any("LEERE KI" in x for x in z):
        if LEERE_KI:
            raise SystemExit("LEERE KI nicht bestaetigt: %s" % z[-3:])
        # 11.10. (Nomade, Instanz 4): leereKI=False beantwortet das Modul mit der AIV-Slot-Meldung statt "LEERE KI" -
        # ohne gewuenschte leere KI ist das kein Grund zum Abbruch, nur eine Warnung
        schreib("WARNUNG LEERE KI aus nicht bestaetigt (kein Abbruch): %s" % z[-2:])
    schreib("LEERE KI: Spieler 2 ohne Waren und Gold (jede Runde)" if LEERE_KI else "LEERE KI: aus")
    eigener = [(x, y) for sp, x, y in lords() if sp == SP]
    if not eigener or max(abs(eigener[0][0] - BERGFRIED[0]), abs(eigener[0][1] - BERGFRIED[1])) > 8:
        raise SystemExit("STARTPLATZ FALSCH: unser Lord bei %s, Plan erwartet den Bergfried-Eingang %s" % (eigener, BERGFRIED))
    if GEGNER_ERWARTET:
        # Daniel 11.10. 15:00: "es sind eindeutig sultans starttruppen" - ich hatte den Gegner nicht geprueft.
        # Pruefung jetzt an den Start gekettet: falscher Gegner = harter Abbruch, kein Neuwuerfeln.
        import selfaware.tools.experiments.gegner_pruefen as gegner_pruefen
        _, Lg, _ = runde_lesen()
        fehler = gegner_pruefen.fruehpruefung(GEGNER_ERWARTET, Lg)
        if fehler:
            raise SystemExit("GEGNER FALSCH, nicht %s: %s" % (GEGNER_ERWARTET, "; ".join(fehler)))
        schreib("GEGNER geprueft: Lord-Staerke und Truppenarten passen zu %s" % GEGNER_ERWARTET)
    schreib("Partie laeuft seit Tick %d: Lords da, unser Lord bei %s, %s" % (t_lords, eigener[0], zustand))
    # 17.10. (Daniel 12:18 "war der Run mit 150 Gold Start?" - im Mitschnitt nicht belegt, erst ab Tick 914): Gold und
    # Startnahrung aller Spieler beim Start (PlayerData +0x50C Gold, +0x4D0 + Ware*4 Waren)
    try:
        spieler = sorted({l[0] for l in lords()} | {SP})
        schreib("STARTGUETER Tick %d: %s" % (tick(), "; ".join(
            "Spieler %d Gold %d" % (s, s32(peek(0x0115BDF8 + s * 0x39F4 + 0x50C)[0])) for s in spieler)))
    except Exception as ex:
        schreib("STARTGUETER nicht gelesen: %s" % ex)
    if EINS_GEGEN_EINS:
        t_lords = eins_gegen_eins_start()
        if MENSCH:
            # 19.10. 19:30 (Daniel: "ich will jetzt gegen die KI spielen"): Spieler 1 spielt der Mensch - dieser Lenker hat nur
            # das Gefecht gestartet und angeglichen; er gibt den Kanal frei und hoert auf, ohne Ende-Meldung und ohne Pause
            import selfaware.game.ucp.befehl as kanal_m
            schreib("MENSCH spielt Spieler 1 - Starter beendet bei Tick %d, die KI (Spieler 2) laeuft weiter" % tick())
            kanal_m.freigeben()
            os._exit(0)
    return t_lords


_ERSTER = {"nk": None, "wf": None, "vs": None, "zeit": 0.0}     # S167: Nahkampf-Rechnung, Vorstoss und Wegfuehrung der Eroeffnung, bis der Raid sie uebernimmt


def erster_angriff(wann):
    """S166/S167 (Daniel 15.11.2026 02:09 "start ab takt 1, besseres raiden direkt angreifen"). S166 lief einmal bei Takt 149 - da gab
    es noch keinen eigenen Nahkaempfer: die Starttruppe kommt bei Takt 202 und 403 (Partie 32: "0 Nahkaempfer"; Lagebild Takt 673 und
    1120: die 7 Speertraeger 330-336 stehen am Bergfried, erst ab Takt 1357 unterwegs). Jetzt nach jedem Schritt der Eroeffnung: jeder
    eigene Nahkaempfer kommt dazu und bekommt sein Ziel aus derselben Rechnung wie der Raid (NahkampfRaid: Wert je Takt ueber den sicheren
    Weg, nie Lager oder Steinhaufen), Befehle ueber Wegfuehrung und Kern (Wegpunktkette: kein Halt an den Ecken). Der Raid uebernimmt
    Ziele und Kern in Phase 2 (erster_angriff_uebergeben), damit niemand das Ziel wechselt, nur weil der Raid neu rechnet."""
    if not RAIDS:          # dieselbe Bedingung wie fuer den Raid in Phase 2
        return
    from selfaware.baukasten import raid as RB_s
    from selfaware.micro.tasks import nahkampf as NK_s
    from selfaware.micro.wegfuehrung import Wegfuehrung

    t0 = time.time()
    try:
        _st, L, G = runde_lesen()
    except Exception as ex:
        schreib("ERSTER ANGRIFF %s: kein Lagebild (%r) - der Raid uebernimmt in seiner ersten Runde" % (wann, ex))
        return
    if _ERSTER["nk"] is None:
        wf = Wegfuehrung(SP, list(_KARTE) or None, trotz_gefahr=RB_s.TROTZ_GEFAHR)
        nk = STECK.klasse("nahkampfraid")(SP, list(_KARTE) or None)
        nk.weg, nk.bekannt = wf, {}
        _ERSTER.update(nk=nk, wf=wf)
    nk, wf = _ERSTER["nk"], _ERSTER["wf"]
    # Daniel 16.11.2026 23:11 ("die bogenschuetzen kommen erst VIEL spaeter statt direkt am anfang wie es schon die speertraeger machen"):
    # Probe 23/24 - der erste Laufbefehl der Schuetzen kam erst am Ende der ersten Runde von Phase 2 (Takt 1.572; die Runde dauerte 642 Takte),
    # die Speertraeger liefen ab der Eroeffnung. Jetzt fuehrt derselbe Vorstoss sie schon hier, ueber dieselbe Wegfuehrung wie die Nahkaempfer
    vs = _ERSTER.get("vs")
    if VORSTOSS and vs is None:
        vs = STECK.klasse("vorstoss")(SP, BERGFRIED, bis=VORSTOSS_BIS)
        vs.weg = wf
        _ERSTER["vs"] = vs
    if wf.kern is None:
        raid_kern(wf, 1, [])
    gruppe_pruefen(wf.kern, L, G, (wf,))
    neu = sorted({n for n, e in L.items() if e.get("besitzer") == SP and e["typ"] in NK_s.KANN and e["typ"] not in NK_s.KERN_GRUPPE
                  and e.get("leben", 1) > 0} - nk.mitglieder)
    nk.mitglieder |= set(neu)
    schuetzen = vs.anspruch(_st["t"], L) if vs is not None else set()
    if not nk.mitglieder and not schuetzen:
        schreib("ERSTER ANGRIFF %s bei Takt %s: noch kein eigener Nahkaempfer und kein Schuetze (die Starttruppe kommt spaeter)" % (wann, tick()))
        return
    try:
        aus_v = vs.schritt(_st["t"], L, G, befehl) if vs is not None else []
        if nk.mitglieder:
            nk.schritt(L, G, befehl)
        wf.schritt(L, G, befehl)
    except Exception as ex:
        schreib("ERSTER ANGRIFF %s FEHLER %r - der Raid uebernimmt in seiner ersten Runde" % (wann, ex))
        return
    _ERSTER["zeit"] += time.time() - t0
    if aus_v or (vs is not None and schuetzen and vs.runde == 1):
        schreib("ERSTER ANGRIFF %s bei Takt %s: Vorstoss mit %d Schuetzen %s%s" % (
            wann, tick(), len(vs.mitglieder), sorted(vs.mitglieder), (" - " + "; ".join(aus_v)) if aus_v else ""))
    if neu:
        schreib("ERSTER ANGRIFF %s bei Takt %s: %d neue Nahkaempfer %s, Ziele %s, Kern %s (%.2f s)" % (
            wann, tick(), len(neu), neu, {n: nk.ziel.get(n) for n in neu}, "ja" if wf.kern is not None else "nein", time.time() - t0))


_GRUPPEN = {}  # Kern 63: je Einheitenart {"ziel", "gemeldet", "ring", "version"}


def gruppe_pruefen(k, L, G, wegfuehrungen=()):
    """Kern 63: jede Art aus raid.GRUPPE_ARTEN als eigene Gruppe (Daniel 18.11.2026 19:21 "Ja, so bauen")."""
    from selfaware.baukasten import raid as RB_a

    for art in RB_a.GRUPPE_ARTEN:
        _gruppe_pruefen_art(k, L, G, wegfuehrungen, art)


def _gruppe_pruefen_art(k, L, G, wegfuehrungen, art):
    """Plan_Gruppenangriff.md (Daniel 17.11.2026 21:05 "Ja, in den Kern"): sobald der Kern mindestens raid.GRUPPE_AB meldet (die Probe laedt
    ihn erst nach dem Start), die Gruppe der Speertraeger setzen - der Kern plant und fuehrt sie dann jeden Takt. Erst wenn der Kern den
    Ring-Eintrag ANGENOMMEN hat (Ergebnis 1), laesst der Raid die Speertraeger los (nahkampf.KERN_GRUPPE) und die Wegfuehrung vergisst ihre
    Auftraege; lehnt er ab, kommt der Eintrag beim naechsten Aufruf neu (Probe 44: Kern 43 lehnte die Werte ab, der Lenker liess trotzdem
    los, niemand fuehrte die Speertraeger). Die Version wird jedes Mal frisch gelesen (Probe 42: Kern 42 lief erst ab Takt 422)."""
    if k is None:
        return
    _GRUPPE = _GRUPPEN.setdefault(art, {"ziel": None, "gemeldet": False, "ring": None, "version": None})
    if _GRUPPE["ziel"] is not None:
        # Probe 46/47: das Probe-Skript laedt einen neuen Kern erst nach dem Start - der neue Kern hat keine Gruppe; dann neu senden
        try:
            w_v = k.leitung.lesen()
            v_jetzt = getattr(w_v, "kern", 0) if w_v else 0
        except Exception:
            return
        if v_jetzt == _GRUPPE["version"]:
            return
        schreib("GRUPPE: Kern-Version %s statt %s - der neue Kern hat keine Gruppe, sende neu" % (v_jetzt, _GRUPPE["version"]))
        _GRUPPE["ziel"] = None
    from selfaware.baukasten import raid as RB_g
    from selfaware.execution import kernweg as KW_g
    from selfaware.game.ucp.befehl import SPIEL
    from selfaware.micro.tasks import nahkampf as NK_g

    if _GRUPPE["ring"] is not None:
        ziel, ring = _GRUPPE["ring"]
        try:
            erg = k.leitung.ergebnis(ring)
        except Exception as ex_e:
            erg = "nicht lesbar %r" % (ex_e,)
        if erg is None:
            return  # der Kern hat den Eintrag noch nicht gelesen
        if erg != 1:
            schreib("GRUPPE: der Kern lehnte die Gruppe ab (Ergebnis %s) - neuer Versuch beim naechsten Aufruf" % (erg,))
            _GRUPPE["ring"] = None
            return
        try:
            w_v = k.leitung.lesen()
            v_jetzt = getattr(w_v, "kern", 0) if w_v else 0
        except Exception:
            v_jetzt = None
        # Lauf Rotkaeppchen Kern 103 (18.11.2026 23:53, Daniel "die einheiten stehen einfach nur da"): Kern 102 nahm die Gruppe der Art 24 bei
        # Takt 425 an, gleich danach lud die Probe Kern 103 - gespeichert wurde die Version 103, also sendete niemand neu, und die Speertraeger
        # standen bis Takt 16812. Angenommen gilt nur, wenn noch der Kern laeuft, an den gesendet wurde
        if v_jetzt != _GRUPPE.get("v_send"):
            schreib("GRUPPE: angenommen von Kern %s, jetzt laeuft Kern %s - der neue Kern hat keine Gruppe, sende neu" % (
                _GRUPPE.get("v_send"), v_jetzt))
            _GRUPPE["ring"] = None
            return
        _GRUPPE["ziel"], _GRUPPE["ring"] = ziel, None
        _GRUPPE["version"] = v_jetzt
        NK_g.KERN_GRUPPE.add(art)
        NK_g.KERN_GRUPPE.update(RB_g.GRUPPE_MIT.get(art, ()))  # Kern 79: die mitlaufenden Arten fuehrt ebenfalls der Kern
        los = []
        for wf_g in wegfuehrungen:
            for n in [n for n in list(getattr(wf_g, "auftraege", {})) if L.get(n, {}).get("typ") == art]:
                wf_g.loslassen(n)
                los.append(n)
        schreib("GRUPPE angenommen bei Takt %s: der Kern fuehrt alle Einheiten der Art %d, Hauptziel Kornspeicher %d; Wegfuehrung liess %s los" % (
            tick(), art, ziel, sorted(set(los))))
        return
    try:
        w = k.leitung.lesen()
        version = getattr(w, "kern", 0) if w else 0
        gesetzt = RB_g.gruppe_setzen(k.leitung, version, G, SP, BERGFRIED,
                                     os.path.join(SPIEL, "ucp", "villagestudio", "gruppe_werte_%d.txt" % art), KW_g.GRUPPE, typ=art)
    except Exception as ex_g:
        schreib("GRUPPE nicht gesetzt: %r" % (ex_g,))
        return
    if gesetzt is None:
        if not _GRUPPE["gemeldet"]:
            schreib("GRUPPE: noch nicht gesetzt (Kern-Version %s, Gruppe ab %d; feindlicher Kornspeicher %s)" % (
                version, RB_g.GRUPPE_AB, RB_g.kornspeicher_ziel(G, SP, BERGFRIED)))
            _GRUPPE["gemeldet"] = True
        return
    _GRUPPE["ring"] = gesetzt
    _GRUPPE["v_send"] = version
    schreib("GRUPPE gesendet bei Takt %s an Kern %s (Hauptziel Kornspeicher %d, Ring %d) - der Raid fuehrt weiter, bis der Kern annimmt" % (
        tick(), version, gesetzt[0], gesetzt[1]))
    # Probe 49: der Kern nahm die Gruppe im selben Takt an (Kern-Protokoll "gesetzt" bei Takt 646, Lenker "gesendet" bei Takt 646), der
    # Lenker las das Ergebnis erst in seiner naechsten Runde (Takt 804) - dazwischen stritten Raid und Gruppe um die Speertraeger. Darum hier
    # gleich auf das Ergebnis warten: der Kern liest den Ring jeden Takt (gemessen 5,3 ms je Takt); hoechstens so lange, bis der Spieltakt
    # weiterlaeuft und das Ergebnis da ist, sonst wie bisher in der naechsten Runde
    t_vor = tick()
    for _ in range(40):
        time.sleep(0.05)
        if k.leitung.ergebnis(gesetzt[1]) is not None or (tick() or 0) > (t_vor or 0) + 2:
            break
    gruppe_pruefen(k, L, G, wegfuehrungen)


def erster_angriff_uebergeben(raid_e, wegf):
    """S167: Phase 2 beginnt - der Raid uebernimmt die Ziele der Eroeffnung und ihren Kern (derselbe Auftraggeber, dieselbe Buchfuehrung)."""
    nk = _ERSTER["nk"]
    if nk is None or raid_e is None:
        return
    for n, z in nk.ziel.items():
        raid_e.nahkampf.ziel.setdefault(n, z)
    if _ERSTER.get("vs") is not None and getattr(raid_e, "vorstoss", None) is not None:
        # Daniel 23:11: derselbe Vorstoss fuehrt weiter (Mitglieder, Ziel, Vorrueck-Stelle) - die Wegfuehrung des Raids setzt RaidEinsatz.schritt
        raid_e.vorstoss = _ERSTER["vs"]
    if wegf is not None and wegf.kern is None and _ERSTER["wf"].kern is not None:
        wegf.kern = _ERSTER["wf"].kern
        wegf.kern.beobachter = KETTE
    schreib("ERSTER ANGRIFF uebergeben: %d Ziele an den Raid, Kern %s, Rechenzeit der Eroeffnung %.2f s" % (
        len(nk.ziel), "ja" if wegf is not None and wegf.kern is not None else "nein", _ERSTER["zeit"]))


def ki_aus():
    """19.10. (1v1): sobald das Gefecht steht (startpause 1), die KI aller Gegner-Plaetze aus - gemessen: currentAIArray[sp] = 0
    und Mensch-Eintrag 1 -> der Platz baut nichts mehr, die Partie laeuft weiter; PlayerData.aiType = 0 dazu."""
    t0 = time.time()
    while time.time() - t0 < 20 and tick() < 1:
        time.sleep(0.05)
    befehl({"pause": True}, 0.5)
    for sp in range(2, 2 + GEGNER_ZAHL):
        for adr, wert in ((0x0191DE7C + sp * 4, 0), (0x0115BDF8 + sp * 0x39F4 + 0x2300, 0), (0x0191DE10 + sp * 4, 1)):
            befehl({"poke": adr, "wert": wert}, 1.0, bis="POKE")
    schreib("1v1: KI der Plaetze %s bei Tick %d aus (currentAIArray, aiType, Mensch-Eintrag)" % (
        list(range(2, 2 + GEGNER_ZAHL)), tick()))
    befehl({"pause": False}, 0.5)


def angleichen():
    """19.10. (1v1, Daniel: gleiche Waren, gleiches Gold, gleiche Starttruppen): Waren und Gold der anderen Spieler = Spieler 1
    (gemessen: der Nomaden-Platz bekam 150 Start-Gold, Spieler 1 0); Truppen je Art auf den groesseren Bestand ergaenzt
    (gemessen: Spieler 1 5 Bogen, Spieler 2 8 Armbrust - Wegnehmen geht nicht: Leben 0 toetet nicht), neben dem Lord."""
    def vorrat_von(sp):
        z = " ".join(befehl({"vorrat": sp}, 1.0, bis="VORRAT"))
        teil = z.split("VORRAT")[-1].split("QUITTUNG")[0]
        return {k: int(v) for k, v in re.findall(r"(\w+)=(-?\d+)", teil) if k in WARE_NR}
    alle = list(range(1, 2 + GEGNER_ZAHL))
    v1 = vorrat_von(1)
    for sp in alle[1:]:
        v = vorrat_von(sp)
        for name, m in v1.items():
            if v.get(name) != m:
                befehl({"player": sp, "ware": {"typ": WARE_NR[name], "menge": m}}, 1.0, bis="WARE")
    _, L_, _ = runde_lesen()      # (Status, Lagebild, Gebaeude)
    zahl = {sp: {} for sp in alle}
    for e in L_.values():
        if e["besitzer"] in zahl and e["typ"] in TRUPPEN_ARTEN:
            zahl[e["besitzer"]][e["typ"]] = zahl[e["besitzer"]].get(e["typ"], 0) + 1
    lords_ = {sp: (x, y) for sp, x, y in lords()}
    gesetzt = []
    for typ in sorted({t_ for z_ in zahl.values() for t_ in z_}):
        ziel = max(z_.get(typ, 0) for z_ in zahl.values())
        for sp in alle:
            fehlt = ziel - zahl[sp].get(typ, 0)
            if fehlt > 0 and sp in lords_:
                x, y = lords_[sp]
                befehl({"setzeEinheit": {"spieler": sp, "typ": typ, "x": x + 2, "y": y + 2, "anzahl": fehlt}}, 1.0, bis="SETZE EINHEIT")
                gesetzt.append("Spieler %d +%d Typ %d" % (sp, fehlt, typ))
    nachher = {sp: vorrat_von(sp) for sp in alle}
    schreib("1v1 ANGEGLICHEN bei Tick %d: Waren %s; Truppen vorher %s, ergaenzt %s" % (
        tick(), "; ".join("Spieler %d %s" % (sp, {k: v for k, v in nachher[sp].items() if v}) for sp in alle),
        {sp: z_ for sp, z_ in zahl.items()}, gesetzt or "nichts"))


def eins_gegen_eins_start():
    """19.10. (1v1): bis ANGLEICH_TICK laufen lassen, pausieren, angleichen, Startsignal fuer den Lenker von Spieler 2 und
    pausiert warten, bis er bereit ist (hoechstens 10 Minuten) - dann laufen beide gleichzeitig los."""
    import json as _j
    import selfaware.game.ucp.befehl as kanal
    warte_bis(lambda: tick() >= ANGLEICH_TICK, "Tick %d (Startwaren vollstaendig)" % ANGLEICH_TICK, 300)
    befehl({"pause": True}, 0.5)
    angleichen()
    _j.dump({"pid": os.getpid(), "tick": tick(), "zeit": time.time()}, open(BARRIERE_START, "w"))
    schreib("1v1: Startsignal bei Tick %d - warte pausiert auf den Lenker von Spieler 2 (%s)" % (tick(), BARRIERE_BEREIT))
    t0 = time.time()
    while not signal_da(BARRIERE_BEREIT):
        if time.time() - t0 > 600:
            raise SystemExit("1v1: Lenker von Spieler 2 nach 10 Minuten nicht bereit")
        m_p = ENDE.partner()
        if m_p:
            raise SystemExit("1v1: der Lenker von Spieler %s hat vor dem Start aufgehoert (%s: %s)" % (m_p["sp"], m_p["art"], m_p["grund"]))
        kanal.belege()
        time.sleep(0.5)
    befehl({"pause": False}, 0.5)
    t = tick()
    schreib("1v1: Spieler 2 bereit - beide laufen los bei Tick %d" % t)
    global START_FERTIG
    START_FERTIG = True
    return t


def anhaengen():
    """19.10. (1v1, Lenker von Spieler 2): an die laufende Partie anhaengen statt ein Gefecht zu starten - warten auf das
    Startsignal des Lenkers von Spieler 1 (nach dem Angleichen), pruefen, Bereitschaft melden, warten bis das Spiel laeuft."""
    import json as _j
    schreib("1v1: Spieler %d wartet auf das Startsignal (%s)" % (SP, BARRIERE_START))
    t0 = time.time()
    while not signal_da(BARRIERE_START):
        if time.time() - t0 > 900:
            raise SystemExit("1v1: kein Startsignal nach 15 Minuten")
        m_p = ENDE.partner()
        if m_p:
            raise SystemExit("1v1: der Lenker von Spieler %s hat vor dem Start aufgehoert (%s: %s)" % (m_p["sp"], m_p["art"], m_p["grund"]))
        time.sleep(0.5)
    signal = _j.load(open(BARRIERE_START))
    zustand = partie_pruefen()
    eigener = [(x, y) for sp, x, y in lords() if sp == SP]
    if not eigener or max(abs(eigener[0][0] - BERGFRIED[0]), abs(eigener[0][1] - BERGFRIED[1])) > 8:
        raise SystemExit("STARTPLATZ FALSCH: Lord von Spieler %d bei %s, Plan erwartet den Bergfried-Eingang %s" % (SP, eigener, BERGFRIED))
    _j.dump({"pid": os.getpid(), "tick": tick(), "zeit": time.time()}, open(BARRIERE_BEREIT, "w"))
    schreib("1v1: Spieler %d angehaengt (Startsignal %s), Lord bei %s, %s - bereit" % (SP, signal, eigener[0], zustand))
    t1 = tick()
    if warte_bis(lambda: tick() > t1, "Spiel laeuft wieder (Spieler 1 gibt frei)", 30, pflicht=False) is None:
        # 19.10. (1v1-Probe 2): Spieler 1 laeuft schon (Neustart von Spieler 2 nach einem Absturz, der das Spiel anhielt)
        schreib("1v1: Spiel steht weiter - Spieler %d setzt es selbst fort" % SP)
        befehl({"pause": False}, 0.5)
        warte_bis(lambda: tick() > t1, "Spiel laeuft wieder", 60)
    global START_FERTIG
    START_FERTIG = True
    return tick()

LAGER_MAX = 4  # Daniel 15.11.2026 22:29: "nie mehr als 4 Vorratslager" - Ueberschuss wird Gold fuer Einheiten
TEILE_JE_LAGER = 4  # gemessen 15.11. (Partie 22:22): jedes 'BAU BESTAETIGT Lagerplatz' brachte 4 Teile Typ 10, 4->8->12->16
LAGER_TEILE_MAX = LAGER_MAX * TEILE_JE_LAGER  # gezaehlt wird in Teilen (Gebaeudeliste), Daniel zaehlt Vorratslager
UEBERNOMMEN_BEI = None  # Takt, bei dem die KI unseres Lobby-Platzes aus ging


def uebernehmen_start():
    """19.10. 20:05 (Daniel: "wenn ich die KI in der Lobby haette und selbst das Spiel starten kann"; Platzhalter Ratte):
    das Gefecht hat der Mensch gestartet - die eingebaute KI unseres Platzes aus (dieselben drei Stellen wie ki_aus im 1v1:
    currentAIArray, PlayerData.aiType, Mensch-Eintrag), ohne Pause, dann spielt der Lenker diesen Platz."""
    global UEBERNOMMEN_BEI
    if UEBERNOMMEN_BEI is not None:  # schon beim Start uebernommen (Daniel 15.11.2026 21:49 "es muss sofort samurai uebernehmen")
        return UEBERNOMMEN_BEI
    # 20:22: Mensch-Eintrag ZUERST (gemessen: KI-Feld zuerst auf 0 beendet die Partie nach 3 Takten - samurai_wache.ki_aus)
    for adr, wert in ((0x0191DE10 + SP * 4, 1), (0x0115BDF8 + SP * 0x39F4 + 0x2300, 0), (0x0191DE7C + SP * 4, 0)):
        befehl({"poke": adr, "wert": wert}, 1.0, bis="POKE")
    UEBERNOMMEN_BEI = tick()
    schreib("UEBERNEHMEN: KI von Spieler %d bei Tick %d aus - SamurAI spielt" % (SP, UEBERNOMMEN_BEI))
    global START_FERTIG
    START_FERTIG = True
    return UEBERNOMMEN_BEI

def freier_platz(typ, mitte, r, frei_von=()):
    """Erster freier Bauplatz laut Platzsuche des Spiels, der keines der Rechtecke in frei_von [(Ort, Groesse)]
    ueberdeckt (SAI 11.10.: Markt/Posten waren fest (145,269)/(145,274) - auf jeder anderen Karte ein beliebiger Ort)."""
    g = NACH_TYP[typ]
    z = " ".join(befehl({"platzsuche": {"spieler": SP, "mapper": g["mapper"], "groesse": g["b"], "x": mitte[0], "y": mitte[1],
                                        "r": r, "max": 12}}, 1.0, bis="PLATZSUCHE"))
    for x, y in [tuple(map(int, q)) for q in re.findall(r"\((\d+),(\d+)\)", z.split("geprueft:")[-1])]:
        if all(x + g["b"] <= o[0] or o[0] + b2 <= x or y + g["b"] <= o[1] or o[1] + b2 <= y for o, b2 in frei_von):
            return (x, y)
    return None

def phase1(plan, tempo, mit_posten=True):
    """Neue Partie ab Tick 0 (Daniel 05.10. 22:52: "warum laesst du der KI so einen Vorlauf? starte das Spiel bei Tick 0",
    "Neustart komplett"; 22:54: "ohne komische Pausen, ein Spiel, das live mit gleicher Geschwindigkeit laeuft").
    Vorher: jede Partie lud den Startstand "M19 Liga Start Grumpy T600" - Rotkaeppchen hatte 600 Ticks Vorsprung, dazu
    Tick-Pausen in der Eroeffnung und ein Speichern. Jetzt: gefecht_starten(), dann die Eroeffnung bei laufendem Spiel."""
    schreib("== Phase 1: neue Partie ab Tick 0, Tempo %d durchgehend, ohne Pausen (Plan %s)" % (tempo, os.path.basename(plan["_datei"])))
    # 17.11.2026 (Befehlsbuch, Probe 32): schon die Eroeffnung gibt Befehle (Starttruppe, Vorstoss) - das Buch beginnt hier und zieht in
    # Phase 2 neben das Lageprotokoll; die Startstelle im Kern-Protokoll bleibt die von hier
    try:
        from selfaware.game.ucp.befehl import SPIEL as _SPIEL_B1
        from selfaware.telemetry import befehlsbuch as _BB1
        _kern_log1 = os.path.join(_SPIEL_B1, "ucp", "villagestudio", "samurai_kern.log")
        _BB1.open_book(os.path.join(D, "befehle_%s_vorlauf%s.jsonl" % (time.strftime("%Y%m%d_%H%M%S"), LAUF_ENDUNG)), kern_log=_kern_log1,
                       kern_ab=os.path.getsize(_kern_log1) if os.path.exists(_kern_log1) else None, spieler=SP, ab="phase1",
                       # 17.11.2026 (Kern 40, Daniel 18:05 "Ja, bauen"): Spur aller Einheiten je Takt, ab dieser Stelle
                       spur_log=os.path.join(_SPIEL_B1, "ucp", "villagestudio", "samurai_spur.log"),
                       spur_ab=os.path.getsize(os.path.join(_SPIEL_B1, "ucp", "villagestudio", "samurai_spur.log"))
                       if os.path.exists(os.path.join(_SPIEL_B1, "ucp", "villagestudio", "samurai_spur.log")) else 0)
    except Exception as ex_bb1:
        schreib("Befehlsbuch in der Eroeffnung NICHT offen: %r" % (ex_bb1,))
    # 11.10. (Nomade, Instanz 4): manche Starts ohne Gegner-Lord (Burgvariante) oder auf dem anderen Startplatz - dann
    # neu wuerfeln statt den Lauf zu verlieren; andere Fehler bleiben harte Abbrueche
    for versuch in range(1, 6):
        if UEBERNEHMEN:
            uebernehmen_start()
            break
        if ANHAENGEN:
            anhaengen()
            break
        try:
            gefecht_starten(tempo)
            erster_angriff("beim Start")
            break
        except SystemExit as e:
            if versuch == 5 or not any(s in str(e) for s in ("beide Lords", "STARTPLATZ FALSCH")):
                raise
            schreib("NEUSTART Gefecht (Versuch %d): %s" % (versuch, e))
    from selfaware.game.ucp.bauen import baue_viele
    # Daniel 22:59: "immer noch zu langsam, und dann ploeppt er ploetzlich seine Wirtschaft hin". Gemessen live_2: Markt
    # erst 200 Ticks nach dem Kornspeicher (Platzsuche), Posten + Assassine erst bei 976, die Wirtschaft (21 Bauten) auf
    # einen Schlag bei 2.504 - jede Abfrage wartete fest 1 s (= 40 Ticks bei Tempo 40), dazu Kontrolle je Gebaeudeart.
    # Jetzt: ALLES, was nur Holz kostet, in EINEM Befehl gleich beim Start (Kornspeicher, Markt, Holzfaeller, Steinbruch,
    # Ochsenjoch, Huetten) an festen Plaetzen; sobald das Essen da ist verkaufen, Posten, Assassine; dann die Apfelplantagen
    # (die kosten Gold). Kontrolle einmal, waehrend wir sowieso aufs Essen warten.
    if plan.get("karte", "Liga_Grumpy Neighbors") != "Liga_Grumpy Neighbors":
        global MARKT, POSTEN
        MARKT = freier_platz(26, BERGFRIED, 25)
        POSTEN = freier_platz(8, BERGFRIED, 25, frei_von=[(MARKT, NACH_TYP[26]["b"])] if MARKT else ())
        schreib("Markt und Posten fuer %s live gesucht: Markt %s, Posten %s" % (plan["karte"], MARKT, POSTEN))
    A, B = apfel_gruppen(plan["aepfel"])
    if V14 and HOLZ_SPAM:
        # E3 (Daniel 22:57: "als Spieler erstmal alle Baeume vollspammen im Umkreis vom Vorratslager"): das Startholz zuerst in
        # Holzfaeller - Steinbrueche/Joche erst, wenn HOLZ_SPAM Holzfaeller stehen (Phase 2)
        holz_bauten = [(19, tuple(plan["kornspeicher"])), (26, MARKT)] + [(3, tuple(p)) for p in v16_holzfaeller(plan)]
    elif V14:
        # Daniel 22:05: "zwei Steinbrueche direkt neben dem Vorratslager, sofort gebaut, wenn die Ressourcen da sind" -
        # vor den Holzfaellern (die Reihenfolge entscheidet, was beim ersten Holz (30 bei Tick 120) noch geht)
        holz_bauten = [(19, tuple(plan["kornspeicher"])), (26, MARKT)] + [(20, q) for q in V14["brueche"]] + \
                      ([] if JOCH_NACH_STEIN else [(4, j) for j in V14["joche"]]) + \
                      [(3, tuple(p)) for p in (v16_holzfaeller(plan) if HF_VORAB is None else v16_holzfaeller(plan)[:HF_VORAB])]
    else:
        # 12.10. 01:44 (Daniel: "das Timing vom Vorratslager stimmt ueberhaupt nicht und hunderte an Gold werden verschenkt";
        # 1012i: Lager erst bei Tick 3.801-4.605 verlegt, altes abgerissen, Holz billig verkauft, Holzfaeller standen mit 18
        # Holz): das geplante Lager am Wald ZUERST, gleich in der Eroeffnung; das Startlager bleibt stehen (kein Abriss)
        # 01:49: ein neues Lager geht nur angrenzend an ein bestehendes (abgeleitet: Platzkarte "lager_keins" wurde nach dem
        # Abriss vermessen; (78,256) "kein Platz im Umkreis 10", solange das Startlager steht) - darum den Lagerplatz (5x5 + 1)
        # fuer den fruehen Umzug FREI halten, kein Holzfaeller darauf
        lp_ = tuple(plan["lager"])
        # B-125 (19.10., Partie 20261019_2240): der Steinbruch stand HINTER 14 Holzfaellern und bekam kein Startholz mehr ("nicht
        # gebaut"), danach versuchte es niemand mehr - die ganze Partie kein Stein. Daniels Siegerweg (L147): 8 Holzfaeller und
        # 2 Steinbrueche bei Tick 639. Jetzt Steinbruch + Joch direkt nach Kornspeicher und Markt, die Holzfaeller danach
        stein_ = [(20, tuple(plan["stein"]["steinbruch"])), (4, tuple(plan["stein"]["ochsen"]))] if plan.get("stein") else []
        holz_bauten = [(19, tuple(plan["kornspeicher"])), (26, MARKT)] + stein_ + [
                      (3, tuple(p)) for p in plan["holzfaeller"] if not (lp_[0] - 3 <= p[0] <= lp_[0] + 6 and lp_[1] - 3 <= p[1] <= lp_[1] + 6)]
    holz_bauten += [(1, tuple(p)) for p in plan["huetten"]]
    # 19.10. (Kartenwechsel, Pruefung der festen Kartenannahmen): findet freier_platz keinen Markt, stand hier (26, None) -
    # TypeError beim Entpacken; dann ohne festen Platz und gleich danach live suchen
    holz_bauten = [(t_, p_) for t_, p_ in holz_bauten if p_ is not None]
    t_bau = tick()
    g1, f1 = baue_viele([(typ, x, y) for typ, (x, y) in holz_bauten], SP, live=True)
    schreib("ERSTE BAUBEFEHLE bei Tick %d: %d von %d Holz-Bauten stehen bei Tick %d (Kornspeicher, Markt, Holzfaeller, "
            "Steinbruch, Ochsenjoch, Huetten); nicht gebaut: %s" % (t_bau, len(g1), len(holz_bauten), tick(),
            [(NACH_TYP[t]["name"], x, y) for t, x, y in f1] or "keine"))
    erster_angriff("nach den ersten Baubefehlen")       # S167: die erste Welle der Starttruppe (Takt 202) ist da
    if MARKT is None or any(t == 26 for t, _, _ in f1):   # Markt-Platz belegt (z. B. Einheit drauf) oder keiner: Platz suchen
        schreib("Markt am festen Platz nicht moeglich - gesucht: %s" % (baue_schnell(26, BERGFRIED[0], BERGFRIED[1], 25),))
    rest = [r for r in f1 if r[0] != 26]
    # live_3: sofort beim ersten Essen verkauft - es kommt nach und nach an, verkauft wurde 1 Los Kaese (30 Gold), dann
    # Abbruch "Gold aus dem Verkauf". Jetzt: warten, bis alle 4 Sorten da sind; reicht das Gold nicht, nochmal verkaufen.
    # S172 (Partie 34, 15.11.2026: ZEIT UM nach 90 s): auf einem KI-Platz aus der Lobby (uebernehmen=ja) gibt es keine vier Sorten
    # Startnahrung (gemessen: Holz 127, Gold 85, Weizen 2) - dort nimmt die Eroeffnung, was auf dem Platz liegt, und wartet nicht
    t_essen = tick() if UEBERNEHMEN else warte_bis(lambda: all(vorrat(SP).get(k, 0) > 0 for k in NAHRUNG_PREIS), "alle 4 Sorten Start-Nahrung")
    lose = {}
    for versuch in range(3):
        vk = vorrat(SP)
        for w, k in nahrung_auf_kante({k: vk.get(k, 0) for k in NAHRUNG_PREIS}, 15).items():
            lose[w] = lose.get(w, 0) + k
        # ohne Posten (Streitkolben) reicht Gold fuer die 3 A-Plantagen (3 x 15) - Daniel 21:48 "warum wartet er am Anfang?":
        # v9 wartete bis Tick ~708 auf 190 Gold (Posten + Assassine), A erst danach -> gut 500 Ticks verloren
        if warte_bis(lambda: vorrat(SP)["gold"] >= (190 if mit_posten else 45), "Gold fuer Posten + Assassine" if mit_posten
                     else "Gold fuer die A-Plantagen", 5, pflicht=False):
            break
    schreib("VERKAUFT bis Tick %d: %s Lose, Gold %d" % (tick(), lose, vorrat(SP)["gold"]))
    # Daniel 23:41: "Seasoning am Anfang ist eine gute Investition, da Nahrung fuer Beliebtheit und Verkauf unersetzlich
    # ist". gewinn_3: A-Plantagen erst nach Posten + Assassine versucht (Tick 783, Gold 5 - alle gescheitert), erste A bei
    # 1.315, letzte nach 3.865; ohne eigenes Essen fiel die Beliebtheit 98 -> 58. Jetzt: Posten und A-Plantagen in EINEM
    # Befehl, sobald das Verkaufsgold da ist (Posten zuerst in der Liste, 120 + 3 x 15 von ~195 Gold).
    gp, fp = baue_viele(([(8, POSTEN[0], POSTEN[1])] if mit_posten and POSTEN else []) + [(32, x, y) for (x, y) in A], SP, live=True)
    posten = (POSTEN if POSTEN and any(r[0] == 8 for r in gp) else baue_schnell(8, BERGFRIED[0], BERGFRIED[1], 25)) if mit_posten else None
    schreib("SEASONING FRUEH: %d von %d A-Plantagen mit dem Posten bei Tick %d, Gold jetzt %d" % (
        sum(1 for r in gp if r[0] == 32), len(A), tick(), vorrat(SP)["gold"]))
    if mit_posten:
        warte_bis(lambda: gebaeude_von(SP, 8), "Soeldnerposten", 20, pflicht=not UEBERNEHMEN)   # S172: KI-Platz - ohne Posten weiter
    geworben = 0
    nr_posten = [n for n, _, _ in gebaeude_von(SP, 8)]
    while BESTELLUNG.darf("raid") and nr_posten and vorrat(SP)["gold"] >= 70 and s32(peek(PD + 136)[0]) >= 1:
        vorher = vorrat(SP)["gold"]
        antwort = befehl({"werbe": {"typ": 73, "gebaeude": nr_posten[0]}}, 1.0, bis="WERBE")
        if any("OBERGRENZE" in z for z in antwort):    # B-182: Grenze erreicht - kein Gold wird abgebucht, also nicht warten
            schreib(antwort[-1])
            break
        geworben += 1
        warte_bis(lambda: vorrat(SP)["gold"] < vorher, "Gold fuer den Assassinen abgebucht", 10)
    v0 = vorrat(SP)
    schreib("RAID ZUERST: Nahrung da bei Tick %d, %s verkauft (Lose zu 5); Soeldnerposten %s; %d Assassinen angeworben "
            "(freie Leute am Feuer jetzt %d) -> Gold %d, Nahrung uebrig %s, Tick %d" % (t_essen, lose, posten, geworben,
            s32(peek(PD + 136)[0]), v0["gold"], {k: v0.get(k, 0) for k in NAHRUNG_PREIS if v0.get(k, 0)}, tick()))
    erster_angriff("nach dem Werben")                   # S167: die zweite Welle (Takt 403)
    # Apfelplantagen (Gold) und was beim ersten Befehl nicht ging - einmal nachholen; den Rest setzen Planer/Wirtschaft
    if V14:
        # erst die A-Plantagen (Seasoning), dann Steinbrueche/Joche, dann der Rest - in der Reihenfolge von holz_bauten
        nach = [r for r in fp if r[0] == 32] + sorted(rest, key=lambda r: [t for t, _ in holz_bauten].index(r[0]))
    else:
        nach = rest + [r for r in fp if r[0] == 32]
    g2, f2 = baue_viele(nach, SP, live=True) if nach else ([], [])
    if not V14:
        # Steinbruch/Ochsenjoch am festen Platz gescheitert -> im Umkreis 8 weitersuchen (v9: (80,271) nie gebaut)
        # v14: NICHT - (81,268) aus dieser Suche nahm beiden festen Plaetzen den Boden; die Pflicht in Phase 2 baut genau
        for typ, x, y in [r for r in f2 if r[0] in (20, 4)]:
            schreib("Ersatzplatz %s bei (%d,%d): %s" % (NACH_TYP[typ]["name"], x, y, baue_schnell(typ, x, y, 8)))
        f2 = [r for r in f2 if r[0] not in (20, 4)]
    v1 = vorrat(SP)
    schreib("NACHGEHOLT bei Tick %d: %d von %d (Apfelplantagen A + Rest); nicht gebaut: %s; Holz %d, Gold %d" % (
        tick(), len(g2), len(nach), [(NACH_TYP[t]["name"], x, y) for t, x, y in f2] or "keine", v1["holz"], v1["gold"]))
    schreib("Apfelplantagen A %d, B %d spaeter %s; altes Lager bleibt mit %s" % (
        len(A), len(B), B, {k: v1[k] for k in LAGERWAREN if v1.get(k)}))
    erster_angriff("am Ende der Eroeffnung")

def lage():
    v = vorrat(SP)
    t = {int(a): int(n) for a, n in re.findall(r"S%d:T(\d+)=(\d+)" % SP, " ".join(befehl({"typen": {"spieler": SP}}, 0.8)))}
    return {"tick": tick(), "v": v, "t": t, "beliebt": s32(peek(PD + 0x60)[0]) / 100.0, "platz": s32(peek(PD + 116)[0]),
            "leute": s32(peek(PD + 8576)[0]), "feuer": s32(peek(PD + 136)[0]), "essen": s32(peek(PD + 0x2160)[0])}

def betriebe():
    n = {}
    for typ in ARBEITER_JE:
        n[typ] = len(gebaeude_von(SP, typ))
    return n

def haus_noetig(l, b):
    bedarf = sum(ARBEITER_JE[t] * k for t, k in b.items())
    return bedarf, bedarf > l["platz"]

RESERVIERT = []      # 07.10. (Lauf 29): B-Plantagen-Flaechen (x0, y0, x1, y1 einschliesslich, Anker) - kein anderer Bau darf hinein
BUCH = None          # Auftragsbuch (phase2): jeder Bau wird vorher gegen den Bestand geprueft und danach bestaetigt
LORD_FEUER = False   # 19.10. 19:05 Lord geht dem Feuer aus dem Weg (lordwache.fluchtpunkt); 19:10 AUS nach 1018t: 5 Fluchten, aber
                     # 8 weitere Verluste ohne Brand bis 6 Felder, zusammen 21.975 (1018s ohne Flucht 20.750) - nicht wirksam belegt
GZ = None            # 19.10. Gefahrenzonen (gefahrenzone.py, phase2): kein neuer Betrieb, wo gerade ein eigenes Gebaeude fiel
_KOSTEN_SPIEL = {}

def kosten_spiel(typ):
    if typ not in _KOSTEN_SPIEL:
        from selfaware.game.ucp.bauen import kosten
        _KOSTEN_SPIEL[typ] = kosten(typ)
    return _KOSTEN_SPIEL[typ]

def preis(typ, ware):
    """Echter Baupreis aus dem Spiel. SAI 11.10.: Instanz 4 laeuft mit Ascension-Balance (Pflicht fuer den Nomade) - dort
    kostet die Eisenmine 40 Holz statt 20 Holz + 6 Stein, der Milchviehhof 12 Holz statt 7 Holz + 15 Gold. Feste
    Liga-Preise im Lenker liessen Bauten an Holzmangel scheitern (Lauf nomade_1011g)."""
    return kosten_spiel(typ).get(ware, 0)

GROESSE_IST = {10: 6, 20: 6, 21: JO.HAUFEN_B, 4: 2}     # tatsaechliche Flaeche: Lagerplatz = 4 Teile 3x3 (L6), Steinhaufen ~3x3

def platz_sauber(typ, frei, eigen=None):
    """Daniel 23:34: (1) "der Ochsenjoch-Arbeiter ist vom Vorratslager geblockt ... ein Abstand von eins wuerde helfen";
    (2) "ein Ochsenjoch, das gebaut wurde, hat einen Mitarbeiter ueberbaut - worst case".
    Aus den Plaetzen der Platzsuche (naechste zuerst) den ersten nehmen, auf dem keine eigene Einheit steht und - fuer Lager
    und Joche - mit 1 Feld Gang zu Steinbruch, Steinhaufen, Joch und Lager (je nach Art). Gibt die Liste gefiltert zurueck."""
    try:
        L = lies_lagebild(neu_holen=False)
        G = lies_gebaeude()
    except Exception:
        return frei
    if typ == 10:
        # Ein neues Lager ersetzt gerade das alte Wegenetz. Kuenftige Laufziele auf der noch freien Flaeche sind
        # deshalb kein Hindernis: Nach dem Bau berechnet das Spiel diese Wege neu. Die echte PLATZSUCHE hat aktuelle
        # Einheiten, Gelaende und Ueberlappungen bereits verworfen. Der alte Zusatzfilter blockierte sonst jeden der
        # zwoelf gueltigen Lagerplaetze dauerhaft und liess die gesamte Wirtschaft ohne Ablieferpunkt stehen.
        return frei
    b = GROESSE_IST.get(typ, NACH_TYP[typ]["b"])
    # Daniel 23:35: "nicht nur gerade steht, sondern zum Zeitpunkt des Bauens stehen wird" - jede eigene Einheit mit ihrem
    # ganzen Weg bis zum Laufziel (laufx/laufy aus dem Lagebild), Feld fuer Feld auf der Geraden
    leute = []
    for e in L.values():
        if e["besitzer"] != SP:
            continue
        x0, y0 = e["x"], e["y"]
        x1, y1 = (e["laufx"], e["laufy"]) if e.get("laufx", 0) > 0 and e.get("laufy", 0) > 0 else (x0, y0)
        n = max(abs(x1 - x0), abs(y1 - y0), 1)
        leute += [(x0 + round((x1 - x0) * i / float(n)), y0 + round((y1 - y0) * i / float(n))) for i in range(n + 1)]
    # Ein Lager MUSS direkt an Ochsenjoche und andere Lieferwege grenzen duerfen. Der alte Zusatzfilter verlangte
    # ausgerechnet dort ein Leerfeld und verwarf dadurch alle vom Spiel bestaetigten Lagerplaetze; Ueberlappungen
    # verhindert bereits PLATZSUCHE. Nur beim nachtraeglichen Joch bleibt der Gang zu Lager/Steinbruch geschuetzt.
    gang_zu = {4: (10, 20)}.get(typ, ())
    hindernis = [(gg["x"], gg["y"], GROESSE_IST.get(gg["typ"], NACH_TYP.get(gg["typ"], {"b": 3})["b"]))
                 for gg in G.values() if gg["besitzer"] == SP and gg["typ"] in gang_zu]
    gut = []
    for (px, py) in frei:
        if any(px <= ux < px + b and py <= uy < py + b for ux, uy in leute):
            continue
        # Lauf 29: ein Holzfaeller (kausal) stand bei (89,236) auf dem Platz der B-Plantage oben -> B oben wich auf B Mitte aus,
        # B Mitte auf B unten, B unten fand 43-mal keinen Platz. Reservierte B-Flaechen sind tabu, ausser fuer ihr eigenes B
        # fremde Bauten mit 1 Feld Rand; die B untereinander nur mit ihrer Flaeche (sie beruehren sich an den Ecken)
        rand = 0 if eigen is not None else 1
        if any(px <= r[2] + rand and px + b - 1 >= r[0] - rand and py <= r[3] + rand and py + b - 1 >= r[1] - rand
               for r, anker in RESERVIERT if anker != eigen):
            continue
        if any(px - 1 <= hx + hb - 1 and hx <= px + b and py - 1 <= hy + hb - 1 and hy <= py + b for hx, hy, hb in hindernis):
            continue
        gut.append((px, py))
    return gut

def speicher_nachbauen(G, offen, t, zuletzt, sp=None, abstand=200):
    """18.10. (1018d: die Assassinen von Spieler 2 rissen den Kornspeicher von Spieler 1 bei Tick 4.568 ein - kein Weg baute
    ihn nach, die Aepfel hatten kein Lager mehr, Beliebtheit 97,75 -> 48,25, Regelbruch bei Tick 9.002): True, wenn kein
    eigener Kornspeicher steht, keiner bestellt ist und der letzte Versuch mindestens <abstand> Ticks her ist."""
    sp = SP if sp is None else sp
    if any(g["besitzer"] == sp and g["typ"] == 19 for g in G.values()):
        return False
    if any(a["typ"] == 19 for a in offen):
        return False
    return t - zuletzt > abstand

def baue_schnell(typ, x, y, r, mapper=None, zweck="", mit_grund=False, frei_von=()):
    """Im laufenden Spiel: Platz suchen und bauen OHNE zu blockieren (04.10.: das alte Bauwerkzeug wartete fest und
    auf einen genauen Tick - bei Tempo 1000 hing die Schleife ~20.000 Ticks, der Waechter kam nie dran).
    Ob es steht, prueft das Auftragsbuch in den naechsten Runden (Gebaeudeliste). Daniel 22:08: "wie kann es sein, dass
    irgendein Gebaeude ohne Pruefung gebaut wird?" - vorher kam der Platz zurueck, auch wenn das Holz fehlte (Serie:
    "Ersatzplatz Steinbruch (80,271)" bei 8 Holz). Jetzt: reicht der Bestand nicht, wird gar nicht gesendet."""
    g = NACH_TYP[typ]
    rueckgabe = lambda ort, grund: (ort, grund) if mit_grund else ort
    if GZ is not None and not GZ.erlaubt(typ, x, y):
        # 19.10. (gefahrenzone.py, gemessen: in frischen Verlustzonen lieferten 15-33 % der Huetten, sonst 72 %)
        if BUCH is not None:
            BUCH.ablehnen(typ, (x, y), "Gefahrenzone (eigener Verlust im Umkreis %d in den letzten %d Ticks)" % (
                GZ_R, GZ_TICKS))
        return rueckgabe(None, "schutz")
    if BUCH is not None:
        k, v = kosten_spiel(typ), vorrat(SP)
        # SAI 11.10.: unter Ascension kostet die Schmiede auch 2 Eisen - Eisen und Pech mitpruefen
        fehlt = ["%s %d" % (w, k[w] - v.get(w, 0)) for w in ("holz", "stein", "eisen", "pech", "gold") if k.get(w, 0) > v.get(w, 0)]
        if fehlt:
            BUCH.ablehnen(typ, (x, y), "fehlt " + ", ".join(fehlt))
            return rueckgabe(None, "rohstoff")
    # S168: mit Sperrflaechen (frei_von, z. B. der Ring um den Steinhaufen) mehr Plaetze holen - die naechsten liegen oft darin
    z = " ".join(befehl({"platzsuche": {"spieler": SP, "mapper": g["mapper"], "groesse": g["b"], "x": x, "y": y, "r": r,
                                        "max": 40 if frei_von else 12 if BUCH is not None else 1}}, 1.0, bis="PLATZSUCHE"))
    frei = [tuple(map(int, p)) for p in re.findall(r"\((\d+),(\d+)\)", z.split("geprueft:")[-1])]
    if frei_von:
        frei = [p for p in frei if JO.frei(p, frei_von, g["b"])]
    platz_frei = bool(frei)
    # 19.10. (1018x/y: kein einziger Kuhhof - auf 10x10 laeuft fast immer gerade jemand, platz_sauber meldete "schutz"):
    # Felder (Weizen 30, Hopfen 31, Apfel 32, Kuhhof 33) sind begehbar (sicht.FLACH) - niemand wird eingesperrt, die
    # Platzsuche des Spiels hat Belegung und Ueberlappung schon geprueft
    if BUCH is not None and frei and not (zweck == "Steinpflicht" and typ == 4 and r == 0) and typ not in (30, 31, 32, 33):
        # Die vier exakten Jochplaetze sind als ganze, erreichbare Kette im Spiel bestaetigt. Der allgemeine Schutz vor
        # kuenftigen Laufspuren sperrte sie dauerhaft, weil Steinmetze genau dort vorbeilaufen; das Spiel selbst prueft
        # die aktuelle Belegung bereits und die Einheit berechnet ihren Weg nach dem Bau neu.
        frei = platz_sauber(typ, frei, eigen=(x, y) if zweck in ("B", "Kornspeicher im Ring") else None)
    if not frei:
        if BUCH is not None:
            BUCH.ablehnen(typ, (x, y), "kein Platz im Umkreis %d" % r)
        # "platz" kommt aus der echten Platzsuche und darf nach Wiederholung dauerhaft gesperrt werden. "schutz"
        # bedeutet dagegen nur, dass gerade eine Einheit/Laufspur oder eine noch offene Reservierung dort liegt.
        return rueckgabe(None, "platz" if not platz_frei else "schutz")
    befehl({"baue": {"mapper": g["mapper"], "x": frei[0][0], "y": frei[0][1], "groesse": g["b"], "richtung": 15}}, 1.0, bis="BAUE")  # B-144: 0 zeichnet in gedrehter Ansicht fremde Bilder
    if BUCH is not None:
        BUCH.vormerken(typ, frei[0], zweck)
    return rueckgabe(frei[0], "gebaut")

def rohstoffe_bauen(st, G, wegf):
    """S170: je Wirtschaftsrunde hoechstens ein Steinbruch oder eine Eisenmine - an der Stelle mit dem kuerzesten Laufweg in Zeit zum
    Lager (macro/rohstoffe.py), aus allen Stellen, die die platzkarte des Spiels fuer die ganze Karte nennt. Wartet, solange Bauern am
    Feuer oder Holz fehlen (Wirtschaft zuerst, nie ein leerer Betrieb); fehlt einer Mine nur Stein, kommt der naechste Steinbruch
    dran. Lehnt das Spiel eine Stelle ab (inzwischen belegt), holt die naechste Runde eine frische platzkarte."""
    global _RP
    from selfaware.macro import rohstoffe as RO
    from selfaware.macro import standort as SO
    if wegf is None or not getattr(wegf, "gelaende", None):
        return []
    ev = []
    if _RP is None or not _RP.offen():
        t0 = time.time()
        rand = (len(_KARTE[0]) - 1, len(_KARTE) - 1) if _KARTE else (399, 399)
        _RP = RO.Rohstoffpflicht({typ: SO.platzkarte(NACH_TYP[typ]["mapper"], NACH_TYP[typ]["b"], 0, 0, rand[0], rand[1], sp=SP)
                                  for typ in RO.GROESSE})
        ev.append("ROHSTOFFE platzkarte des Spiels: %d Steinbruch-, %d Minenstellen (%.2f s)" % (
            len(_RP.plaetze[20]), len(_RP.plaetze[5]), time.time() - t0))
    t0 = time.time()
    if _RP.ordnen(wegf.gelaende, RO.lagerfelder(G, SP)):
        ev.append("ROHSTOFFE geordnet: %d Stellen erreichbar, %d nicht; naechste %s (%.2f s)" % (
            len(_RP.liste), _RP.unerreichbar, ["%s %s %d Takte" % (NACH_TYP[a]["name"], e, t) for t, a, e in _RP.liste[:3]],
            time.time() - t0))
    for rang, (takte, typ, ecke) in enumerate(_RP.offen(), 1):
        if st.get("feuer", 0) < ARBEITER_JE[typ]:
            break                                           # Arbeiter zuerst - nie einen leeren Betrieb
        kost = kosten_spiel(typ)
        fehlt = [w for w in ("holz", "stein", "gold") if kost.get(w, 0) > st.get(w, 0)]
        if fehlt == ["stein"] and typ == 5:
            continue                                        # der Mine fehlt nur Stein: der naechste Steinbruch zuerst
        if fehlt:
            break
        o, grund = baue_schnell(typ, ecke[0], ecke[1], 0, zweck="Rohstoffpflicht", mit_grund=True)
        if o is None:
            if grund == "schutz":
                continue                                    # gerade Laufspur/Reservierung dort - die naechste Stelle
            ev.append("ROHSTOFFE %s bei %s (Rang %d, %d Takte Laufweg): %s" % (NACH_TYP[typ]["name"], ecke, rang, takte, grund))
            if grund == "platz":
                _RP = None                                  # die platzkarte ist veraltet - naechste Runde eine frische
            break
        _RP.gebaut(typ, o)
        # S173 (Daniel 15.11.2026 13:08 "warum sind es nur ein Joch pro Steinbruch ohne Grund"): so viele Joche, wie der Weg verlangt -
        # dieselbe Rechnung wie das Kausalmodell vorher (learning/kausal.ochsen_fuer, L71), aber mit dem Laufweg in Feldern
        joch = None
        if typ == 20:
            import selfaware.learning.kausal as KM_r
            joch = [baue_joch(o, zweck="Rohstoffpflicht Joch") for _ in range(KM_r.ochsen_fuer(takte // RO.TAKTE_JE_FELD))]
        ev.append("ROHSTOFFE %s bei %s (Rang %d, %d Takte Laufweg)%s" % (
            NACH_TYP[typ]["name"], o, rang, takte, ", Joch %s" % (joch,) if typ == 20 else ""))
        break
    return ev


def rohstoffe_arbeiter():
    """S170: Bauern, die das Heer am Feuer stehen laesst - die Arbeiter des naechsten offenen Vorkommens (Wirtschaft zuerst)."""
    if not ROHSTOFFE_ALLE or _RP is None:
        return 0
    offen = _RP.offen()
    return ARBEITER_JE[offen[0][1]] if offen else 0


def baue_joch(bruch=None, zweck="Joch", r=8, haufen=None):
    """S168: Ochsenjoch am Steinhaufen des Bruchs (Ecke bruch) oder am Haufen (Ecke haufen), mit JO.ABSTAND freien Feldern
    dazwischen - die eine Stelle fuer jeden Jochbau im laufenden Spiel (macro/joch.py)."""
    h = haufen if haufen is not None else JO.haufen(bruch)
    m = JO.mitte(h)
    return baue_schnell(4, m[0], m[1], r, zweck=zweck, frei_von=JO.sperre(h))

def baue_haus():
    return baue_schnell(1, BERGFRIED[0] - 7, BERGFRIED[1] - 2, 20)    # nahe am Bergfried (frueher fest 158,109 = 165-7, 111-2)

def lager_knapp(l, teile):
    menge = sum(l["v"].get(k, 0) for k in LAGERWAREN)
    sorten = sum(1 for k in LAGERWAREN if l["v"].get(k, 0) > 0)
    return menge >= 48 * teile - 60 or sorten >= teile

def baue_lager(plan):
    lx, ly = plan["lager_mitte"]
    return baue_schnell(10, lx, ly, 10)

EIGENE_ARTEN = (3, 19, 32, 20, 4, 1, 10, 30, 31, 33, 5)

ROHSTOFFE = os.path.join(ABZUG, "rohstoffe.txt")
_KARTE = []
# B-182 (Partie 11.11. 22:37): Startwert, nicht gemessen - alle so vielen Runden liest der Lenker die Weg-Ebene des Spiels fuer die
# Wegfuehrung neu (gemessen 22:47: 0,2 s je Lesen; eine Runde sind etwa 45 Takte); seit 14.11.2026 (S146) dazu, sobald ein Gebaeude
# dazukommt (services/wegkarte.neu_lesen)
WEGKARTE_RUNDEN = 20

def karte_laden():
    """Rohstoffkarte (Modulbefehl rohstoffkarte, einmal je Partie bei stehendem Spiel) fuer die Begehbarkeit."""
    befehl({"rohstoffkarte": {}}, 6.0, bis="ROHSTOFF")
    _KARTE[:] = open(ROHSTOFFE).read().splitlines()[1:]

def pruefe_begehbar(punkte):
    """Begehbar = das Feld und seine 8 Nachbarn sind Gruenland (G), Gestruepp (s) oder freier Boden (.) - nicht
    Wasser, Fluss, Rand, Gebaeude, Stein, Eisen, Pech. 05.10.: die Wegnetz-Pruefung des Spiels taugte dafuer nicht
    (Gegenprobe: Wasser, Rand und Gebaeudefelder galten als erreichbar). Gebaeude, die nach dem Kartenabzug
    entstehen, kennt die Karte nicht - dafuer sperrt der Assassinen-Lenker Plaetze, an die keiner hinlaeuft."""
    gut = set()
    for x, y in punkte:
        if all(0 <= y + dy < len(_KARTE) and 0 <= x + dx < len(_KARTE[y + dy]) and _KARTE[y + dy][x + dx] in "Gs."
               for dx in (-1, 0, 1) for dy in (-1, 0, 1)):
            gut.add((x, y))
    return gut

def wegtest(nr, punkte):
    """Modulbefehl wegtest: hat Einheit <nr> laut Wegfinder des Spiels einen Weg zu jedem Punkt? (05.10., Gegenprobe gruen:
    Wasser und Gebaeudefelder -> kein Weg, freies Feld -> Weg)"""
    z = " ".join(befehl({"wegtest": {"nr": nr, "punkte": [list(p) for p in punkte]}}, 1.0, bis="WEGTEST"))
    m = re.search(r"WEGTEST \d+: ([01]*)", z)
    return [c == "1" for c in m.group(1)] if m else [False] * len(punkte)

def lies_mauer(kacheln):
    """18.10. (Kornring): Mauerbit (LogicLayer Bit 0x100) je Kachel. Fehlt eine Antwort, fehlt die Kachel."""
    return {k: bool(v & 0x100) for k, v in lies_logik(kacheln).items()}

def lies_logik(kacheln):
    """LogicLayer-Wert (0x01BF8368, int je Kachel) je Kachel - Kachel = translationMatrix[y].addXgetTile
    (0x023372F8 + y*12 + 8) + x. Zwei Befehlslisten: Zeilenanfaenge, dann Kacheln. Fehlt eine Antwort, fehlt die Kachel."""
    def lies(adressen):
        adressen = list(dict.fromkeys(adressen))
        if not adressen:
            return {}
        z = " ".join(sende({"befehle": [{"player": 1, "id": neue_id(), "peek": a_, "worte": 1} for a_ in adressen]}, 2.0,
                           bis="PEEK 0x%08X" % adressen[-1]))
        aus = {}
        for a_ in adressen:
            m = re.search(r"PEEK 0x%08X: ([0-9A-Fa-f]+)" % a_, z)
            if m:
                aus[a_] = int(m.group(1), 16)
        return aus
    zeilen = {y: 0x023372F8 + y * 12 + 8 for y in sorted({k[1] for k in kacheln})}
    basis = lies(zeilen.values())
    adr = {k: 0x01BF8368 + 4 * (basis[zeilen[k[1]]] + k[0]) for k in kacheln if zeilen[k[1]] in basis}
    werte = lies(adr.values())
    return {k: werte[a_] for k, a_ in adr.items() if a_ in werte}

def plane_graben(x, y, flag2):
    """19.10. (Burggraben, Wissensregister L126): Spielbefehl 21 ClickSetTerrain mit L_MOAT - 3x3-Block um (x, y);
    flag2 0 = planen, 1 = Planung loeschen. 2 (fertiger Graben ohne Graeber und Kosten) ist verboten."""
    if flag2 not in (0, 1):
        raise ValueError("Graben: nur planen (0) oder loeschen (1)")
    import selfaware.macro.kornring as KR
    befehl({"spielbefehl": {"nr": 21, "werte": [x, y, 0, KR.L_MOAT, flag2]}}, 1.0, bis="SPIELBEFEHL")

def schicke_graeber(einheiten, ziel):
    """19.10.: angriff mit "graben" (logik.lua: Befehl 36 Art 6 UIT_DIG_MOAT) - die Graeber arbeiten danach alle geplanten
    Grabenfelder des Spielers ab."""
    # Wegfuehrung frei: Graben
    befehl({"angriff": {"einheiten": list(einheiten), "graben": list(ziel)}}, 1.0, bis="ANGRIFF")

def setze_mauer(x1, y1, x2, y2, n):
    """18.10. (Kornring): Spielbefehl 25 ClickPlaceWall wie ein Mensch - Strecke, hohe Steinmauer, Kachelzahl."""
    import selfaware.macro.kornring as KR
    befehl({"spielbefehl": {"nr": 25, "werte": [x1, y1, x2, y2, KR.MAUER, n]}}, 1.0, bis="SPIELBEFEHL")

def setze_grube(x, y):
    """18.10. (Moerderloecher, kornring.py): Fallgrube (Mapper 98, 1x1) genau auf (x, y) ueber den normalen Baubefehl - nur
    wenn die Platzsuche des Spiels das Feld annimmt (Gruben gehen nur nahe der eigenen Gebaeude, gemessen). True = gesendet."""
    z = " ".join(befehl({"platzsuche": {"spieler": SP, "mapper": 98, "groesse": 1, "x": x, "y": y, "r": 0, "max": 1}}, 1.0,
                        bis="PLATZSUCHE"))
    if "(%d,%d)" % (x, y) not in z.split("geprueft:")[-1]:
        return False
    befehl({"baue": {"mapper": 98, "x": x, "y": y, "groesse": 1, "richtung": 15}}, 1.0, bis="BAUE")
    return True

def lies_haltung(gruppen):
    """17.10. (L77, Daniel 09:58 "das Angreifen wird auch durch ihre Stance geaendert"): Haltung je feindlichem Trupp -
    Tribe = 0x01667F78 + 40 + Gruppe * 0x334 (wie logik.lua angriff), unitStance +0x2B8 (0 Stehen, 1 Verteidigung, 2 Angriff)."""
    # 18.10. (1017l: 246 Runden statt ~900-1.100; seit "gruppe" im Lagebild steht, lief hier EINE Abfrage je feindlichem Trupp
    # mit eigener Wartezeit): alle Trupps in EINER Befehlsliste, Antwort aus den PEEK-Zeilen
    gruppen = list(gruppen)
    if not gruppen:
        return {}
    adr = {g: 0x01667F78 + 40 + g * 0x334 + 0x2B8 for g in gruppen}
    z = " ".join(sende({"befehle": [{"player": 1, "id": neue_id(), "peek": a_, "worte": 1} for a_ in adr.values()]}, 2.0,
                       bis="PEEK 0x%08X" % adr[gruppen[-1]]))
    aus = {}
    for g, a_ in adr.items():
        m = re.search(r"PEEK 0x%08X: ([0-9A-Fa-f]+)" % a_, z)
        if m:
            aus[g] = int(m.group(1), 16) & 0xFFFF
    return aus

def runde_lesen():
    """EIN Aufruf fuer die ganze Runde (04.10.: einzelne Abfragen kosteten ~20 s = 800 Ticks je Runde):
    Modulbefehle status + lagebild in einer Liste. Gibt (status, einheiten, gebaeude)."""
    import selfaware.micro.tasks.waechter as _waechter    # B-344: Lagebild mit eigenem Bergfried-Eingang und Spieler (eine Stelle)
    z = " ".join(sende({"befehle": [{"player": 1, "id": neue_id(), "status": SP},
                                    dict(_waechter.lagebild_befehl(), player=1, id=neue_id())]}, 1.5, bis="LAGEBILD Tick"))
    m = re.search(r"STATUS (.*?)(?:\[(?:villagestudio|selfaware-runtime)\]|$)", z)   # S172: beide Modulnamen
    st = {k: int(v) for k, v in re.findall(r"(\w+)=(-?\d+)", m.group(1))} if m else {}
    L = lies_lagebild(neu_holen=False)
    import selfaware.execution.lordschutz as lordschutz                    # Stand fuer die Lord-Sperre in befehl.sende (Tick, Lord-Nummern)
    lordschutz.aktualisieren(st.get("t"), L, SP)
    return st, L, lies_gebaeude()

def eigene_gebaeude():
    orte = []
    for t in EIGENE_ARTEN:
        orte += [(x + NACH_TYP[t]["b"] // 2, y + NACH_TYP[t]["b"] // 2) for _, x, y in gebaeude_von(SP, t)]
    return orte

ESSEN_RESERVE, HOLZ_RESERVE, STEIN_RESERVE, GOLD_RESERVE = 60, 30, 10, 30   # Daniel 23:06: alles ueber dem Minimum verkaufen
BASIS = "M19 Liga Start Grumpy T600"     # Liga-Bedingung: 0 Gold, 150 Holz (Daniel 05.10. 00:55; gemessen 18:38)
MARKT, POSTEN = (145, 269), (145, 274)   # feste Plaetze, gemessen live_2 (dort gebaut); belegt -> Platzsuche
BERGFRIED = (141, 269)                    # wird in main() aus dem Plan gesetzt (Bergfried-Eingang dieses Starts)
# Verkaufspreise Liga, gemessen 05.10. 18:50 (data/research/verkaufspreise_liga.txt), ein Verkauf = 5 Stueck
NAHRUNG_PREIS = {"kaese": 6, "brot": 4, "apfel": 3, "fleisch": 1}

def nahrung_puffer(leute):
    """Nahrung auf Kante (Daniel 05.10. 18:51): nur so viel behalten, dass bis zur naechsten Lieferung genau noch etwas
    da ist - alles andere ist Startgold. Gemessen 05.10.: 10 Leute assen bei normalen Rationen 1 Stueck in 1.000 Ticks.
    STARTWERT: 3 + 1 je 10 Leute (deckt mit Abstand die ~1.000 Ticks bis zu den ersten eigenen Aepfeln)."""
    return 3 + leute // 10

NOTKAUF_GOLD = 150     # so viel Gold muss nach dem Kauf noch frei sein (Ruecklage zaehlt extra)

def nahrung_notkauf(nahrung, gold_frei):
    """Notausgang Nahrung (Daniel: "erst maximale Wirtschaft, Kaufen als Notausgang"). SAI 11.10., Nomade-Lauf 1011g:
    ab Tick 25.442 elf Wochen Nahrung 0 bei 3.500+ Gold - Rationen fielen auf keine (-250 je Woche), die Beliebtheit
    sank von 71,5 bis unter 50 (Regelbruch). Erst bei Nahrung 0 und freiem Gold ein 5er-Los Aepfel kaufen, hoechstens
    eins je Entscheidung. Nicht schon unter dem Puffer: Lauf 1011i kaufte so bis Tick 9.258 fuenfmal bei Beliebtheit 95 -
    gegen "Nahrung auf Kante" (Daniel 05.10.), die den Ueberschuss bis zum Puffer verkauft. Gibt True = kaufen."""
    return nahrung <= 0 and gold_frei >= NOTKAUF_GOLD

def nahrung_auf_kante(bestand, puffer, hoechstens=12):
    """Verkauft Nahrung in Losen zu 5, die teuerste Sorte zuerst, ohne unter <puffer> zu fallen; die billigste bleibt.
    bestand: dict Sorte -> Menge. Gibt dict Sorte -> verkaufte Lose."""
    rest = dict(bestand)
    lose = {}
    for ware in sorted(NAHRUNG_PREIS, key=lambda w: -NAHRUNG_PREIS[w]):
        while rest.get(ware, 0) >= 5 and sum(rest.values()) - 5 >= puffer and sum(lose.values()) < hoechstens:
            rest[ware] -= 5
            lose[ware] = lose.get(ware, 0) + 1
    if lose:
        sende({"befehle": [{"player": 1, "id": neue_id(), "spielbefehl": {"nr": 38, "werte": [1, WAREN_NR[w]]}}
                           for w, k in lose.items() for _ in range(k)]}, 1.5, bis="SPIELBEFEHL")
    return lose
WAREN_NR = {"holz": 2, "stein": 4, "eisen": 6, "pech": 7, "apfel": 13, "brot": 10, "kaese": 11, "fleisch": 12, "weizen": 9, "hopfen": 3, "mehl": 16}

VERKAUF_JE_SENDUNG = 15   # Lose je Befehlsliste: so grosse Buendel liefen schon (Mitschriften bis 13 Lose je Ware); mehr geht in weitere Listen
# Nur hier ist der Bedarf gerechnet (Stein: offene Bauten + Kornring, Eisen: Produktion). Hopfen, Weizen, Mehl, Pech haben Reserve 0, obwohl
# Brauerei, Muehle und Baeckerei sie brauchen - ihr Bedarf ist nicht gemessen, darum gehen sie weiter einzeln (ein Los je Runde)
BEDARF_GERECHNET = ("stein", "eisen")


def verkaufslose(menge, reserve, los, hart, buendeln=True):
    """Wie viele Lose dieser Ware jetzt an den Markt gehen.

    Daniel 15.11.2026 22:29: "Es soll nur so viel gelagert werden wie fuer die geplante naechste Wirtschaft gebraucht
    wird." reserve ist dieser Bedarf. Frueher ging je Ware und Runde EIN Los (5 Stein) - in Daniels Partie 22:22 stieg
    der Stein so von 18 (Tick 10.107) auf 406 (Tick 34.766). Jetzt geht alles ueber dem Bedarf auf einmal.
    Harte Obergrenze: bis unter die Grenze (aufgerundet). Bedarf: nie unter den Bedarf (abgerundet), mindestens ein
    Los, sobald mehr als ein Los (4 Stueck Spiel) darueber liegt - wie bisher bei kleinem Ueberschuss."""
    if hart:
        return max(1, int(math.ceil((menge - reserve) / float(los)))) if menge > reserve else 0
    if menge <= reserve + 4:
        return 0
    return max(1, (menge - reserve) // los) if buendeln else 1


def verkaufen(st, stein_reserve=None, messer=None, holz_verkaufen=False, eisen_reserve=0, nahrung_puffer_h=None,
              obergrenzen=None):
    """Je Runde hoechstens ein Verkauf je Ware (Spielbefehl 38, verkaufen=1). Gibt Text oder None.
    stein_reserve: Bedarf der naechsten geplanten Eisenmine (Daniel 05.10. 19:44: Stein bis darauf verkaufen);
    messer: Ertragsmesser - bekommt jedes verkaufte Los (fuer die Buchfuehrung Zugang = Bestand + Verkauft + Verbaut)."""
    teile = []
    # Holz nur, solange Gold das Anwerben bremst (holz_verkaufen); sonst geht der Ueberschuss in Holzfaeller. Daniel
    # 06.10.: erst "statt Holz verkaufen mehr Holzfaeller", nach holz_partie_1/2 (20. Assassine ~4.000 Ticks spaeter,
    # kein Sieg) 19:33 "ja, vorerst" - gegen mehrere Gegner braucht es spaeter stabiles Wachstum statt Verkauf.
    obergrenzen = obergrenzen or {}
    # Im Produktionslauf ist Holz oberhalb der festen Lagergrenze ebenfalls Gold, auch wenn Gold gerade nicht der
    # einzige Engpass ist. Stein/Eisen haben ohnehin ihre strengeren Bau-/Produktionsreserven.
    holz = (("holz", HOLZ_RESERVE if holz_verkaufen else obergrenzen["holz"]),) \
        if holz_verkaufen or "holz" in obergrenzen else ()
    auftraege = []
    losgroesse = {"holz": 20, "stein": 5, "eisen": 5, "pech": 5, "weizen": 5, "hopfen": 5, "mehl": 5}
    for ware, reserve in holz + (("stein", STEIN_RESERVE if stein_reserve is None else stein_reserve), ("eisen", eisen_reserve),
                          ("pech", 0), ("weizen", 0), ("hopfen", 0), ("mehl", 0)):
        hart = ware in obergrenzen
        if hart:
            reserve = min(reserve, obergrenzen[ware])
        k = verkaufslose(st.get(ware, 0), reserve, losgroesse[ware], hart, buendeln=ware in BEDARF_GERECHNET)
        if k:
            auftraege += [{"player": 1, "id": neue_id(),
                           "spielbefehl": {"nr": 38, "werte": [1, WAREN_NR[ware]]}} for _ in range(k)]
            teile.append("%s x%d" % (ware, k) if k > 1 else ware)
            if messer is not None:
                messer.verkauft(ware, k)
    for i in range(0, len(auftraege), VERKAUF_JE_SENDUNG):
        sende({"befehle": auftraege[i:i + VERKAUF_JE_SENDUNG]}, 1.5, bis="SPIELBEFEHL")
    lose = nahrung_auf_kante({k: st.get(k, 0) for k in NAHRUNG_PREIS},
                             nahrung_puffer(st.get("leute", 10)) if nahrung_puffer_h is None else nahrung_puffer_h)
    if messer is not None:
        for w, k in lose.items():
            messer.verkauft(w, k)
    teile += ["%s x%d" % (w, k) for w, k in lose.items()]
    return ("verkauft: " + ",".join(teile)) if teile else None

KAEMPFER_GOLD = 20          # Anwerben (Liga goldCost)
WAFFENLAGER_FAST_VOLL = 45  # gemessenes Indiz: beide Waffenarten zusammen stoppen bei 50; 5er-Los vorher freihalten
FRUEH_TICK = 2500           # bis hierhin muessen Steinbruch, Lagerumzug und B-Seasoning stehen (Fruehabbruch)
BASIS_LAGER = (145, 264)    # Startlager am Bergfried (Teil 6, gemessen) - steht dort noch ein Teil, ist das Lager nicht umgezogen
LOS_PREIS = {21: 300, 23: 160}   # 5 Keulen / 5 Lederharnische am Markt (gemessen 06.10. Messpartie 8)


def anwerbe_menge(ziel, schon, keule, leder, feuer, freies_gold):
    """Vollstaendige Paare anwerben, aber nie mehr als Restziel, Bauern oder freies Gold erlauben."""
    rest = max(0, ziel - schon)
    return min(keule, leder, rest, feuer, max(freies_gold, 0) // KAEMPFER_GOLD)


def werbung_freigegeben(st, marken, aus):
    """Keine neue Welle, bevor wirklich jedes Mitglied der vorherigen Welle angekommen ist.

    Ein Teiltreffer darf die Welle nicht freigeben: Die noch laufenden Bauern sind bereits bezahlt und wuerden bei
    einem erneuten Befehl spaeter zu einer Ueberrekrutierung fuehren. Bleibt eine zugesagte Welle ungewoehnlich lange
    unvollstaendig, ist der Lauf technisch ungueltig und wird laut abgebrochen statt heimlich weiterzukaufen.
    """
    offen = marken.get("_werben_offen")
    if not offen:
        return True
    if st.get("T26", 0) >= offen["ziel"]:
        marken.pop("_werben_offen", None)
        aus.append("ANWERBEN Welle %d/%d bestaetigt: Kaempferzahl %d" % (
            offen["menge"], offen["menge"], st.get("T26", 0)))
        return True
    if st["t"] - offen["t"] >= 1200:
        angekommen = max(0, st.get("T26", 0) - offen["t26"])
        # SAI 11.10. Nomade-Lauf 1011j (Tick 32.722): 4/5 angekommen, 10 feindliche Bogenschuetzen am Bergfried, alle
        # 17 Kaempfer verwundet - gegen einen echten Gegner koennen Rekruten unterwegs fallen (Daniel 15:46: Lord-Angriff
        # testen). Im Kampf (gegner_erwartet) wird die Welle mit Meldung freigegeben; gegen die leere KI bleibt Abbruch.
        if st.get("feuer") == 0 or GEGNER_ERWARTET:   # Feuer nur, wenn das Spiel ausdruecklich 0 meldet
            # 11.10. Lauf 50,100 (Tick 27.267): Welle 2 bei 2 Bauern am Feuer, einer wurde vorher anderweitig vergeben -
            # das Spiel zog nur EINMAL 20 Gold ab (639 -> 619), Kaempfer 65 -> 66. Ohne Bauern am Feuer kostet ein
            # Anwerbebefehl nichts; die Welle wird mit Meldung freigegeben statt den Lauf abzubrechen.
            marken.pop("_werben_offen", None)
            grund = ("kein Bauer mehr am Feuer (Befehl ohne Bauer kostet nichts)" if st.get("feuer") == 0
                     else "Kampf gegen %s, Rekruten koennen unterwegs fallen" % GEGNER_ERWARTET)
            aus.append("ANWERBEN Welle %d/%d unvollstaendig freigegeben: %s" % (angekommen, offen["menge"], grund))
            return True
        raise RuntimeError("Anwerbewelle nach 1200 Ticks unvollstaendig: %d/%d angekommen; kein unsicherer Zweitversuch" % (
            angekommen, offen["menge"]))
    return False


def werbung_gemerkt(st, marken, menge):
    marken["_werben_offen"] = {"t": st["t"], "t26": st.get("T26", 0),
                               "menge": menge, "ziel": st.get("T26", 0) + menge}


def waffenlager_ueberhang(keule, leder):
    """Bei fast vollem gemeinsamem Lager die vorauseilende Ware nennen; ausgeglichene Paare bleiben unangetastet."""
    if keule + leder < WAFFENLAGER_FAST_VOLL:
        return None
    if keule - leder >= 5:
        return "keule"
    if leder - keule >= 5:
        return "leder"
    return None

def waffenlager_ausgleich(keule, leder):
    """Fehlende Gegenware nennen, bevor das gemeinsame 50er-Lager voll ist.
    Verkauft wird die fertige Zielware nicht: Ein passendes 5er-Los erzeugt anwerbbare Paare und die Anwerbung schafft
    danach wieder Platz fuer beide laufenden Produktionsketten."""
    if keule + leder < WAFFENLAGER_FAST_VOLL - 5:
        return None
    if keule - leder >= 5:
        return "leder"
    if leder - keule >= 5:
        return "keule"
    return None

# v14 (Daniel 22:04 "ja bau v14", 22:05 "zwei Steinbrueche direkt neben dem Vorratslager, sofort gebaut"). Plaetze aus den
# Platzkarten des Spiels (start_M19_platz_*.txt, Rechnung scratchpad steinplatz.py/lederplatz.py 22:07-22:16):
#  - auf das Steinfeld passen GENAU zwei Steinbrueche (Anker x 77-81, y 265-271): (80,265) + (80,271). Der Planer setzte
#    in v12/v13 einen auf (81,268) - danach war fuer keinen zweiten mehr Platz.
#  - Lager 5x5 bei (87,268): 1 Feld Gang zu beiden Steinbruechen (B4); Erweiterung nach Osten (93,268), (98,268) frei.
#  - Joche 2x2 noerdlich/suedlich vom Lager, 1 Feld Abstand.
#  - Leder (Plan_Streitkolben Bewertungskette, Daniel 22:04): Hof-Boden gibt es am Lager nicht (im Umkreis 30 kein
#    Platz); der Gerber laeuft nur Hof <-> Gerberei <-> Waffenlager, das Lager braucht er nicht. Zwei Hoefe 8 Felder
#    auseinander, Gerberei dazwischen (2 Felder zu beiden), Waffenlager 1 Feld neben der Gerberei.
V14 = None
HF_VORAB = None          # v15: so viele Holzfaeller aus dem Eroeffnungsplan in Phase 1, der Rest erst nach den Steinbruechen
UMZUG = "nachb"          # E1/E2 (06.10. 22:55): "frueh" = gleich nach Phase 1, "nachb" = wenn B steht, "nein" = Lager bleibt am Bergfried
EXPERIMENT = False       # Versuch: keine Tempo-Regel gegen die Bestzeit (er soll die erste Lieferung erleben), nur harte Fehler brechen ab
HF_MAX = None            # v16: Holzfaeller nur bis so viele Felder vom neuen Lager (L9: weit weg ~3, nah ~11 Holz je 1.000)
JE_ARBEITER = False      # v16: Planer bewertet Gewinn je Arbeiter (Bauern sind der Engpass, L7)
HUETTEN_JE_BAUM = None   # v17: bis zu so viele Holzfaeller je Baum (Daniel 22:57); None = alte Regel (einer je Baum, 7 Felder Sperre)
HOLZ_KAUFEN = False      # v17: Holz kaufen, wenn >= 4 Bauern untaetig sind und Holz fehlt
HOLZ_SPAM = 0            # E3: erst so viele Holzfaeller rund ums Lager, dann Steinbrueche und Leder
STEIN_MAX = False        # E4: Steinbrueche erst nach der ersten Holzlieferung, dann alle (2 am Lager + 3 am zweiten Steinfeld)
STEIN_FRUEH = 2          # B-125: so viele Steinbrueche am Steinplatz des Plans sind Pflicht (Daniel 19.10.: "zwei Steinbrueche"), 0 = aus
STEIN_UMKREIS = 10       # B-125: Suchumkreis um den Steinplatz des Plans
JOCH_NACH_STEIN = False  # v18: Joch erst, wenn der Steinhaufen seines Steinbruchs Stein hat (Daniel 23:10, Punkte 4+5)
STEIN_PARALLEL = False   # v18: Steinbrueche sofort (vor allem), Holzfaeller-Spam mit dem Rest - nicht erst nach dem Spam
HUETTEN_VORAUS = False   # v18: Huetten vor dem Bedarf (Daniel 23:10 Punkt 3: Bauern brauchen Spawnzeit)
VOLLBESCHAEFTIGUNG = False   # Lernkreis: jeder Bauer am Feuer bekommt sofort einen Arbeitsplatz (Lernlauf 1: 93 % untaetig)
ENTSCHEIDER = "regeln"   # "kausal" (Daniel 23:27 "dynamische Antworten fuer alles"): Kausalmodell entscheidet Betriebe + Huetten
B_VERSATZ = None         # Lernkreis: B-Plantagen so viele Ticks nach "alle A stehen" (None = erst bei A-Reife)
STEUER_RUNTER = 95       # Lernkreis: Steuer senken unter dieser Beliebtheit (Daniel 06.10. 23:53: Steuern als Geldquelle)
BEV_ZIEL = 0             # Lernkreis: Huetten bauen, bis so viele Wohnplaetze stehen (0 = aus; Daniel 07.10. 00:17 "60-70")
ABRISS = True            # Lernkreis: im Endspiel alle Betriebe abreissen (nein = direkt anwerben, Daniel 01:51)
EINZELKAUF = False       # Lernkreis: fehlende 1-4 Waffen einzeln gutschreiben statt 5er kaufen (Daniel 01:35)
AUFLOESEN = False        # Lernkreis: eigene Soldaten (ausser Streitkolbenkaempfern) zu Bauern aufloesen (Daniel 01:29)
SCHUB = False            # Lernkreis: die ersten 5 Kaempfer schon waehrend der Kasse anwerben (Lauf 45/46: Verlust im Endspiel)
KASSE_STUFE = 11         # Lernkreis: Steuerstufe der Kasse (11 = -40, 9 = -20, 7 = -11; Liga 4,00 / 2,00 / 1,30 Gold je Kopf)
PENNER = 20              # Lernkreis: Wachstums-Holzfaeller erst ab so vielen Wartenden am Feuer (hoechstens 24 moeglich)
KASSE_GRENZE = 50        # Lernkreis: Kasse nur, solange die Beliebtheit darueber liegt (Lauf 26: bei 0 Massen-Wegzug)
KASSE = "nein"           # Lernkreis: "steuer" / "steuer_essen" - ab Ziel-Bevoelkerung (oder wenn nichts mehr lohnt) Stufe 11 bis zum Ende
STEUER_ENDE = "nein"     # Lernkreis: Hoechststeuer (Stufe 11), sobald sich nichts mehr amortisiert (Daniel 07.10. 00:0x)
# kasse=haushalt (Daniel 07.10. 23:34 "25 Streitkolbenkaempfer, niemals unter 50 Beliebtheit"; Rat 23:50): haushalt.py setzt
# Steuer und Rationen jede Runde aus der Wochenrechnung (Schritt = Summe der Liga-Tabellenwerte, gemessen an Lauf 69)
HAUSHALT_RAND = 650      # Lernkreis: Abstand (Hundertstel) ueber 50 - deckt doppelte Rationen -> leer (-500) plus Vielfalt (-125)
WACHSTUM_BODEN = 9500    # Lernkreis: vor der Kasse nie unter 95 (Liga-Zuzug +40 erst ab 95, darunter 36 ... 5)
GUTE_DINGE = 0           # Lernkreis: so viele Gaerten (30 Gold, Liga-Furcht bis +175 je Woche, Arbeitsleistung sinkt) ab Kasse-Start
RATIONEN = "doppelt"     # Lernkreis: doppelte Rationen (+250 je Woche), sobald genug Nahrung da ist
REGEL50 = False          # Aufgabe s25: faellt die Beliebtheit unter 50, bricht der Lauf ab (Regelbruch)
STOPP_TOTE = 0           # 19.10. (Daniel: "wenn 5 gestorben sind dann sofort stoppen und verhindern"): 0 = aus
MARKE_TOTE = 5           # 19.10. (Daniel: "nur markieren, nicht stoppen"): ohne stopp_tote eine Marke bei so vielen Toten
HEIM_FERN, HEIM_NAH = 6, 4   # 19.10.: Heimwache (Schuetzen, Nahkaempfer) - der Rest ist das Heer des Feldzugs (Stellgroessen)
NOT_R, NOT_JE_RUNDE = 12, 2  # 19.10.: Notwerbung nur gegen Feinde so nah an unseren Gebaeuden, hoechstens so viele je Runde
# 19.10. (1019g): Soeldner fuers Heer nur mit so viel Gold ueber der Ruecklage, hoechstens so viele (1019h: bei 60 lagen 3.400 Gold)
HEER_GOLD_RAND, HEER_MAX = 150, 100
# 19.10. (1019j: assassinen=20 zaehlte ALLE Anwerbungen - nach der 20. kam keine mehr, 15 starben, zuletzt 6 Raider bei
# 2.700-6.000 Gold; Daniel: "die Raids aussenrum waren am effektivsten, wurden aber zu wenig eingesetzt"): assassinen= gilt
# fuer LEBENDE (Tote werden ersetzt); dazu bis ASSASSINEN_EXTRA mehr, solange jede ein Ziel hat, es weitere lohnende
# Raid-Plaetze gibt und das Gold ueber Ruecklage + HEER_GOLD_RAND liegt. Hoechstens eine je WERB_ABSTAND Takte.
ASSASSINEN_EXTRA, WERB_ABSTAND = 10, 60
# 19.10. (1019k: nach dem Tod von Lord 6 bis zu 14 Assassinen "ohne Ziel, alle gefaehrlich" - trotzdem wurde jeder Tote
# ersetzt, ab 12 Wartenden lief der Stapel los): nicht werben, solange mindestens A_OHNE_ZIEL_MAX ohne Ziel sind
A_OHNE_ZIEL_MAX = 2
STEIN_LOS_GOLD = 120     # 19.10. (1019g): ab so viel freiem Gold Stein fuer die Kaserne kaufen (5er-Los, Kauf ~14 je Stein, L65)
PRODUKTION = False       # 19.10. (Daniel: eigene Waffenproduktion statt nur Markt) - produktion=ja, nur mit weg=feldzug
PRODUKTION_FENSTER = 10000   # Ticks, in denen die Kette 30 Kaempfer liefern soll (bestimmt die Zahl der Betriebe)
BIER = False             # 19.10. (Daniel: Bierbeliebtheit - Hopfen, Brauerei, Schenke) - bier=ja, nur mit weg=feldzug
STUFEN = []              # streitkolben=50,100: gestufte Ziele in EINEM Lauf (Daniel 11.10. 14:28)
ZWISCHENZIEL = False     # solange ein spaeteres Ziel folgt: im Endspiel nie abreissen
ZUSCHAU_TEMPO = 0        # ab dem ersten Lord-Angriff dieses Spieltempo (0 = bleibt; Daniel 11.10. 15:46 "ich will zuschauen")
KERNWEG = False          # 08.11. (P5, B-157): kernweg=ja - Assassinen-Befehle ueber den Rust-Kern statt ueber logik.lua (noch nicht im Spiel erprobt)
_kernweg = None          # geoeffneter Kernweg; False = Kern nicht bereit, bleibt beim Modul
KETTE = None             # B-182 Kettenpruefung je Befehl (micro/chain_audit.ChainAudit), setzt phase2
_kernweg_runde = 0


def kernweg_senden(liste, assassinen, ereignis, folge=None, routen=None):
    """Legt die Assassinen-Befehle dieser Runde in den Auftragsring des Kerns und gibt zurueck, was ans Modul gehen muss.
    Ohne bereiten Kern (Fassung mit Aufbau 4) bleibt alles beim Modul - einmal gemeldet, die Partie laeuft normal weiter."""
    global _kernweg, _kernweg_runde
    from selfaware.execution import kernweg as KW
    from selfaware.game.ucp.befehl import SPIEL
    if _kernweg is None:
        _kernweg = KW.oeffnen(SPIEL, plaetze=(SP,)) or False  # B-184: SamurAIs Platz, nicht der des Menschen
        if _kernweg and KETTE is not None:
            _kernweg.beobachter = KETTE
        ereignis.append("KERNWEG: " + ("Kern bereit, Assassinen-Befehle gehen ueber den Auftragsring" if _kernweg else "Kern nicht bereit, Befehle bleiben beim Modul"))
    if not _kernweg:
        return liste
    _kernweg.aufraeumen(assassinen)
    rest = _kernweg.senden(liste) if liste else []
    # #359 (Daniel 16.11.2026 00:09: Assassinen "laufen eine strecke, stoppen dann wieder ohne beim ziel zu sein"; Probe 4: je Wegpunkt
    # ein Laufbefehl pro Lenker-Runde, ~230 Takte Stillstand je Wegpunkt): an den Lauf zum ersten Wegpunkt haengt der Lenker die weiteren
    # Wegpunkte und den Angriff aufs Gebaeude - der Kern gibt den naechsten Schritt im Takt der Ankunft (Kette, S159)
    if routen and _kernweg.kann_ketten:
        for b in liste or ():
            c = b.get("angriff") or {}
            if "lauf" not in c:
                continue
            for n in c.get("einheiten") or ():
                r = routen.get(n)
                if r and r.get("punkte") and tuple(r["punkte"][0]) == tuple(c["lauf"]):
                    # 16.11.2026: die Bereitstellung vor dem Lord (assassinen.bereit_routen) hat kein Gebaeude am Ende - nur die Wegpunkte
                    _kernweg.kette(n, [tuple(q) for q in r["punkte"][1:]], ("gebaeude", r["gebaeude"]) if r.get("gebaeude") is not None else None)
    # #359 (Daniel 15.11.2026 23:07): Folgeziele - faellt das angegriffene Gebaeude, greift der Kern im selben Takt das naechste an
    if folge and _kernweg.kann_folge:
        lebend = set(assassinen)
        for n, (gn, ziel) in sorted(folge.items()):
            if n in lebend:
                _kernweg.folge(n, gn, ziel)
        for n in [n for n in _kernweg.folge_gesendet if n not in folge and n in lebend]:
            _kernweg.folge(n, 0, 0)    # kein Folgeziel mehr - im Kern loeschen
    _kernweg_runde += 1
    if _kernweg_runde % 50 == 0:
        ereignis.append(_kernweg.bericht())
    return rest
GEGNER_ERWARTET = ""     # KI-Ordnername (z.B. Nomade): Gegner beim Start gegen dessen character.json pruefen
ANGRIFF_AB = 0           # ab so vielen Streitkolbenkaempfern alle auf den feindlichen Lord (0 = nie; Nomade 11.10.)
LORD_SCHUTZ_BIS = 9600   # Daniel 11.10. 16:41: der gegnerische Lord nimmt im ersten Spieljahr keinen Schaden
NOTWERBUNG = False       # 12.10.: Soeldnerposten + Nachwerben bei Gegnern im eigenen Gebiet (Schalter notwerbung=ja)
KORNRING = True          # 18.10. (Daniel: "bau den Kornspeicher ein bis auf die Ecken" wie der Nomade): kornring.py, Schalter kornring=nein
GRUBEN = True            # 18.10. (Daniel 23:07 "4 Holz ist sehr wenig, wenn es einem Assassinen das Leben nimmt"): Schalter gruben=nein
GRABEN = True            # 19.10. (Daniel 10:31 "gerne"): Burggraben 1 Feld Abstand um den Kornspeicher, Schalter graben=nein
FALLEN = True            # 19.10. (Daniel 11:00 "Holzfalle dahin, wo etwas ein Angriffsziel bekommt"): fallenwache.py, fallen=nein
ENDSPURT = True          # 19.10. (Daniel 16:49/16:51/16:57): endspurt.py - Wirtschaft verloren -> alles auf den Lord, endspurt=nein
RAIDS = True             # 19.10. (Daniel 16:49/16:57): raids.py - Sklaven-Brandtrupp und Reiterjagd, raids=nein
NEUBAU_SICHER = True     # 19.10. (Punkt 4, Daniel 16:57): gefahrenzone.py - Betriebe nur ausserhalb frischer Verluste, neubau_sicher=nein
HUNGER_BELIEBT = 9500    # 19.10.: unter 95,00 Beliebtheit bei Nahrung 0 kauft der Hunger-Notkauf (1018l: 100 -> 92,5 in 1.500 Ticks ohne Nahrung)
APFEL_LOS_GOLD = 40      # 5 Aepfel kaufen (L65: Kauf 8 Gold je Apfel)
HUNGER_LOSE = 3          # 19.10.: hoechstens so viele 5er-Lose je Runde (Startwert; 30 Leute bei doppelten Rationen essen ~6 je 1.000 Ticks)
from selfaware.services.gefahrenzone import R as GZ_R, TICKS as GZ_TICKS
from selfaware.strategy.endspurt import HOLZ_BLEIBT as ES_HOLZ_BLEIBT, schwertkaempfer as es_schwertkaempfer, SCHWERT as ES_SCHWERT, NICHT_NAHRUNG as ES_NICHT_NAHRUNG
SOELDNER_GOLD = {70: 60, 71: 5, 72: 12, 73: 70, 74: 75, 75: 100, 76: 125}   # gemessen 12.10. 00:04 (L63, Ascension)
STUFE2_BELIEBT = "halten"  # nach dem ersten Ziel: "hoch" = Beliebtheit auf 90 (mehr Zuzug), "halten" = 50 + Rand
NAHRUNG_AUSBAU = "nein"  # Lernkreis: fehlt Nahrung fuer doppelte Rationen, eine Apfelplantage mehr je Woche (Lauf s25/1)
KAUSAL_HORIZONT = 16000  # 12.10.: Kausalmodell rechnet Ertraege bis jetzt + so viele Ticks (Schalter kausal_horizont)
HEER_ANTEIL = 0.0        # B-132: Anteil jedes Gold-Zuwachses fuer die Heereskasse (Schalter heer_anteil, 0 = aus)
DECKUNG_SOLL = 0         # B-129: so viele Schleuderer decken die Brand-Sklaven (Schalter deckung_soll, 0 = aus)
VORSTOSS = False         # B-172: frueher Vorstoss der Schuetzen (vorstoss.py), Schalter vorstoss=ja
VORSTOSS_BIS = 15000     # B-172: bis zu diesem Takt, danach sind die Schuetzen wieder frei (Schalter vorstoss_bis)
# B-177: Welche Arten von Einheiten duerfen rekrutiert werden? bestellung=raid laesst Angriff und Verteidigung nicht werben
BESTELLUNG = Bestellung()
# B-176: welche Klasse je Modul laeuft (Aufstellung, "versionen"). Die import-Zeilen der heutigen Klassen bleiben stehen: Die Code-Kennung folgt ihnen.
STECK = AF.Steckplaetze()
RAID_REIHENFOLGE = RB.REIHENFOLGE   # B-179: Schalter raid_reihenfolge, gilt fuer die Bestellung mit Kasse
OHNE_ANGRIFF = False                # B-179: Schalter ohne_angriff=ja, Raid und Bierkette laufen ohne Feldzug
SKLAVEN_SOLL = REITER_SOLL = None   # B-176 Scaling: Schalter sklaven_soll, reiter_soll; ohne Schalter die Startwerte in raids.py
_SKLAVEN_BASIS = {"soll": None}     # Kern 89: Untergrenze des Sklaven-Solls (Startschalter bzw. raids.py) - darueber entscheidet der Bedarf des Kerns


def _sklaven_nach_bedarf(RA, L, t):
    """Kern 89 (Daniel 18.11.2026 22:59 "Ja, so bauen"): Sklaven nach Bedarf des Kern-Verteilers - Soll = vorhandene + offene unbewachte Ziele
    ohne freie Einheit (gruppe_bedarf_24.txt; die Sklaven laufen in der Gruppe der Speertraeger mit), nie unter dem Startschalter. Setzt
    RA.SKLAVEN_SOLL; gibt die Ereigniszeile zurueck, wenn sich das Soll aendert"""
    from selfaware.baukasten import gruppenplan as GP_k
    from selfaware.baukasten import raid as RB_k
    from selfaware.game.ucp.befehl import SPIEL as SPIEL_k
    from selfaware.micro.tasks import nahkampf as NK_k

    if _SKLAVEN_BASIS["soll"] is None or RB_k.SPEERTRAEGER not in NK_k.KERN_GRUPPE:
        return []
    ist = sum(1 for e in L.values() if e.get("besitzer") == SP and e.get("typ") == RA.SKLAVE and e.get("leben", 1) > 0)
    soll, offen = GP_k.sklaven_soll(_SKLAVEN_BASIS["soll"], ist, os.path.join(SPIEL_k, "ucp", "villagestudio", "gruppe_bedarf_%d.txt"
                                                                              % RB_k.SPEERTRAEGER), t)
    if soll == RA.SKLAVEN_SOLL:
        return []
    zeile = "SKLAVEN NACH BEDARF: Soll %d -> %d (%d vorhanden, %s offene unbewachte Ziele)" % (RA.SKLAVEN_SOLL, soll, ist, offen)
    RA.SKLAVEN_SOLL = soll
    return [zeile]
AUSWEICHEN = False         # B-174, B-178: Vorstoss und Brandtrupp weichen unter Beschuss ueber den Rust-Kern aus (Schalter ausweichen=ja)
_zickzack_gemeldet = False


# S158 (Daniel 15.11.2026 01:13 "warum nicht einfach einbauen und schauen obs klappt"; 01:10 "er sollte doch sofort reagieren
# koennen"): jede Lenker-Schleife steuert die Einheiten (Waechter, Assassinen, Raid, Wegfuehrung, Kern); die Wirtschaft rechnet nur,
# wenn seit ihrem letzten Lauf WIRTSCHAFT_TAKTE vergangen sind - so oft wie bisher (Partie 26: Median 169,5 Takte zwischen zwei
# Lenker-Runden, gerundet). Mit Streitkolben (Feldzug, Heer) greifen Wirtschaft und Heer ineinander - dort bleibt jede Runde voll.
# Schalter schnelle_steuerung=nein: jede Schleife rechnet alles wie bisher
SCHNELLE_STEUERUNG = True
WIRTSCHAFT_TAKTE = 170
# S162 (Daniel 15.11.2026 01:50 "ich will den gegnerischen lord so schnell und erbarmungslos wie moeglich killen", auf die Frage, wann der
# Schlussangriff beginnt): die Assassinen greifen den Lord an, sobald ihre Rechnung reicht (LORD_SPAETESTENS 0) - auch mit Feldzug oder
# ohne_angriff, wo ihr Lord-Angriff bisher aus war (lord_aus); fehlen dafuer Assassinen, wird trotz wartender nachgeworben; die Raid-
# Nahkaempfer gehen mit. Die Lord-Sperre bis lordschutz.BIS bleibt. Schalter lord_sofort=nein = wie bisher
LORD_SOFORT = True
# S165 (Daniel 15.11.2026 02:04 "bau ein, dass der lenker das gold selbst ins heer steckt"; Partie 29: 5.437 Gold lagen brach bei 14-16
# Kaempfern, 70 Jaegerhuetten): Gold ueber Ruecklage + HEER_GOLD_RAND wird je Wirtschaftsrunde zu Assassinen - so viele, wie Bauern am
# Feuer stehen. Schalter heer_ueberschuss=nein = wie bisher
HEER_UEBERSCHUSS = True
# S170 (Daniel 15.11.2026 11:29/11:44: "alle sichtbaren Ressourcen nutzen, also alle Steinbrueche und Eisenminen" - "immer erst die, wo
# der Laufweg am wenigsten Zeit braucht ... dann die weiter weg bis zur ganzen Karte", "bewusst keine Anzahl"): EIN Entscheider fuer
# Steinbrueche und Eisenminen (macro/rohstoffe.py); Kausalmodell, Planer und Steinpflicht bauen sie dann nicht mehr. rohstoffe=nein = wie bisher
ROHSTOFFE_ALLE = True
_RP = None                 # S170: Rohstoffpflicht der Partie
RAID_KERN = True           # S155 (Daniel 15.11.2026 00:20 "Ja, Kern bauen"): Raid-Befehle ueber den Kern; raid_kern=nein = nur ueber das Modul
_raid_kern_gemeldet = False


def steuer_zeile(takte, letzte=100):
    """S158: wie oft die Einheiten Befehle bekommen - Takte zwischen zwei Steuerschleifen (Median der letzten `letzte`)."""
    t = takte[-letzte - 1:]
    d = sorted(b - a for a, b in zip(t, t[1:]) if b >= a)
    if not d:
        return "STEUERUNG: noch keine zwei Schleifen"
    return "STEUERUNG: %d Schleifen, Takte zwischen zwei Schleifen (letzte %d): Median %s, groesster %d" % (
        len(takte), len(d), d[len(d) // 2] if len(d) % 2 else (d[len(d) // 2 - 1] + d[len(d) // 2]) / 2, d[-1])


def raid_kern(wegf, runde, ereignis):
    """S155: Holt den Kern fuer die Befehle des Nahkampf-Raids (wegfuehrung.KERN_ZWECKE). Sein Speicher entsteht erst im laufenden Spiel, darum
    je Runde ein Versuch, bis er bereit ist; ein Kern unter Version KL.DURCHSETZEN_AB kennt das Durchsetzen nicht - dann bleibt alles beim Modul."""
    global _raid_kern_gemeldet
    if not RAID_KERN or wegf is None:
        return
    from selfaware.game import kern_leitung as KL_r
    if wegf.kern is not None:
        if runde % 50 == 0:
            ereignis.append("RAIDKERN: " + wegf.kern.bericht())
        return
    from selfaware.execution import kernweg as KW
    from selfaware.game.ucp.befehl import SPIEL
    k = KW.oeffnen(SPIEL, auftraggeber=KW.RAID, mindestens=KL_r.DURCHSETZEN_AB, plaetze=(SP,))
    if k is not None:
        k.beobachter = KETTE
        wegf.kern = k
        ereignis.append("RAIDKERN: Kern bereit - die Befehle des Nahkampf-Raids gehen ueber den Auftragsring, Laufbefehle wiederholt er im Kampf")
    elif not _raid_kern_gemeldet:
        ereignis.append("RAIDKERN: Kern nicht bereit oder aelter als Version %d - die Raid-Befehle gehen ans Modul" % KL_r.DURCHSETZEN_AB)
        _raid_kern_gemeldet = True


def ausweichen_kern(teile, ereignis):
    """B-174, B-175: Holt den Kern fuer den Zickzack, je Teil (Vorstoss, Brandtrupp) einen eigenen Auftraggeber. Sein gemeinsamer
    Speicher entsteht erst im laufenden Spiel, darum je Runde ein Versuch; solange er nicht bereit ist, laeuft alles gerade wie ohne Schalter."""
    global _zickzack_gemeldet
    from selfaware.execution import kernweg as KW
    from selfaware.game.ucp.befehl import SPIEL
    bereit = False
    for teil, auftraggeber in teile:
        if teil is not None:
            teil.kern = KW.oeffnen(SPIEL, auftraggeber=auftraggeber, plaetze=(SP,))
            bereit = teil.kern is not None
    if bereit:
        ereignis.append("AUSWEICHEN: Kern bereit")
    elif not _zickzack_gemeldet:
        ereignis.append("AUSWEICHEN: Kern noch nicht bereit, solange gerade")
    _zickzack_gemeldet = True
KAUSAL_SPAREN = True     # B-122: Kausalmodell spart fuer seinen besten Betrieb (Schalter kausal_sparen=nein = altes Verhalten)
OFFENES_ENDE = False     # B-123: ziel_tick=offen (Partie gegen einen Menschen) - Kausalmodell rechnet mitlaufend
KAUSAL_RUNDEN = 3        # 19.10.: der Kausal-Planer entscheidet nur jede so vielte Runde (Rechenzeit, Bauen vertraegt 1 s)
ZIEL_TICK = 9400         # Zieltick, bis zu dem das Kausalmodell Ertraege rechnet (unter 1 Jahr = 9.600, Endspiel davor)
                         # 07.10.: Lernkreis setzt ihn auf das gemessene Ende der besten Strategie; gilt auch fuer den Planer
                         # (vorher Planer bis bis_tick=13.000, Kausal bis 9.400 - zwei Zeitraeume fuer dieselbe Frage)

def v16_holzfaeller(plan):
    """Plan-Holzfaeller nach Abstand zum neuen Lager, ohne die jenseits von HF_MAX."""
    if not V14:
        return list(plan["holzfaeller"])
    lg = BASIS_LAGER if UMZUG == "nein" else V14_PLAN["lager"]      # E2: Lager bleibt am Bergfried
    m = (lg[0] + 3, lg[1] + 3)
    ab = lambda p: max(abs(p[0] + 1 - m[0]), abs(p[1] + 1 - m[1]))
    return [p for p in sorted(plan["holzfaeller"], key=ab) if HF_MAX is None or ab(p) <= HF_MAX]
STEIN_ZUERST = False     # v15: Planer baut nichts mit Arbeitern, bis beide Steinbrueche + Joche besetzt sind
# Lager (89,270) statt (87,268) (v15, 22:45): die Steinbrueche legen ihre Steinhaufen (Typ 21) selbst daneben - gemessen
# bei (87,267) und (87,276); (87,268) war damit belegt, die Platzkarte von Tick 0 kannte die Haufen nicht. (89,270) ist
# laut Platzkarte bei Tick 1.650 frei und liegt 1 Feld neben beiden Haufen (kurzer Ochsenweg).
V14_PLAN = {"brueche": [(80, 265), (80, 271)], "joche": [(87, 263), (87, 275)],
            "joche_zwei": [(85, 259), (87, 269)], "lager": (89, 270),
            "erweiterung": [(89, 265), (94, 265)],
            "hoefe": [(172, 297), (181, 279), (169, 307), (187, 250), (187, 240), (187, 230),
                       (197, 229), (192, 219), (209, 221), (217, 206), (168, 186), (180, 176)],
            "gerberei": (175, 291),
            "waffenlager": (176, 286)}
V14_GROESSE = {20: 6, 4: 2, 10: 5, 33: 10, 16: 4, 11: 4}
V14_STEIN_BIS, V14_LAGER_BIS, V14_UMZUG_AB = 500, 800, 650   # Fruehabbruch-Marken; Startholz ist ab ~650 komplett da

def hofplaetze_live(kern, r=45):
    """19.10.: Kuhhof-Plaetze vom Spiel (plaetze_live fuer Typ 33) - ersetzt die feste Platzkarte der Grumpy-Karte."""
    return plaetze_live(33, kern, r)


def plaetze_live(typ, kern, r=45):
    """19.10. (Daniel: "hartkodiert - die KI soll egal welche Map, egal welche Umgebung agieren koennen"): Bauplaetze fuer typ
    vom Spiel selbst - Modulbefehl platzkarte (Bauregeln des Spiels je Feld) im Rechteck um kern, nicht ueberlappend, die
    naechsten zuerst."""
    g = NACH_TYP[typ]
    x0, y0 = max(1, kern[0] - r), max(1, kern[1] - r)
    x1, y1 = min(398, kern[0] + r), min(398, kern[1] + r)
    befehl({"platzkarte": {"spieler": SP, "mapper": g["mapper"], "groesse": g["b"], "x0": x0, "y0": y0, "x1": x1, "y1": y1}},
           120.0, bis="PLATZKARTE")
    zeilen = open(os.path.join(ABZUG, "platzkarte.txt"), encoding="utf-8").read().splitlines()
    gut = sorted(((x0 + i, y0 + j) for j, z in enumerate(zeilen[1:]) for i, c in enumerate(z) if c == "+"),
                 key=lambda q: max(abs(q[0] + g["b"] // 2 - kern[0]), abs(q[1] + g["b"] // 2 - kern[1])))
    aus = []
    for q in gut:
        if all(abs(q[0] - o[0]) >= g["b"] or abs(q[1] - o[1]) >= g["b"] for o in aus):
            aus.append(q)
    return aus


def produktions_hofplaetze(anzahl=None, kern=None):
    """Beliebig viele nicht ueberlappende Kuhhof-Plaetze aus der echten Platzkarte, die kuerzesten zuerst.
    Die alte feste Liste begann 70+ Felder vom Eisenlager entfernt; mit dem einzigen erlaubten Waffenlager machte das
    entweder die Gerber- oder die Schmiedewege unbrauchbar. Der echte Bauversuch verwirft spaeter belegte Stellen."""
    if not V14:                          # 19.10.: jede andere Karte - Plaetze vom Spiel
        aus = hofplaetze_live(kern or BERGFRIED)
        return aus[:anzahl] if anzahl is not None else aus
    from selfaware.macro.farmen_mischen import lies_karte
    fest = list(V14_PLAN["hoefe"])
    karte = lies_karte(os.path.join(D, "platzkarte_kuehe_Basis_ganz.txt"))
    kern = kern or (V14_PLAN["lager"][0] + 3, V14_PLAN["lager"][1] + 3)
    kandidaten = sorted(karte | set(fest),
                        key=lambda p: max(abs(p[0] + 5 - kern[0]), abs(p[1] + 5 - kern[1])))
    aus = []
    for p in kandidaten:
        if all(abs(p[0] - q[0]) >= 10 or abs(p[1] - q[1]) >= 10 for q in aus):
            aus.append(p)
            if anzahl is not None and len(aus) >= anzahl:
                break
    if anzahl is not None and len(aus) < anzahl:
        raise RuntimeError("nur %d nicht ueberlappende Kuhhof-Plaetze fuer Zielbedarf %d" % (len(aus), anzahl))
    return aus


def hofvorrat_erschoepft(soll, gebaut, offen, orte, verworfen):
    """Nur dann laut scheitern, wenn jeder produktive Kartenplatz gebaut, bestellt oder echt abgelehnt wurde."""
    return gebaut + offen < soll and len(verworfen) + gebaut + offen >= len(orte)

def v14_sperrflaechen():
    """Rechtecke (x0, y0, x1, y1), die Planer und Wirtschaft nicht bebauen duerfen (1 Feld Rand)."""
    p, r = V14_PLAN, []
    for typ, orte in ((20, p["brueche"]), (4, p["joche"] + p["joche_zwei"]), (10, [p["lager"]] + p["erweiterung"]), (33, p["hoefe"]),
                      (16, [p["gerberei"]]), (11, [p["waffenlager"]])):
        b = V14_GROESSE[typ]
        r += [(x - 1, y - 1, x + b, y + b) for x, y in orte]
    if STEIN_MAX:
        r += [(x - 1, y - 1, x + 9, y + 6) for x, y in E4_BRUECHE]     # Steinbruch 6x6 + Haufen/Joch rechts daneben
    return r

def steht_bei(G, typ, ort, r=1):
    return [n for n, g in G.items() if g["besitzer"] == SP and g["typ"] == typ and max(abs(g["x"] - ort[0]), abs(g["y"] - ort[1])) <= r]

def wohnraum_fehlt(st, G):
    """Daniel 23:21 "du baust Haeuser ohne Ende ohne Grund": eine Huette bringt nur etwas, wenn es fuer den neuen Bauern
    Arbeit gibt. Bedarf = offene Arbeitsplaetze - Bauern am Feuer (die koennen sofort arbeiten). Huette, wenn Bedarf + 2
    (Spawnzeit, Daniel 23:10 Punkt 3) groesser ist als der freie Wohnraum. Vorher: "weniger als 6 frei" -> Schleife aus
    Huetten, untaetigen Bauern und neuen Huetten."""
    offene = sum(max(0, ARBEITER_JE.get(g["typ"], 0) - (BUCH.hat.get(n, 0) if BUCH is not None else 0))
                 for n, g in G.items() if g["besitzer"] == SP)
    # 23:27 (Lernlauf 3: Wohnraum 83 % der Zeit voll): ohne untaetige Bauern immer 2 Plaetze Wachstum frei halten - sonst
    # warten Huetten auf Arbeit und Arbeit (Vollbeschaeftigung) auf Bauern, und nichts waechst
    feuer = st.get("feuer", 0)
    return feuer < 2 and max(0, offene - feuer) + 2 > st.get("platz", 0) - st.get("leute", 0), offene

def haufen_hat_stein(G, q):
    """Liegt auf dem Steinhaufen (Verbund) des Steinbruchs bei q schon Stein?"""
    n = steht_bei(G, 20, q)
    if not n:
        return False
    h = G.get(G[n[0]].get("verbund") or -1)
    return bool(h and (h.get("vorrat") or 0) > 0)

def stein_joche(G):
    """Joche der beiden Steinbrueche ueber ihre echten Haufen zaehlen. Die Joche sind nicht fest einem Bruch
    zugeordnet; entscheidend ist, dass vier erreichbare Abholer bei den Haufen stehen."""
    haufen = []
    for q in V14_PLAN["brueche"]:
        nr = steht_bei(G, 20, q)
        h = G.get(G[nr[0]].get("verbund") or -1) if nr else None
        haufen.append((h["x"], h["y"]) if h else (q[0] + 7, q[1] + 2))
    return [(n, g) for n, g in G.items() if g["besitzer"] == SP and g["typ"] == 4
            and any(max(abs(g["x"] - x), abs(g["y"] - y)) <= 12 for x, y in haufen)]

E4_BRUECHE = [(61, 213), (72, 210), (84, 206)]   # zweites Steinfeld (61,212), 57 Felder vom Lager - 3 passen (Platzkarte Tick 0)

def v14_steinpflicht(st, G, wirt, mehr_stein=True):
    """Beide Steinbrueche, dann beide Joche, genau an ihren Plaetzen (Umkreis 0), sobald das Holz reicht - vor allem
    anderen in der Runde. Was noch fehlt, liegt als Ruecklage in wirt.extra (Planer, Huetten, Holzfaeller halten es frei).
    E4 (Daniel 23:03 "so viele Steinbrueche wie geht"): danach die 3 vom zweiten Steinfeld, je mit Joch daneben."""
    ev, holz, offen = [], st.get("holz", 0), 0
    if JOCH_NACH_STEIN:
        # v18 (Daniel 23:10: "erst Steinbrueche, dann Ochsen, auch wenn Holz fuer Ochsen da ist ... Ochsen erst, wenn Stein
        # produziert wird"): Joch i erst, wenn Steinbruch i steht UND auf seinem Steinhaufen (Verbund) Stein liegt
        auftraege = [(20, q, 0, False) for q in V14_PLAN["brueche"]]
        for q, j1, j2 in zip(V14_PLAN["brueche"], V14_PLAN["joche"], V14_PLAN["joche_zwei"]):
            # 23:51 (Daniel: "der Timer zwischen Steinbruch und Ochsenjoch stimmt noch nicht"): Joch, sobald der Steinbruch voll
            # BESETZT ist - der Ochsentreiber bekommt dann den naechsten Bauern und laeuft fast gleichzeitig mit den Steinmetzen
            # (gleicher Weg ~1.200 Ticks); nach "erster Stein" kam er ~1.200 Ticks zu spaet
            q_nr = steht_bei(G, 20, q)
            besetzt = bool(q_nr) and BUCH is not None and BUCH.hat.get(q_nr[0], 0) >= ARBEITER_JE[20]
            if besetzt or haufen_hat_stein(G, q):
                # Diese vier exakten Stellen haben im Volltest 145 produzierte und 144 abgeholte Steine geschafft.
                # Spielraum waere hier falsch: er kann ein Joch in den Gang Haufen -> Lager verschieben.
                auftraege += [(4, j1, 0, False), (4, j2, 0, False)]
    else:
        auftraege = [(20, q, 0, False) for q in V14_PLAN["brueche"]] + \
                    [(4, j, 0, False) for j in V14_PLAN["joche"] + V14_PLAN["joche_zwei"]]
    if STEIN_MAX and mehr_stein:
        for q in E4_BRUECHE:
            auftraege += [(20, q, 0, False)]
            if steht_bei(G, 20, q):
                auftraege += [(4, JO.mitte(JO.haufen(q)), 6, False, JO.sperre(JO.haufen(q)))]    # S168: am Haufen, mit Abstand
    for typ, ort, r, schon_gezaehlt, *sperre_a in auftraege:
        if (not schon_gezaehlt and steht_bei(G, typ, ort, 1 if r == 0 else r)) or BUCH.offen_bei(typ, ort, 2 if r == 0 else r):
            continue
        k = kosten_spiel(typ)["holz"]
        if holz >= k:
            o = baue_schnell(typ, ort[0], ort[1], r, zweck="Steinpflicht", frei_von=sperre_a[0] if sperre_a else ())
            ev.append("PFLICHT %s bei %s gesendet: %s (Holz %d)" % (NACH_TYP[typ]["name"], ort, o, holz))
            if o:
                holz -= k
                continue
        offen += k
    wirt.extra = {"holz": offen, "gold": 0}
    return ev

def stein_pflicht(st, G, wirt, plan, anzahl):
    """B-125 (Daniel 19.10. 23:32 "am Anfang noch zwei Steinbrueche"; L147): ohne v14 baute nur die Eroeffnung einen
    Steinbruch - scheiterte er, nie wieder. Jetzt jede Runde: bis `anzahl` Steinbrueche am Steinplatz des Plans stehen (Umkreis
    STEIN_UMKREIS), wird der naechste gesendet, sobald das Holz reicht; bis dahin liegt sein Holz als Ruecklage in wirt.extra
    (Kausalmodell, Planer und Huetten halten es frei). Je stehendem Steinbruch ein Joch daneben; mehr Ochsen ruestet
    "OCHSE NACHGERUESTET" nach, sobald der Steinhaufen waechst."""
    ev, holz, offen = [], st.get("holz", 0), 0
    q = tuple(plan["stein"]["steinbruch"])
    brueche = steht_bei(G, 20, q, STEIN_UMKREIS)
    bestellt = sum(1 for a in BUCH.offen if a["typ"] == 20 and max(abs(a["ort"][0] - q[0]), abs(a["ort"][1] - q[1])) <= STEIN_UMKREIS)
    if len(brueche) + bestellt < anzahl:
        k = kosten_spiel(20)["holz"]
        if holz >= k:
            o = baue_schnell(20, q[0], q[1], STEIN_UMKREIS, zweck="Steinpflicht")
            ev.append("STEINPFLICHT Steinbruch %d von %d bei %s gesendet: %s (Holz %d)" % (len(brueche) + bestellt + 1, anzahl, q, o, holz))
            holz -= k if o else 0
        else:
            offen += k
    for n in brueche:
        g = G[n]
        if steht_bei(G, 4, (g["x"], g["y"]), 12) or BUCH.offen_bei(4, (g["x"], g["y"]), 12):
            continue
        k = kosten_spiel(4)["holz"]
        if holz >= k:
            o = baue_joch((g["x"], g["y"]), zweck="Steinpflicht Joch")      # S168
            ev.append("STEINPFLICHT Joch am Steinbruch Nr %s gesendet: %s (Holz %d)" % (n, o, holz))
            holz -= k if o else 0
        else:
            offen += k
        break                                  # je Runde hoechstens ein Joch
    wirt.extra = {"holz": offen, "gold": 0}
    return ev

class LederKette:
    """v14: eigenes Leder statt 2 Lose (320 Gold) - Bewertungskette 22:03: netto ~80, spart 320.
    Stufe 0: warten bis das B-Seasoning steht -> 2 Milchviehhoefe (7 H 15 G je Hof).
    Stufe 1: Gerberei (15 H 3 S 75 G), sobald beide Hoefe bestaetigt stehen und der Bestand reicht.
    Stufe 2: Waffenlager (5 H) erst, wenn die erste Kuh da ist (Daniel B13: nicht frueher als noetig) - vor dem
             ersten Leder (Gerber braucht ~1.550 Ticks je Kuh).
    Jeder Bau ueber baue_schnell -> Auftragsbuch; genau an den Plaetzen (Umkreis 2, Plaetze sind gesperrt)."""

    def __init__(self, marken):
        self.marken = marken

    def schritt(self, st, G, wirt):
        ev, p, t = [], V14_PLAN, st.get("t", 0)
        if wirt.B_offen:
            return ev
        R = wirt.ruecklage(G)
        habe = {w: st.get(w, 0) - R.get(w, 0) for w in ("holz", "stein", "gold")}
        reicht = lambda typ: all(habe[w] >= kosten_spiel(typ).get(w, 0) for w in habe)
        def bau(typ, ort):
            if steht_bei(G, typ, ort, 2) or BUCH.offen_bei(typ, ort) or not reicht(typ):
                return
            o = baue_schnell(typ, ort[0], ort[1], 2, zweck="v14 Leder")
            ev.append("LEDER %s bei %s gesendet: %s (Holz %d, Stein %d, Gold %d)" % (
                NACH_TYP[typ]["name"], ort, o, st.get("holz", 0), st.get("stein", 0), st.get("gold", 0)))
            if o:
                for w in habe:
                    habe[w] -= kosten_spiel(typ).get(w, 0)
        for h in p["hoefe"]:
            bau(33, h)
        hoefe = sum(1 for h in p["hoefe"] if steht_bei(G, 33, h, 2))
        if hoefe == 2:
            bau(16, p["gerberei"])
        if steht_bei(G, 16, p["gerberei"], 2) and st.get("T51", 0) >= 1:
            bau(11, p["waffenlager"])
        for name, ok in (("erste Kuh", st.get("T51", 0) >= 1), ("beide Hoefe", hoefe == 2),
                         ("Gerberei steht", bool(steht_bei(G, 16, p["gerberei"], 2)))):
            if ok and name not in self.marken:
                self.marken[name] = t
                ev.append("MARKE %s bei Tick %d" % (name, t))
        return ev

def ruestung_kaufen(st, G, wirt, ausbau, ziel, marken):
    """v2 (Daniel 06.10. 21:05: erst maximale Wirtschaft, den Rest kaufen): Waffenlager + Kaserne weit weg (B3), Keulen und
    Leder in 5er-Losen am Markt kaufen, sobald das Gold ueber der Ruecklage reicht, und anwerben (20 Gold, Bauer am Feuer).
    Keine eigenen Werkstaetten - das ist v3."""
    aus = []
    if not BESTELLUNG.darf("angriff"):
        return aus
    eig = {n: g for n, g in G.items() if g["besitzer"] == SP}
    waf = [n for n, g in eig.items() if g["typ"] == 11]
    kas = [n for n, g in eig.items() if g["typ"] == 9]
    rl = wirt.ruecklage(G)
    # Daniel 21:07 (Bild v2, Tick ~2.600): "macht keinen Sinn, so frueh eine Waffenkammer zu bauen, die hat jetzt keinen
    # Wert, bevor nicht Waffen reinkommen" - Waffenlager und Kaserne erst, wenn das Gold fuer das erste Los Keulen + Leder
    # + Anwerben ueber der Ruecklage liegt; gekauft wird in der Runde danach.
    erstes_los = LOS_PREIS[21] + LOS_PREIS[23] + KAEMPFER_GOLD + rl["gold"]
    if st["gold"] >= erstes_los or (waf and kas):
        if not waf and st["holz"] >= 5 + rl["holz"]:
            aus.append("Waffenlager gesetzt %s (Gold %d)" % (baue_schnell(11, BERGFRIED[0] - 14, BERGFRIED[1] + 14, 25), st["gold"]))
        if not kas and st["stein"] >= 12 and not any(a["typ"] == 9 for a in (BUCH.offen if BUCH else [])):
            # 19.10. (1019h: am festen Platz Bergfried -16/+18 "kein Platz im Umkreis 30", 40 Versuche): am Lagerfeuer suchen
            aus.append("Kaserne gesetzt %s (Gold %d)" % (kaserne_am_feuer(G), st["gold"]))
        elif not kas and st["stein"] < 12 and st["gold"] - rl["gold"] >= STEIN_LOS_GOLD                 and st["t"] - globals().get("_STEIN_KAUF_T", -10 ** 6) >= 300:
            globals()["_STEIN_KAUF_T"] = st["t"]
            # 19.10. (1019g, Green Haven: kaum Stein auf unserer Seite, keine Kaserne - also kein einziger Streitkolben, waehrend
            # 1.163 Gold lagen): den Stein fuer die Kaserne am Markt kaufen (5er-Los, Spielbefehl 38: kaufen = 0, Stein = 4)
            befehl({"spielbefehl": {"nr": 38, "werte": [0, WAREN_NR["stein"]]}}, 1.0, bis="SPIELBEFEHL")
            aus.append("Stein fuer die Kaserne gekauft (5, Stein vorher %d, Gold %d)" % (st["stein"], st["gold"]))
    if not (waf and kas) or not [n for n, g in eig.items() if g["typ"] == 26]:
        return aus
    v = vorrat(SP)
    gold = st["gold"] - rl["gold"]
    for ware, name in ((21, "keule"), (23, "leder")):
        # Kipppunkt (Daniel 21:07 B12): ab hier hat das Militaer Vorrang - nicht mehr auf ausbau.braucht_gold warten
        # (v2: B-Plantagen die ganze Partie "offen" -> braucht_gold immer True -> bei bis zu 2.220 Gold nie gekauft);
        # die Ruecklage rl (B-Plantagen) ist oben schon abgezogen.
        if v.get(name, 0) == 0 and gold >= LOS_PREIS[ware] + KAEMPFER_GOLD:
            befehl({"spielbefehl": {"nr": 38, "werte": [0, ware]}}, 1.0, bis="SPIELBEFEHL")
            gold -= LOS_PREIS[ware]
            v[name] = 5
            aus.append("5 %s gekauft (%d Gold)" % (name, LOS_PREIS[ware]))
    werben = min(v.get("keule", 0), v.get("leder", 0), st.get("feuer", 0), max(gold, 0) // KAEMPFER_GOLD,
                 ziel - st.get("T26", 0))
    for _ in range(max(werben, 0)):
        befehl({"werbe": {"typ": 26, "gebaeude": kas[0]}}, 1.0, bis="WERBE")
    if werben > 0:
        aus.append("%d Streitkolbenkaempfer angeworben" % werben)
    for n in range(1, ziel + 1):
        if st.get("T26", 0) >= n and n not in marken:
            marken[n] = st["t"]
            aus.append("KAEMPFER %d bei Tick %d" % (n, st["t"]))
    return aus

def loewen_am_posten(L, G, posten, r=15):
    """19.10. (1018t: drei Loewen lagerten am Soeldnerposten, zwei frisch angeworbene Assassinen starben sofort): solange
    ein Loewe (Typ 45, Besitzer 0) r Felder am Posten steht, keine Assassine anwerben - die Loewenjagd raeumt zuerst."""
    g = G.get(posten)
    if not g:
        return False
    return any(e["typ"] == 45 and e["besitzer"] == 0 and max(abs(e["x"] - g["x"]), abs(e["y"] - g["y"])) <= r
               for e in L.values())

def kaserne_am_feuer(G):
    """Kaserne so nah wie moeglich am Lagerfeuer (Typ 55): die Bauern laufen vom Feuer zur Kaserne (v5: weit weg gebaut)."""
    feuer = next((g for g in G.values() if g["besitzer"] == SP and g["typ"] == 55), None)
    x, y = (feuer["x"] + 3, feuer["y"] + 3) if feuer else (BERGFRIED[0], BERGFRIED[1] + 6)
    return baue_schnell(9, x, y, 20)

_SPLITS = []
ZIEL_FAKTOR = 11930 / 9600.0      # Bestzeit v5 -> Ziel unter 1 Jahr (9.600 Ticks)

def bestzeit_split(tick_jetzt):
    """Fortschritt der Bestzeit (v5) beim letzten Tick <= tick_jetzt: Bilanz-Wert / Bedarf (BILANZ-Zeilen ihres Protokolls).
    v14: als Anteil statt in Gold - eigene Leder-Kette senkt den Bedarf um 2 Lose, kostet aber frueh ~150 (sonst bricht
    der absolute Vergleich einen Lauf ab, der in Wahrheit vorne liegt)."""
    if not _SPLITS:
        pfad = os.path.join(D, "haertetest_v5_20261006.txt")
        if os.path.exists(pfad):
            for z in open(pfad, encoding="utf-8", errors="replace"):
                m = re.match(r"\s*(\d+) \|.*BILANZ .*= (\d+) \| Bedarf (\d+)", z)
                if m:
                    _SPLITS.append((int(m.group(1)), int(m.group(2)) / float(max(1, int(m.group(3))))))
        _SPLITS.append((0, 0.0))
        _SPLITS.sort()
    frueher = [h for t, h in _SPLITS if t <= tick_jetzt]
    return frueher[-1] if frueher else None

_KOSTEN = {}

def kosten_aller(typ, ausbau):
    """Baukosten jeder Art (v4 21:25: KeyError 21 - der Steinhaufen fehlt in der Tabelle des Planers): erst der Planer,
    sonst einmal aus der Kostentabelle des Spiels (bauen.kosten), danach gemerkt."""
    if typ not in _KOSTEN:
        from selfaware.game.ucp.bauen import kosten
        _KOSTEN[typ] = ausbau.kosten_von(typ) if typ in ausbau.kosten else kosten(typ)
    return _KOSTEN[typ]

def abwanderer_zuerst(L):
    """Bei irgendeinem eigenen abwandernden Bauern keine neue Welle beginnen.

    Lauf 63/64 belegt den Verlust im Zustand 110. Das Lagebild-Feld ``arbeitsplatz`` ist hier kein Frei-Merkmal:
    Wartende am Feuer tragen die wechselnde Gebaeudenummer des Bergfrieds (im 50er-Lauf c war das 5). Zustand 109
    entsteht dagegen bei bereits angeworbenen Bauern und wird von euroRecruit selbst uebersprungen.
    """
    return any(e["besitzer"] == SP and e["typ"] == 1 and e.get("zustand") == 110 for e in L.values())


def anwerbewelle(st, L, marken, aus, kaserne, hoechstens):
    """Bis zu fuenf sichere, einzeln vom Spiel verarbeitete Befehle als eine bestaetigte Welle senden."""
    if hoechstens <= 0 or not BESTELLUNG.darf("angriff") or not werbung_freigegeben(st, marken, aus):
        return 0
    if abwanderer_zuerst(L):
        aus.append("ANWERBEN wartet: mindestens ein Bauer wandert gerade ab (Zustand 110)")
        return 0
    # ``hoechstens`` ist bereits durch den echten Feuerzaehler, Waffen, Gold und Restziel begrenzt. Das wechselnde
    # Arbeitsplatz-Feld aus dem Lagebild darf diese Spielzahl nicht noch einmal mit einer falschen Annahme filtern.
    menge = min(5, hoechstens)
    gesendet = 0
    for _ in range(menge):
        befehl({"werbe": {"typ": 26, "gebaeude": kaserne}}, 1.0, bis="WERBE")
        gesendet += 1
    werbung_gemerkt(st, marken, gesendet)
    aus.append("ANWERBEN Welle %d gesendet; Zielzahl %d" % (gesendet, st.get("T26", 0) + gesendet))
    return gesendet

def bilanz_schritt(st, L, G, ausbau, ziel, endspiel, runde, marken):
    """Daniel 21:21: komplette Tabelle - was ist drin, was kommt, was braucht man WIRKLICH - und dann abreissen und das
    Ziel erfuellen. Rechnung in bilanz.py; hier: Tabelle ins Protokoll, Endspiel ausfuehren, danach anwerben."""
    import selfaware.strategy.bilanz as BZ
    aus = []
    v = vorrat(SP)
    eig = {n: g for n, g in G.items() if g["besitzer"] == SP}
    kommt, behalten = 0, ()
    if V14:
        # eigenes Leder: naechste Kuh je Gerber = 3 Leder. Nimmt der Gerber die Kuh, faellt sie aus der Zaehlung, bevor
        # ihr Leder im Waffenlager ist -> Deckung (Leder + kommt + schon angeworben) ueber 1.600 Ticks (1 Gerber-Gang) glaetten
        gerber = len(steht_bei(G, 16, V14_PLAN["gerberei"], 2))
        deckung = v.get("leder", 0) + 3 * min(st.get("T51", 0), gerber) + st.get("T26", 0)
        hist = endspiel.setdefault("deckung", [])
        hist.append((st["t"], deckung))
        hist[:] = [(tt, d) for tt, d in hist if st["t"] - tt <= 1600]
        kommt = max(0, max(d for _, d in hist) - v.get("leder", 0) - st.get("T26", 0)) if gerber else 0
        if v.get("leder", 0) < ziel - st.get("T26", 0):
            behalten = (33, 16)                    # Hoefe + Gerberei liefern noch
    # Ein sofortiges Endspiel darf keine kuenftige Gerberlieferung versprechen: Nach Verkauf/Abriss muss der komplette
    # Rest mit vorhandenem Bestand und echtem Gold gedeckt sein. Die Beobachtung bleibt nur als Diagnose erhalten.
    endspiel["leder_unterwegs_beobachtet"] = kommt
    kommt = 0
    endspiel["leder_kommt"] = 0
    if not endspiel["fertig"]:
        verkaufbar = set(BZ.PREIS) - (set(NAHRUNG_PREIS) if KASSE == "haushalt" else set())
        t = BZ.rechne(st, v, G, L, SP, ziel, lambda typ: kosten_aller(typ, ausbau), kommt, behalten,
                      verkaufbare_waren=verkaufbar, abriss_faktor=0.70 if ABRISS else 0.0, gold_puffer=50)
        endspiel["tabelle"] = t
        if ziel == 25:
            # Daniel 08.10.: Serienzeit nicht fuer Laeufe verschwenden, deren Restgold selbst unter einer sehr
            # grosszuegigen Zukunftsrechnung nicht mehr reicht. Erst Wertungsstufe melden, nur an der harten Grenze
            # wirklich abbrechen. zielwaechter.py enthaelt nur Messwerte fuer Ziel 25; 50 und 100 duerfen erst nach
            # eigenen Messreihen eigene Grenzen bekommen und werden bis dahin nur am ausdruecklichen bis_tick beendet.
            from selfaware.runtime.live.zielwaechter import neue_verfehlungen, pruefe
            gemeldet = endspiel.setdefault("zielwaechter_gemeldet", [])
            pruefung = pruefe(st["t"], t["habe_gold"], t["bedarf_gold"])
            neu, hart = neue_verfehlungen(pruefung, gemeldet)
            for z in neu:
                aus.append("ZIELLINIE %s bei Tick %d nicht mehr erreichbar: selbst maximal %d Gold < Bedarf %d (fehlt %d)" % (
                    z["name"], z["tick"], z["maximal_gold"], z["bedarf_gold"], z["fehlt_gold"]))
                gemeldet.append(z["name"])
            if hart:
                z = next(x for x in pruefung if x["name"] == "harte Grenze")
                endspiel["abbruch"] = "24-Monats-Grenze rechnerisch unmoeglich: maximal %d Gold < Bedarf %d" % (
                    z["maximal_gold"], z["bedarf_gold"])
        # Zwischenzeiten wie beim TAS: Fortschritt (Bilanz-Wert / Bedarf) gegen die Bestzeit zum selben Tick; ab 3.000 mehr
        # als 10 % dahinter -> Abbruch. Ziel unter 1 Jahr (Daniel 21:58): Tempo von v5 * 11.930/9.600 noetig
        split = bestzeit_split(st["t"] * ZIEL_FAKTOR)
        anteil = t["habe_gold_sicher"] / float(max(1, t["bedarf_gold"] + t["gold_puffer"]))
        if split and st["t"] >= 3000 and anteil < 0.9 * split and not EXPERIMENT:
            endspiel["abbruch"] = "Fortschritt %.2f (%d von %d) < 90 %% des Ziel-Tempos (%.2f) bei Tick %d" % (
                anteil, t["habe_gold"], t["bedarf_gold"], split, st["t"])
        if runde % 10 == 0 or t["jetzt_erreichbar"]:
            aus.append(BZ.text(t))
        if not t["jetzt_erreichbar"]:
            # kurz vor dem Endspiel (90 % der Bilanz) Kaserne am Feuer und Waffenlager setzen (v5: erst im Endspiel gebaut,
            # weit weg - erster Kaempfer 450 Ticks nach dem Endspiel; Daniel B13: nicht frueher als noetig)
            if t["habe_gold"] >= 0.9 * t["bedarf_gold"]:
                if not any(g["typ"] == 9 for g in eig.values()) and st.get("stein", 0) >= 12:
                    aus.append("VORBEREITUNG Kaserne am Feuer %s" % (kaserne_am_feuer(G),))
                if not any(g["typ"] == 11 for g in eig.values()) and st.get("holz", 0) >= 5:
                    aus.append("VORBEREITUNG Waffenlager %s" % (baue_schnell(11, BERGFRIED[0] - 14, BERGFRIED[1] + 14, 25),))
            return aus
        # ENDSPIEL: Kaserne/Waffenlager sichern, abreissen, alles verkaufen, kaufen
        aus.append("ENDSPIEL bei Tick %d: %d Betriebe abreissen, alles verkaufen, %d+%d Lose kaufen" % (
            st["t"], len(t["abriss_liste"]), t["lose_keule"], t["lose_leder"]))
        if not any(g["typ"] == 9 for g in eig.values()):
            for _ in range(max(0, -(-(12 - st.get("stein", 0)) // 5))):
                befehl({"spielbefehl": {"nr": 38, "werte": [0, 4]}}, 1.0, bis="SPIELBEFEHL")
            aus.append("Kaserne %s" % (kaserne_am_feuer(G),))
        if not any(g["typ"] == 11 for g in eig.values()):
            aus.append("Waffenlager %s" % (baue_schnell(11, BERGFRIED[0] - 14, BERGFRIED[1] + 14, 25),))
        # Reihenfolge (Daniel 21:24: "sie geht verloren, wenn du abreisst und kein Platz ist"): ERST alles verkaufen,
        # damit die Lagerteile leer sind, DANN abreissen, dann die Rueckgabe noch einmal verkaufen
        # gebuendelt in EINEM Befehl je Schritt (v6: 34 Verkaeufe + 47 Abrisse einzeln -> die Runde dauerte 427 Ticks)
        verkauft = {}
        def alles_verkaufen():
            vk = vorrat(SP)
            liste = []
            for w, los in BZ.LOS.items():
                if KASSE == "haushalt" and w in NAHRUNG_PREIS:
                    continue          # Haushalt: Nahrung traegt die Beliebtheit (Rationen, Vielfalt) - nie im Endspiel verkaufen
                k = min(vk.get(w, 0) // los, 60)
                liste += [{"spielbefehl": {"nr": 38, "werte": [1, BZ.WARE_NR[w]]}}] * k
                if k:
                    verkauft[w] = verkauft.get(w, 0) + k
            if liste:
                sende({"befehle": [dict(b, player=1, id=neue_id()) for b in liste]}, 2.0, bis="SPIELBEFEHL")
        alles_verkaufen()
        # Stufe 2 (v8: nach dem Endspiel fehlte Gold fuer das 2. Leder-Los - Kaempfer 6-10 erst 3.800 Ticks spaeter):
        # mit dem ECHTEN Gold nach dem Verkauf nachrechnen; reicht es nicht sicher, NICHT abreissen - Wirtschaft laeuft weiter
        gold_echt = vorrat(SP)["gold"]
        n_rest = max(0, ziel - st.get("T26", 0))
        noch = (-(-max(0, n_rest - v.get("keule", 0)) // 5)) * LOS_PREIS[21] + (-(-max(0, n_rest - v.get("leder", 0) - kommt) // 5)) * LOS_PREIS[23]             + n_rest * KAEMPFER_GOLD
        # Abriss nur zur Haelfte zaehlen + 20 Sicherheit (v9: 904 + 179 schien zu reichen, nach dem Abriss waren es 1.086
        # gegen 1.120 - das Abriss-Holz kommt beim Verkauf nicht voll an)
        # 07.10. 01:18: Abriss mit 80 % - gemessen kommen 82-114 % an (Gold vor/nach Endspiel-Verkauf: Lauf 12 +111/136,
        # 15 +109/128, 18 +116/128, 52 +211/186, 54 ~+205/182). Die Drittel-Rechnung beruhte auf einem Messfehler (L16 zaehlte
        # nur das nach dem Verkauf uebrige Holz) und liess Lauf 54 ~270 Ticks auf Gold warten
        # Daniel 01:44 "es wird zu frueh abgerissen, ein kleiner Puffer": 70 % und 50 Gold Polster
        # Daniel 01:51 "warum wird abgerissen und nicht direkt rekrutiert? macht keinen Sinn": Lauf 64 verlor beim Abriss ~190
        # Holz unterwegs/in Huetten gegen ~200 Rueckgabe; Rekruten liefern die Start-Soldaten (aufloesen=ende). Ohne ABRISS
        # zaehlt nur das echte Gold
        abriss_teil = int(t["abriss_wert"] * 0.7) if ABRISS and not ZWISCHENZIEL else 0   # vor dem letzten Ziel nie abreissen
        if gold_echt + abriss_teil < noch + 50:
            aus.append("ENDSPIEL VERSCHOBEN: Gold nach Verkauf %d + Abriss %d < %d - Wirtschaft laeuft weiter" % (
                gold_echt, t["abriss_wert"], noch))
            return aus
        if ABRISS and not ZWISCHENZIEL and t["abriss_liste"]:
            sende({"befehle": [{"player": 1, "id": neue_id(), "abreissen": {"nr": nr}} for nr in t["abriss_liste"]]}, 2.0,
                  bis="ABREISSEN")
        tick0 = tick()
        while tick() - tick0 < 10:                     # Abriss-Rueckgabe ins Lager
            time.sleep(0.05)
        alles_verkaufen()
        aus.append("ENDSPIEL verkauft (Lose): %s, Gold jetzt %d" % (verkauft, vorrat(SP)["gold"]))
        endspiel["fertig"] = True
        marken["endspiel"] = st["t"]
    # nach dem Endspiel: fehlende Lose kaufen, anwerben
    v = vorrat(SP)
    kas = [n for n, g in eig.items() if g["typ"] == 9]
    n = ziel - st.get("T26", 0)
    # Einzelkauf (Daniel 01:35: "wie eine KI im Backend, nicht ueber den Weg eines Spielers"): fehlen 1-4 Stueck, genau so
    # viele gutschreiben (Warenzelle PlayerData +0x4D0 + Ware*4, Gold +0x50C) zum Stueckpreis des Marktes (300/5, 160/5)
    # statt 5 zu kaufen. Ungeprueft, ob das Anwerben diese Waffen nimmt - EINZELKAUF-Zeile + KAEMPFER-Zeilen zeigen es
    ek = marken.get("einzelkauf")
    if ek and not marken.get("einzelkauf_aus") and st["t"] - ek["t"] > 200 and st.get("T26", 0) <= ek["t26"]:
        # Rueckweg: 200 Ticks kein neuer Kaempfer -> Anwerben nimmt die gutgeschriebenen Waffen nicht. Zellen und Gold
        # zurueck auf den Stand davor, ab jetzt wieder 5er kaufen
        for ware, (name, vorher) in ek["vorher"].items():
            sende({"player": 1, "poke": PD + 0x4D0 + ware * 4, "wert": vorher}, 0.5)
            v[name] = vorher
        sende({"player": 1, "poke": PD + 0x50C, "wert": v.get("gold", 0) + ek["gold"]}, 0.5)
        v["gold"] = v.get("gold", 0) + ek["gold"]
        marken["einzelkauf_aus"] = True
        aus.append("EINZELKAUF GESCHEITERT (kein Kaempfer in 200 Ticks) - zurueckgesetzt, %d Gold zurueck" % ek["gold"])
    if EINZELKAUF and n > 0 and not ek and not marken.get("einzelkauf_aus"):
        neu_ek = {"t": st["t"], "t26": st.get("T26", 0), "vorher": {}, "gold": 0}
        for ware, name in ((21, "keule"), (23, "leder")):
            fehlt = n - v.get(name, 0) - (kommt if name == "leder" else 0)
            stueck = LOS_PREIS[ware] // 5
            if 1 <= fehlt <= 4 and v.get("gold", 0) >= fehlt * stueck + n * KAEMPFER_GOLD:
                neu_ek["vorher"][ware] = (name, v.get(name, 0))
                sende({"player": 1, "poke": PD + 0x4D0 + ware * 4, "wert": v.get(name, 0) + fehlt}, 0.5)
                sende({"player": 1, "poke": PD + 0x50C, "wert": v.get("gold", 0) - fehlt * stueck}, 0.5)
                v[name] = v.get(name, 0) + fehlt
                v["gold"] -= fehlt * stueck
                neu_ek["gold"] += fehlt * stueck
                aus.append("EINZELKAUF %d %s fuer %d Gold" % (fehlt, name, fehlt * stueck))
        if neu_ek["vorher"]:
            marken["einzelkauf"] = neu_ek
    # Immer nur die naechste 5er-Anwerbewelle fuellen. Der alte Kauf aller Restlose prallte am gemeinsamen 50er-Limit ab;
    # die lokale Rechnung zog die fehlgeschlagenen Lose trotzdem ab und kaufte in jeder Runde erneut.
    welle = min(5, max(0, n))
    for ware, name in ((21, "keule"), (23, "leder")):
        if v.get(name, 0) < welle and v.get("gold", 0) >= LOS_PREIS[ware] + welle * KAEMPFER_GOLD:
            befehl({"spielbefehl": {"nr": 38, "werte": [0, ware]}}, 1.0, bis="SPIELBEFEHL")
            v[name] = v.get(name, 0) + 5
            v["gold"] -= LOS_PREIS[ware]
            aus.append("5 %s gekauft" % name)
    if not kas and n > 0 and endspiel["fertig"]:
        # Absicherung (v6/v7: Kaserne nach dem Endspiel weg, Lauf hing still bei 2-4 Kaempfern): sofort neu bauen
        if st.get("stein", 0) < 12:
            for _ in range(-(-(12 - st.get("stein", 0)) // 5)):
                befehl({"spielbefehl": {"nr": 38, "werte": [0, 4]}}, 1.0, bis="SPIELBEFEHL")
        aus.append("WARNUNG Kaserne fehlt nach dem Endspiel - neu gebaut: %s" % (kaserne_am_feuer(G),))
    if endspiel["fertig"] and v.get("holz", 0) >= 5:
        # Lauf 14: Gold reichte fuer 9 Kaempfer, 59 Holz lagen - im Endspiel ist Holz nur Gold
        for _ in range(v["holz"] // 5):
            befehl({"spielbefehl": {"nr": 38, "werte": [1, 2]}}, 1.0, bis="SPIELBEFEHL")
        aus.append("ENDSPIEL Holz verkauft (%d Holz)" % v["holz"])
    fehlen_b = n - st.get("feuer", 0)
    if endspiel["fertig"] and n > 0 and fehlen_b > 0 and st["t"] - marken.get("bauern_frei", -999) >= 100:
        # Daniel 01:44: Starteinheiten erst am Ende zu Bauern zum Anwerben; Lauf 68: nur einmal 5 aufgeloest, 2 gingen verloren,
        # danach kein Bauer mehr am Feuer (ohne Abriss) -> haengen geblieben. Jetzt: fehlen Bauern, weitere Soldaten aufloesen,
        # sind keine mehr da, genau so viele Holzfaeller abreissen
        sold = [k for k, e in L.items() if e["besitzer"] == SP and 22 <= e["typ"] <= 30 and e["typ"] != 26][:fehlen_b]
        if sold:
            befehl({"aufloesen": {"nr": [int(k) for k in sold]}}, 1.0)
            aus.append("ENDSPIEL %d Start-Soldaten aufgeloest -> Bauern zum Anwerben" % len(sold))
        else:
            hf_ab = [k for k, g in G.items() if g["besitzer"] == SP and g["typ"] == 3][:fehlen_b]
            if hf_ab:
                sende({"befehle": [{"player": 1, "id": neue_id(), "abreissen": {"nr": k}} for k in hf_ab]}, 1.0, bis="ABREISSEN")
                aus.append("ENDSPIEL %d Holzfaeller abgerissen -> Bauern zum Anwerben" % len(hf_ab))
        marken["bauern_frei"] = st["t"]
    if kas:
        werben = min(v.get("keule", 0), v.get("leder", 0), st.get("feuer", 0), v.get("gold", 0) // KAEMPFER_GOLD, n)
        # Bis zu fuenf pro Welle: Der Spielcode setzt jeden gewaehlen Bauern noch im selben Aufruf um, sodass der
        # naechste Befehl einen anderen nimmt. Die sortierte Warteschlange endet vorsichtshalber vor dem ersten Abwanderer.
        anwerbewelle(st, L, marken, aus, kas[0], werben)
    for k in range(1, ziel + 1):
        if st.get("T26", 0) >= k and k not in marken:
            marken[k] = st["t"]
            aus.append("KAEMPFER %d bei Tick %d" % (k, st["t"]))
    return aus

class Produktion:
    """Skalierende Waffenkette nach den Messungen vom 08.10. Die Zahl der Betriebe folgt Zielmenge UND Zielzeit:
    Schmieden aus ~1 Keule/1.000, Minen aus 0,588 Eisen gegen 0,664 Eisenbedarf je Schmiede, Gerber aus
    1,13 Leder/1.000 und je zwei Hoefe pro Gerber. Gold bleibt bis zum fertigen Wirtschaftsaufbau in der Wirtschaft;
    angeworben wird erst, wenn Zielware und Anwerbegold bereitliegen."""
    UEBERSCHUSS = 800              # Gold ueber der Ruecklage, ab dem ein fehlendes Los gekauft werden darf
    HOF_NEU = 1000                 # 19.10.: Ticks zwischen zwei Abfragen frischer Hofplaetze beim Spiel (fremde Karten)
    WERKPLAN_PAUSE = 2000          # 19.10. (1019e, Stocken): so lange nach einem leeren Werkstattplan kein neuer Versuch

    def __init__(self, ziel, marken, plan_lager=None, ziel_tick=14400):
        import math
        self.ziel, self.marken, self.stufe, self.umgestellt = ziel, marken, 0, set()
        self.werk_abschnitt = None
        self.plan_lager = tuple(plan_lager) if plan_lager else None
        self.werkstatt_tick = None
        self.werk_plan = []
        self.werk_index = 0
        self.werk_gebaut_ids = set()
        self.werk_letzter_versuch = -999
        self.werk_versuche = 0
        self.werk_verworfen = set()
        self.mine_fehlversuche = {}
        self.letzter_stein_tausch = -999
        # Ab etwa Tick 5.000 soll die Verarbeitung laufen. 15 % Sicherheit decken Besetzung und kurze Wege ab.
        fenster = max(3000, int(ziel_tick) - 5000)
        self.schmieden = max(1, int(math.ceil(ziel * 1.15 * 1000.0 / fenster)))
        self.minen = max(1, int(math.ceil(self.schmieden * 0.664 / 0.588)))
        self.gerber = max(1, int(math.ceil(ziel * 1.10 * 1000.0 / (1.13 * fenster))))
        # Gemessen: 0,46 Kuehe/1.000 Ticks je Hof, 3 Leder je Kuh und 1,13 Leder/1.000
        # je Gerber. 15 % Puffer decken Kuhweg und Schwankung; zwei Hoefe je Gerber
        # produzierten dagegen einen ungenutzten Viehvorrat.
        kuh_rate, kuh_bedarf, sicherheit = 0.46, 1.13 / 3.0, 1.15
        self.hoefe = max(1, int(math.ceil(self.gerber * sicherheit * kuh_bedarf / kuh_rate)))
        # Die statische Platzkarte kennt spaeter gewachsene Baeume und inzwischen gesetzte Bauten nicht. Deshalb
        # alle nicht ueberlappenden produktiven Ersatzplaetze vorhalten; im Lauf werden trotzdem exakt nur self.hoefe
        # gebaut. Ziel 100 widerlegte den festen Puffer +12: 15 Plaetze waren durch spaetere Baeume/Bauten ungueltig.
        hof_kern = ((self.plan_lager[0] + 3, self.plan_lager[1] + 3) if self.plan_lager else None)
        self.hof_kern = hof_kern
        self.hof_orte = produktions_hofplaetze(None, hof_kern)
        if len(self.hof_orte) < self.hoefe:
            if V14 or not self.hof_orte:
                raise RuntimeError("nur %d produktive Hofplaetze fuer %d benoetigte Hoefe" % (len(self.hof_orte), self.hoefe))
            self.hoefe = len(self.hof_orte)          # 19.10.: fremde Karte - so viele Hoefe, wie das Spiel erlaubt
        self.hof_verworfen = set()
        # Gesamtes Bauholz der Zielkette plus Steinwirtschaft/Haeuser; ein frueher Holzfaeller traegt konservativ
        # rund 35 Holz bis zur Zielzeit bei. Das skaliert 25 -> ca. 14 und 50 -> ca. 20 statt einer offenen Spam-Schleife.
        bauholz = (20 * self.minen + 20 * self.schmieden + 15 * self.gerber + 7 * self.hoefe
                   + 5 + 200)
        self.holzfaeller = max(6, int(math.ceil(bauholz / 35.0)))
        self.stein_gesamt = 6 * self.minen + 8 * self.schmieden + 3 * self.gerber + 12
        # Soldaten zaehlen nicht als Wirtschaftsarbeiter. Fuer grosse Ziele braucht die Kette deshalb nicht Ziel+Arbeiter
        # gleichzeitig, sondern alle Arbeitsplaetze plus einen vollen Lagerfeuer-Puffer (hoechstens 24 Bauern). Nach jeder
        # Anwerbewelle zieht dieser Puffer bei hoher Beliebtheit wieder nach. Die 16 decken Stein, Joche und Nahrung ab.
        arbeiter = (2 * self.minen + self.schmieden + self.gerber + self.hoefe + self.holzfaeller + 16)
        self.bevoelkerung_ziel = max(70, arbeiter + 24)

    def _plan_nebenher(self, name, holen, rechnen):
        """19.10. (Daniel: "das Spiel stockt immer ein bisschen"): die Wegekarte im Hauptablauf holen (Spielbefehl, ~50 ms),
        die Planung (aufbau_planer.plane, ~4-7 s reine Rechnung, kein Spielbefehl) in einem Hintergrund-Thread. None, solange
        sie rechnet - der Aufrufer macht in dieser Runde einfach weiter; danach (plan, bericht)."""
        lauf = getattr(self, "_planung", None)
        if lauf is None or lauf[0] != name:
            import concurrent.futures as CF
            if getattr(self, "_pool", None) is None:
                self._pool = CF.ThreadPoolExecutor(max_workers=1)
            k = holen()
            self._planung = (name, self._pool.submit(rechnen, k))
            return None
        if not lauf[1].done():
            return None
        self._planung = None
        try:
            return lauf[1].result()
        except Exception as ex:
            # 19.10. (1019i: "vorhandenes Waffenlager ist fuer die neue Werkstattstufe nicht erreichbar" beendete den ganzen
            # Lauf mitten im Feldzug): Planungsfehler = gerade kein Plan, naechster Versuch nach WERKPLAN_PAUSE
            self.werk_naechster = getattr(self, "_tick", 0) + self.WERKPLAN_PAUSE
            self._planfehler = "%s: %s" % (name, ex)
            return None

    def werkstaetten_sperren(self, ausbau):
        """19.10. (1018y: geplante Werkstattplaetze waren beim Bau Tausende Ticks spaeter belegt - "kein gueltiger Platz",
        Plan neu, wieder belegt): die Flaechen des Werkstattplans fuer andere Bauten sperren (ausbau.sperr, 1 Feld Rand)."""
        neu = [(x - 1, y - 1, x + NACH_TYP[a]["b"], y + NACH_TYP[a]["b"]) for a, x, y, _r, _e in self.werk_plan]
        ausbau.sperr = list(getattr(ausbau, "sperr", None) or []) + neu

    def stein_bedarf(self, G):
        # 19.10. (1019b: das Wirtshaus scheiterte 7-mal an 5-8 fehlendem Stein, waehrend die Produktion Stein gegen Holz
        # tauschte): Stein fuer den naechsten faelligen Bau der Bierkette kommt dazu (setzt der Lenker je Runde)
        return self._stein_bedarf(G) + getattr(self, "stein_extra", 0)

    def _stein_bedarf(self, G):
        eig = [g for g in G.values() if g["besitzer"] == SP]
        n = lambda typ: sum(1 for g in eig if g["typ"] == typ)
        # Nur die naechsten wirklich baubaren Glieder schuetzen. Die alte Summe aller spaeteren Bauten hielt hunderte
        # Steine fest, obwohl genau diese Steine als fruehes Gold/Holz den Aufbau beschleunigen sollen.
        if n(5) < self.minen:
            return 6
        if n(13) < self.schmieden:
            return 8
        if n(16) < self.gerber:
            return 3
        return 12 if n(9) == 0 else 0

    def lager(self, G, wirt):
        # ueber die LAGE, nicht die Nummer (v3, 21:20: das neue Lager bekam nach dem Abriss wieder die Nummern 6-9, der
        # Filter "nicht in wirt.alt" fand nie ein Lager - die Produktion startete die ganze Partie nicht)
        teile = [g for n, g in G.items() if g["besitzer"] == SP and g["typ"] == 10]
        if self.plan_lager:
            nah = [g for g in teile if max(abs(g["x"] - self.plan_lager[0]), abs(g["y"] - self.plan_lager[1])) <= 10]
            teile = nah or teile
        if not teile:
            return None
        return (sum(g["x"] for g in teile) // len(teile) + 1, sum(g["y"] for g in teile) // len(teile) + 1)

    WAFFENLAGER_PLATZ = 50       # gemessen 11.10. (Lauf produktion100_1011a): ein Waffenlager fasst 50 Stueck
    NEUES_LAGER_AB = 15          # so viele freie Plaetze uebrig -> ein weiteres Waffenlager (5 Holz, kein Gold)
    UEBERLAUF_AB = 5             # weniger frei -> Paare aus eigener Ware anwerben (20 Gold je Paar)

    # SAI 11.10. (Lauf 1011g): eine Runde mit vielen Hof-Platzsuchen dauerte 840 Ticks (26.866 -> 27.706), der Haushalt
    # war so lange blind und die Beliebtheit fiel von 56 auf 47. Je Runde nur so viele Bauversuche, Rest naechste Runde.
    HOF_VERSUCHE_JE_RUNDE = 4

    def hoefe_bauen(self, G, hoefe, gold, holz, feuer, aus):
        """Milchviehhoefe auf den vorberechneten Plaetzen bestellen; gibt die Zahl offener Hofauftraege zurueck.
        Nur eine echte Platzablehnung verwirft einen Platz. SAI 11.10. (Nomade-Lauf 1011f, Tick ~10.700): gold/holz hier
        sind Stand vom Rundenbeginn, Minen und Holzfaeller derselben Runde hatten das Holz schon verbraucht (danach 12 im
        Lager). baue_schnell lehnte 46 Plaetze wegen Holzmangel ab, ohne zu suchen, und alle wurden verworfen - Abbruch
        "Hofplatzvorrat erschoepft". Fehlendes Material sperrt keinen Platz: Schleife endet, naechste Runde weiter."""
        hof_offen, versuche = sum(1 for a in BUCH.offen if a["typ"] == 33), 0
        for p in self.hof_orte:
            if len(hoefe) + hof_offen >= self.hoefe or versuche >= self.HOF_VERSUCHE_JE_RUNDE:
                break
            if gold < preis(33, "gold") or holz < preis(33, "holz") or feuer < 1:
                break
            if p in self.hof_verworfen or steht_bei(G, 33, p, 3) or BUCH.offen_bei(33, p, 3):
                continue
            o, grund = baue_schnell(33, p[0], p[1], 2, zweck="Produktion", mit_grund=True)
            versuche += 1
            aus.append("PRODUKTION Milchviehhof bei %s: %s" % (p, o))
            if o:
                gold -= preis(33, "gold"); holz -= preis(33, "holz"); feuer -= 1; hof_offen += 1
            elif grund == "rohstoff":
                aus.append("PRODUKTION Milchviehhof wartet auf Material; Platz %s bleibt im Vorrat" % (p,))
                break
            elif grund == "schutz":
                # 19.10. (1018x: alle 58 Hofplaetze verworfen - auf 10x10 laeuft fast immer gerade jemand; "schutz" ist nur
                # voruebergehend, siehe baue_schnell): diese Runde ueberspringen, Platz bleibt im Vorrat
                aus.append("PRODUKTION Hofplatz %s gerade belegt (Laufweg) - spaeter wieder" % (p,))
                continue
            else:
                self.hof_verworfen.add(p)
                aus.append("PRODUKTION Hofplatz %s verworfen; naechster Ersatzplatz wird versucht" % (p,))
        return hof_offen

    def waffenlager_nie_voll(self, st, L, eig, waffenlager, gold, holz, stein, feuer):
        """Daniel 11.10. 14:29 (Bild: Schmiede und Gerber stehen): "die Leute stehen, weil die Waffenkammer voll ist -
        vielleicht einfach zwei Waffenkammern oder nachrekrutieren, sodass es niemals voll ist". Gemessen im 100er-Lauf
        1011a: das eine Lager war von Tick 26.636 bis 38.126 voll (50/50), angeworben wurde erst, wenn ALLE geplanten
        Betriebe standen. Darum vor dieser Sperre: erst billig ein weiteres Lager, und ist es trotzdem fast voll,
        Paare anwerben - die Kette darf nie stehen."""
        aus = []
        if not waffenlager:
            return aus
        v = vorrat(SP)
        drin = v.get("keule", 0) + v.get("leder", 0)
        platz = self.WAFFENLAGER_PLATZ * len(waffenlager)
        frei = platz - drin
        im_bau = any(a["typ"] == 11 for a in BUCH.offen)
        if frei <= self.NEUES_LAGER_AB and not im_bau and holz >= preis(11, "holz"):
            a = waffenlager[-1]
            o = baue_schnell(11, a["x"], a["y"], 10, zweck="Waffenlager nie voll")
            aus.append("PRODUKTION Waffenlager %d dazu (%d von %d belegt): %s" % (len(waffenlager) + 1, drin, platz, o))
        if frei < self.UEBERLAUF_AB:
            kas = [n for n, g in eig.items() if g["typ"] == 9]
            paare = min(v.get("keule", 0), v.get("leder", 0), max(0, self.ziel - st.get("T26", 0)))
            if not kas and paare >= 1 and stein >= preis(9, "stein") and not any(a["typ"] == 9 for a in BUCH.offen):
                aus.append("PRODUKTION Kaserne fuer Ueberlauf %s" % (kaserne_am_feuer(G={n: g for n, g in eig.items()}),))
            elif kas:
                werben = anwerbe_menge(self.ziel, st.get("T26", 0), v.get("keule", 0), v.get("leder", 0), feuer, gold)
                if werben:
                    aus.append("PRODUKTION Ueberlauf: Waffenlager %d/%d - %d Paare anwerben" % (drin, platz, min(5, werben)))
                    anwerbewelle(st, L, self.marken, aus, kas[0], werben)
        return aus

    def schritt(self, st, L, G, wirt, ausbau):
        import selfaware.macro.aufbau_planer as P
        import selfaware.services.wegkarte as W
        aus = []
        self._tick = st["t"]
        if getattr(self, "_planfehler", None):
            aus.append("PRODUKTION Planung gescheitert (%s) - naechster Versuch ab Tick %d" % (self._planfehler, self.werk_naechster))
            self._planfehler = None
        eig = {n: g for n, g in G.items() if g["besitzer"] == SP}
        rl = wirt.ruecklage(G)
        gold, holz, stein, feuer = st["gold"] - rl["gold"], st["holz"] - rl["holz"], st["stein"], st.get("feuer", 0)
        mitte = self.lager(G, wirt)
        hoefe = [g for g in eig.values() if g["typ"] == 33]
        holzfaeller = [g for g in eig.values() if g["typ"] == 3]
        minen = [g for g in eig.values() if g["typ"] == 5]
        schmieden = [g for g in eig.values() if g["typ"] == 13]
        gerber = [g for g in eig.values() if g["typ"] == 16]
        waffenlager = [g for g in eig.values() if g["typ"] == 11]
        werk_holz = (preis(13, "holz") * max(0, self.schmieden - len(schmieden))
                     + preis(16, "holz") * max(0, self.gerber - len(gerber)) + (preis(11, "holz") if not waffenlager else 0))
        mine_holz, mine_stein, hof_holz, hof_gold = preis(5, "holz"), preis(5, "stein"), preis(33, "holz"), preis(33, "gold")
        # Der Ochsenplaner unterscheidet damit zwischen dringend benoetigtem Bau-Stein und Stein, der nur irgendwann
        # verkauft wuerde. Bereits beladener Stein wird dort vom offenen Bedarf abgezogen.
        ausbau.stein_reserve = self.stein_bedarf(G)

        # Stein wird nur oberhalb ALLER noch benoetigten Steinbauten in Holz getauscht.
        # Verkauf 5 Stein = 25 Gold, Kauf 5 Holz = 15 Gold: die Kette gewinnt Holz
        # und behaelt 10 Gold, ohne eine Mine oder Werkstatt auszuhungern.
        holz_ziel = (mine_holz if len(minen) < self.minen and stein >= mine_stein else
                     preis(3, "holz") if len(holzfaeller) < self.holzfaeller else
                     werk_holz + hof_holz * max(0, self.hoefe - len(hoefe)))
        if (holz_ziel and holz < holz_ziel and stein >= self.stein_bedarf(G) + 5
                and st["t"] - self.letzter_stein_tausch >= 100):
            befehl({"spielbefehl": {"nr": 38, "werte": [1, WAREN_NR["stein"]]}}, 1.0, bis="SPIELBEFEHL")
            befehl({"spielbefehl": {"nr": 38, "werte": [0, WAREN_NR["holz"]]}}, 1.0, bis="SPIELBEFEHL")
            self.letzter_stein_tausch = st["t"]
            aus.append("PRODUKTION 5 Stein Ueberschuss gegen 5 Holz getauscht (Steinreserve %d, Holzziel %d)" % (
                self.stein_bedarf(G), holz_ziel))
        # Eisen ist eine Zielkette, kein Nebenprodukt des allgemeinen Gewinnplaners: bis zu fuenf Minen werden dicht
        # gepackt und einzeln bestaetigt. So entstehen keine Doppelauftraege auf demselben Erzfeld.
        if len(minen) < self.minen and not any(a["typ"] == 5 for a in BUCH.offen) and holz >= mine_holz and stein >= mine_stein and feuer >= 2:
            ort, weg = ausbau._bester_ort(5, L, G)
            if ort:
                gebaut, grund = baue_schnell(5, ort[0], ort[1], 1, zweck="Produktion", mit_grund=True)
                aus.append("PRODUKTION Eisenmine %d/%d bei %s (Weg %d): %s" % (
                    len(minen) + 1, self.minen, ort, weg, gebaut))
                if gebaut:
                    self.mine_fehlversuche.pop(ort, None)
                elif P.platzablehnung_merken(self.mine_fehlversuche, ort, grund):
                    # Danach greift die vorhandene Fehlschlagregel des Ertragsplaners und sucht mindestens acht
                    # Felder weiter. Rohstoffmangel und voruebergehende Laufspuren kommen nie in diesen Speicher.
                    ausbau.fehlschlag[(5, ort)] = ausbau.fehlschlag.get((5, ort), 0) + 1
                    aus.append("PRODUKTION Eisenminenplatz %s nach zwei echten Ablehnungen dauerhaft verworfen" % (ort,))
        # Holz wird selbst vermehrt, aber nur bis zum aus der ganzen Kette berechneten Soll. Wenn der naechste Mine
        # bereits nur auf Holz wartet, bleiben ihre 20 Holz unberuehrt.
        mine_bald = len(minen) < self.minen and stein >= mine_stein
        if (len(holzfaeller) < self.holzfaeller and not any(a["typ"] == 3 for a in BUCH.offen)
                and holz >= preis(3, "holz") + (mine_holz if mine_bald else 0) and feuer >= 1):
            ort, weg = ausbau._bester_ort(3, L, G)
            if ort:
                aus.append("PRODUKTION Holzfaeller %d/%d bei %s (Weg %d): %s" % (
                    len(holzfaeller) + 1, self.holzfaeller, ort, weg,
                    baue_schnell(3, ort[0], ort[1], 1, zweck="Produktion")))
        # Hoefe und Eisen wachsen parallel, sobald ein kleiner Minenkern steht. Auf alle Minen zu warten verschob Kuehe,
        # Gerber und Leder im 100er-Lauf um mehrere tausend Ticks. Der Hof bleibt reiner Lederzulieferer.
        minenkern = min(self.minen, 3)
        if (self.stufe < 4 and mitte and not wirt.B_offen and len(minen) >= minenkern
                and gold >= hof_gold * max(0, self.hoefe - len(hoefe))
                and holz >= hof_holz * max(0, self.hoefe - len(hoefe))):
            hof_offen = self.hoefe_bauen(G, hoefe, gold, holz, feuer, aus)
            if hofvorrat_erschoepft(self.hoefe, len(hoefe), hof_offen, self.hof_orte, self.hof_verworfen):
                # 19.10.: auf fremden Karten kein Abbruch des Lenkers - mit den Hoefen weiter, die stehen
                if V14:
                    raise RuntimeError("TECHNISCH UNGUELTIG: produktiver Hofplatzvorrat erschoepft (%d gebaut, %d benoetigt, %d verworfen)" % (
                        len(hoefe), self.hoefe, len(self.hof_verworfen)))
                # 19.10. (1018z: alle 6 Hofplaetze vom Start verbaut - zwei Hopfenfarmen auf den Reserven, die anderen spaeter
                # belegt; kein einziger Kuhhof, also kein Leder): fremde Karte - frische Plaetze vom Spiel holen (hoechstens
                # alle HOF_NEU Ticks) und die benoetigten gleich reservieren; erst wenn das Spiel keine kennt, weiter ohne
                neu = []
                if st["t"] - getattr(self, "_hof_neu", -10 ** 6) >= self.HOF_NEU:
                    self._hof_neu = st["t"]
                    neu = [p for p in produktions_hofplaetze(None, self.hof_kern) if not steht_bei(G, 33, p, 3)]
                if neu:
                    self.hof_orte, self.hof_verworfen = neu, set()
                    b = NACH_TYP[33]["b"]
                    fehlt = max(1, self.hoefe - len(hoefe))
                    ausbau.sperr = list(getattr(ausbau, "sperr", None) or []) + [
                        (x - 1, y - 1, x + b, y + b) for x, y in neu[:fehlt]]
                    aus.append("PRODUKTION Hofplaetze neu vom Spiel: %d, die ersten %d reserviert %s" % (len(neu), fehlt, neu[:fehlt]))
                elif hoefe and self.hoefe > len(hoefe):
                    aus.append("PRODUKTION nur %d von %d Hoefen moeglich (keine Plaetze mehr) - weiter mit %d" % (
                        len(hoefe), self.hoefe, len(hoefe)))
                    self.hoefe = len(hoefe)
        # Eine gemeinsame, abwechselnde Werkstattfolge verhindert den alten Fehlstart mit vielen Schmieden und null
        # Gerbern. Leder braucht laenger; deshalb kommt je Paar der Gerber zuerst. Ein einziger bestaetigter Hof reicht
        # als Weganker, auf alle Hoefe oder auf die erste Kuh wird fuer die Planung nicht gewartet.
        # 19.10. (Daniel, 1019e: "das Spiel stockt immer ein bisschen"): der Werkstattplan haelt das Spiel fuer die Wegekarte
        # und die Planung an (~3 s) - in 1019e scheiterte er 32-mal (2 von 4 Schmieden passten) und lief jede Runde neu.
        # Jetzt: Teilplan nehmen, sobald mindestens eine Schmiede und ein Gerber passen; sonst erst nach WERKPLAN_PAUSE wieder
        if self.stufe == 0 and mitte and hoefe and len(minen) >= minenkern and st["t"] >= getattr(self, "werk_naechster", 0):
            lager_g = waffenlager[0] if waffenlager else None
            we = (lager_g["x"] + 2, lager_g["y"] + 4) if lager_g else None
            fehlen_s = max(0, self.schmieden - len(schmieden))
            fehlen_g = max(0, self.gerber - len(gerber))
            vorhanden = [(g["typ"], (g["x"] + 2, g["y"] + 4)) for g in schmieden + gerber]
            hof_orte = [(g["x"], g["y"]) for g in hoefe]
            eisen = next((n for n, g in eig.items() if g["typ"] == 10 and g.get("ware") == 6), None)
            verworfen = set(self.werk_verworfen)
            # 19.10. (Daniel: "das Spiel stockt"; 1019f: jede Planung hielt das Spiel ~7 s an, fuenfmal): Wegekarte jetzt
            # holen (~50 ms), die Planung rechnet nebenher - das Spiel laeuft weiter, der Lenker steuert weiter
            erg = self._plan_nebenher("werk", lambda: W.holen(*P.kartenrahmen(mitte, hof_orte)),
                                      lambda k: P.plane(k, fehlen_s, fehlen_g, eisen, hof_orte, waffenlager_eingang=we,
                                                        vorhandene_eingaenge=vorhanden, ausgeschlossene_flaechen=verworfen))
            if erg is not None:
                plan, bericht = erg
                hat_w = sum(1 for a, _x, _y, _r, _e in plan.bauten if a == 11)
                hat_s = sum(1 for a, _x, _y, _r, _e in plan.bauten if a == 13)
                hat_g = sum(1 for a, _x, _y, _r, _e in plan.bauten if a == 16)
                soll_w = 0 if lager_g else 1
                if hat_w < soll_w or hat_s < fehlen_s or hat_g < fehlen_g:
                    genug = hat_w >= soll_w and (hat_s or not fehlen_s) and (hat_g or not fehlen_g)
                    if not genug:
                        self.werk_naechster = st["t"] + self.WERKPLAN_PAUSE
                        aus.append("PRODUKTION Werkstattplan unvollstaendig: Waffenlager neu %d/%d, Schmieden neu %d/%d, Gerber neu "
                                   "%d/%d - naechster Versuch ab Tick %d; %s" % (hat_w, soll_w, hat_s, fehlen_s, hat_g, fehlen_g,
                                                                               self.werk_naechster, bericht))
                        return aus
                    self.schmieden = len(schmieden) + hat_s
                    self.gerber = len(gerber) + hat_g
                    aus.append("PRODUKTION Werkstattplan nur teilweise (die Karte erlaubt nicht mehr): Schmieden %d, Gerber %d - genommen" % (
                        self.schmieden, self.gerber))
                self.werk_plan, self.werk_abschnitt = list(plan.bauten), "gesamt"
                self.werkstaetten_sperren(ausbau)
                self.werk_index, self.werk_gebaut_ids, self.werk_versuche = 0, set(), 0
                self.werkstatt_tick, self.stufe = st["t"], 1
                aus.append("PRODUKTION abwechselnder Werkstattplan gespeichert: %s" % [
                    (NACH_TYP[a]["name"], x, y, r) for a, x, y, r, _e in self.werk_plan])

        if self.stufe == 2 and not self.werk_plan and len(hoefe) >= self.hoefe and waffenlager                 and st["t"] >= getattr(self, "werk_naechster", 0):
            lager_g = waffenlager[0]
            we = (lager_g["x"] + 2, lager_g["y"] + 4)  # alle freigegebenen Produktionsbauten stehen in Richtung 0
            hof_orte = [(g["x"], g["y"]) for g in hoefe]
            eisen = next((n for n, g in eig.items() if g["typ"] == 10 and g.get("ware") == 6), None)
            fehlen_g = max(0, self.gerber - len(gerber))
            vorhanden = [(g["typ"], (g["x"] + 2, g["y"] + 4)) for g in schmieden + gerber]
            verworfen = set(self.werk_verworfen)
            erg = self._plan_nebenher("leder", lambda: W.holen(*P.kartenrahmen(we, hof_orte)),
                                      lambda k: P.plane(k, 0, fehlen_g, eisen, hof_orte, waffenlager_eingang=we,
                                                        vorhandene_eingaenge=vorhanden, ausgeschlossene_flaechen=verworfen))
            if erg is not None:
                plan, bericht = erg
                hat_g = sum(1 for a, _x, _y, _r, _e in plan.bauten if a == 16)
                if hat_g < fehlen_g:
                    if not hat_g:
                        self.werk_naechster = st["t"] + self.WERKPLAN_PAUSE
                        aus.append("PRODUKTION Gerberplan unvollstaendig: Gerber neu %d/%d am vorhandenen Waffenlager - naechster "
                                   "Versuch ab Tick %d; %s" % (hat_g, fehlen_g, self.werk_naechster, bericht))
                        return aus
                    self.gerber = len(gerber) + hat_g
                    aus.append("PRODUKTION Gerberplan nur teilweise (die Karte erlaubt nicht mehr): Gerber %d - genommen" % self.gerber)
                self.werk_plan, self.werk_abschnitt = list(plan.bauten), "leder"
                self.werkstaetten_sperren(ausbau)
                self.werk_index, self.werk_gebaut_ids, self.werk_versuche = 0, set(), 0
                self.werkstatt_tick, self.stufe = st["t"], 3
                aus.append("PRODUKTION Gerberplan am vorhandenen Waffenlager gespeichert: %s" % [
                    (NACH_TYP[a]["name"], x, y, r) for a, x, y, r, _e in self.werk_plan])

        # Werkstaetten werden nacheinander gebaut und jede wird in der echten Gebaeudeliste bestaetigt. Die alte
        # Sammelbestellung verschluckte einzelne Auftraege; danach fehlten dauerhaft einzelne Gerber. Wiederholen ist
        # absichtlich erlaubt, aber nie solange derselbe Auftrag noch im Auftragsbuch steht.
        if self.stufe in (1, 3) and self.werk_plan:
            while self.werk_index < len(self.werk_plan):
                art, x, y, r, _e = self.werk_plan[self.werk_index]
                treffer = [n for n in steht_bei(G, art, (x, y), 2) if n not in self.werk_gebaut_ids]
                if treffer:
                    self.werk_gebaut_ids.add(min(treffer, key=lambda n: max(abs(G[n]["x"] - x), abs(G[n]["y"] - y))))
                    self.werk_index += 1
                    self.werk_versuche = 0
                    continue
                break
            if self.werk_index >= len(self.werk_plan):
                abschnitt, anzahl = self.werk_abschnitt, len(self.werk_plan)
                self.werk_plan, self.werk_index, self.werk_versuche = [], 0, 0
                self.stufe = 2 if abschnitt == "schmiede" else 4
                aus.append("PRODUKTION Abschnitt %s mit %d Bauten bestaetigt" % (abschnitt, anzahl))
            else:
                art, x, y, r, _e = self.werk_plan[self.werk_index]
                # Fehlt die erste Kuh noch, darf ein frueher Gerber nicht die ganze Kette anhalten. Genau eine spaetere
                # Schmiede rueckt vor; sobald eine Kuh da ist, bleibt die geplante Folge Gerber -> Schmiede erhalten.
                if art == 16 and st.get("T51", 0) < 1:
                    j = next((j for j in range(self.werk_index + 1, len(self.werk_plan))
                              if self.werk_plan[j][0] == 13), None)
                    if j is not None:
                        self.werk_plan[self.werk_index], self.werk_plan[j] = self.werk_plan[j], self.werk_plan[self.werk_index]
                        art, x, y, r, _e = self.werk_plan[self.werk_index]
                        aus.append("PRODUKTION erste Kuh fehlt: genau eine Schmiede vorgezogen")
                kosten, bestand = kosten_spiel(art), vorrat(SP)
                reicht = all(bestand.get(w, 0) >= kosten.get(w, 0) for w in ("holz", "stein", "gold"))
                kuh_bereit = art != 16 or st.get("T51", 0) >= 1
                if (reicht and kuh_bereit and not BUCH.offen_bei(art, (x, y), 2)
                        and st["t"] - self.werk_letzter_versuch >= 80):
                    # Auch der exakte Planplatz muss zuerst durch die echte Platzsuche des Spiels. Der alte direkte
                    # BAUE-Befehl konnte auf rechnerisch freien, aber grafisch belegten Feldern bauen; sichtbare
                    # Gerueste/Fragmente und Baeume in Gebaeuden waren die Folge. Richtung 0 ist bis zur getrennten
                    # Sichtpruefung aller Drehungen die einzige freigegebene Ausrichtung.
                    if self.werk_versuche >= 2:
                        # Kein Fern-Ersatz: Ein solcher Bau ueberdeckte im 50er-Gegenlauf den Waffenlager-Eingang.
                        # Aktuelle Karte neu lesen und nur die noch fehlenden Werkstaetten erneut planen. Die ganze
                        # abgelehnte 4x4-Flaeche bleibt dabei gesperrt, damit derselbe Scheinplatz nicht erneut gewinnt.
                        abschnitt = self.werk_abschnitt
                        sperre = (x, y, x + 3, y + 3)
                        self.werk_verworfen.add(sperre)
                        self.werk_plan, self.werk_index, self.werk_gebaut_ids = [], 0, set()
                        self.werk_versuche = 0
                        self.stufe = 2 if abschnitt == "leder" else 0
                        aus.append("PRODUKTION %s-Plan verworfen: echte 4x4-Flaeche %s dauerhaft gesperrt, Neuplanung aus aktueller Karte" % (
                            abschnitt, sperre))
                        return aus
                    # Exakt der vom Wegplaner gepruefte Platz. Schon ein Feld Spielraum setzte im 100er-Gegenlauf eine
                    # Schmiede auf den Waffenlager-Eingang; wenn exakt nicht geht, wird stattdessen neu geplant.
                    gebaut, grund = baue_schnell(art, x, y, 0, zweck="Produktion-Werkstatt", mit_grund=True)
                    if gebaut:
                        self.werk_plan[self.werk_index] = (art, gebaut[0], gebaut[1], 0,
                                                           (gebaut[0] + 2, gebaut[1] + 4))
                    self.werk_letzter_versuch = st["t"]
                    if grund == "platz":
                        self.werk_versuche += 1
                    aus.append("PRODUKTION Werkstattbau %d/%d: %s Plan (%d,%d), Versuch %d%s" % (
                        self.werk_index + 1, len(self.werk_plan), NACH_TYP[art]["name"], x, y, self.werk_versuche,
                        " -> geprueft %s" % (gebaut,) if gebaut else " -> kein gueltiger Platz"))
        # Jede bestaetigte Schmiede beginnt sofort mit Keulen. Auf den letzten Gerber zu warten verschenkte in der
        # Gegenprobe mehrere komplette Schmiedezyklen.
        for n, g in eig.items():
            if g["typ"] == 13 and n not in self.umgestellt:
                befehl({"spielbefehl": {"nr": 33, "werte": [n, 21, g.get("uid", 0)]}}, 1.0, bis="SPIELBEFEHL")
                self.umgestellt.add(n)
        aus += self.waffenlager_nie_voll(st, L, eig, waffenlager, gold, holz, stein, feuer)
        if self.stufe < 4:
            return aus
        # Erst das echte Ergebnis des Bauauftrags macht die Wirtschaft fertig. Ein still gescheiterter Bau darf nicht
        # durch die Stufennummer als Erfolg gelten.
        fertig = (len(schmieden) >= self.schmieden and len(gerber) >= self.gerber
                  and len(waffenlager) >= 1
                  and len(hoefe) >= self.hoefe and len(minen) >= self.minen)
        if not fertig:
            if self.werkstatt_tick and st["t"] - self.werkstatt_tick > 500:
                aus.append("PRODUKTION wartet: gebaut %d/%d Schmieden, %d/%d Gerber, Waffenlager %d" % (
                    len(schmieden), self.schmieden, len(gerber), self.gerber, len(waffenlager)))
            return aus
        self.stufe = max(self.stufe, 4)
        v = vorrat(SP)
        rest = max(0, self.ziel - st.get("T26", 0))
        # Nur echte Zielueberschuesse werden verkauft. Vor dem gemeinsamen 50er-Deckel wird stattdessen die fehlende
        # Gegenware als 5er-Los gekauft und danach angeworben: So verschwinden produktive Keulen/Leder nicht und beide
        # Lieferketten bekommen wieder Lagerplatz. Einzelkauf bleibt aus, solange kein echter Spielbefehl dafuer belegt ist.
        for ware, name in ((21, "keule"), (23, "leder")):
            while v.get(name, 0) >= rest + 5:
                befehl({"spielbefehl": {"nr": 38, "werte": [1, ware]}}, 1.0, bis="SPIELBEFEHL")
                v[name] -= 5
                aus.append("PRODUKTION 5 %s Ueberschuss verkauft" % name)
        fehlt = waffenlager_ausgleich(v.get("keule", 0), v.get("leder", 0))
        if fehlt:
            ware = 21 if fehlt == "keule" else 23
            # Kauf plus Anwerbegold fuer das ganze Los muessen vorhanden sein; sonst wuerde der Kauf das Lager nur fuellen.
            if gold >= LOS_PREIS[ware] + 5 * KAEMPFER_GOLD:
                befehl({"spielbefehl": {"nr": 38, "werte": [0, ware]}}, 1.0, bis="SPIELBEFEHL")
                v[fehlt] = v.get(fehlt, 0) + 5
                gold -= LOS_PREIS[ware]
                aus.append("PRODUKTION Waffenlager-Ausgleich: 5 %s gekauft, danach Paare anwerben" % fehlt)
        kas = [n for n, g in eig.items() if g["typ"] == 9]
        paare = min(v.get("keule", 0), v.get("leder", 0), rest)
        # Vor Abschluss der gesamten Produktionswirtschaft wird kein Gold in Truppen gebunden. Danach muss die Kaserne
        # schon beim ersten voll bezahlbaren Paar kommen: 50/100 passen nicht gleichzeitig in das eine Waffenlager.
        if not kas and paare >= 1 and gold >= KAEMPFER_GOLD and stein >= preis(9, "stein"):
            aus.append("PRODUKTION Kaserne %s" % (kaserne_am_feuer(G),))   # 19.10. (1019h: fester Platz ohne Bauplatz)
        elif not kas and paare >= 1 and stein < preis(9, "stein") and gold >= STEIN_LOS_GOLD                 and st["t"] - getattr(self, "_stein_kauf", -10 ** 6) >= 100:
            # 19.10. (1019g, Green Haven: kaum Stein, die Kaserne kam nie - ohne sie wird kein Streitkolben angeworben)
            self._stein_kauf = st["t"]
            befehl({"spielbefehl": {"nr": 38, "werte": [0, WAREN_NR["stein"]]}}, 1.0, bis="SPIELBEFEHL")
            aus.append("PRODUKTION Stein fuer die Kaserne gekauft (5, Stein vorher %d von %d)" % (stein, preis(9, "stein")))
        if kas:
            werben = anwerbe_menge(self.ziel, st.get("T26", 0), v.get("keule", 0), v.get("leder", 0), feuer, gold)
            anwerbewelle(st, L, self.marken, aus, kas[0], werben)
        for n in range(1, self.ziel + 1):
            if st.get("T26", 0) >= n and n not in self.marken:
                self.marken[n] = st["t"]
                aus.append("KAEMPFER %d bei Tick %d" % (n, st["t"]))
        for name, wert in (("erste Keule", v.get("keule", 0)), ("erstes Leder", v.get("leder", 0))):
            if wert and name not in self.marken:
                self.marken[name] = st["t"]
                aus.append("MARKE %s bei Tick %d" % (name, st["t"]))
        return aus

def phase2(plan, minuten, tempo, mit_waechter=False, bis_tick=None, assassinen=0, trainingsstand=None, trainingsstand_ab=40,
           gold_ziel=None, streitkolben=0, weg="kauf"):
    global BEV_ZIEL, GZ
    schreib("== Phase 2: Echtzeit, Tempo %d, %d Minuten, Waechter %s" % (tempo, minuten, "an" if mit_waechter else "aus"))
    partie_pruefen()
    # Halte-Liste des Moduls ueberlebt das Laden einer Partie (04.10.: alte Eintraege zogen neue Assassinen mit
    # gleicher Nummer an fremde Plaetze zurueck - "sie sammeln sich nur und machen nichts")
    befehl({"halten": False}, 1.0, bis="HALTEN")
    import selfaware.game.ucp.befehl as befehlskanal
    befehlskanal.STRENG = True     # ab hier bricht jeder Modulfehler den Lauf laut ab
    w = STECK.klasse("waechter")(SP, posten=plan["lager_mitte"]) if mit_waechter else None
    # Daniel 24.11.2026 20:02/20:09/20:14 (Plan L1): EIN Lord-Modul fuehrt unseren Lord, jede Runde, an keine Einheitenart und keinen
    # Schalter gebunden (die alte Lord-Wache hing an streitkolben und lief seit Wochen nie - Versuch 4: Lord tot)
    lord_steuer = STECK.klasse("lord")(SP, begehbar=pruefe_begehbar, groesse=lambda typ: NACH_TYP.get(typ, {"b": 3})["b"])
    # Daniel 24.11.2026 19:56/21:47 (B1): brennt ein eigenes Gebaeude, wird es sofort abgerissen (macro/brandschutz.py)
    brand_steuer = STECK.klasse("brandschutz")(SP)
    # Daniel 24.11.2026 23:05/23:20 (W1): Gebaeude schlafen legen, Bauern anwerben, wieder wecken (macro/schlafwerbung.py, W0 = L188)
    schlaf_w = STECK.klasse("schlafwerbung")(SP)
    trupp = STECK.klasse("einzeln")(SP, pruefe_begehbar=pruefe_begehbar, wegtest=wegtest) if assassinen else None
    if trupp is not None and STOPP_TOTE == 0:
        trupp.RESERVE_PARKEN = False     # 19.10.: ohne Todesgrenze nehmen verletzte Assassinen sichere Ziele (assassinen.py)
    if trupp is not None:
        trupp.lies_haltung = lies_haltung        # 17.10.: Verfolgung nach Haltung (sicht.py)
    if trupp is not None and trainingsstand:
        # Kein Angriff: erst einen wiederholbaren Stand mit mindestens 40 gemeinsam angekommenen Assassinen sichern.
        trupp.angriff_aus = True
    if trupp is not None:   # S1 (Plan_Lord.md): was tut der Angriff auf den Lord, Runde fuer Runde
        trupp.wellen_protokoll = os.path.join(D, "angriff_live_%s%s.jsonl" % (time.strftime("%Y%m%d_%H%M%S"), LAUF_ENDUNG))
    wirt = STECK.klasse("wirtschaft")(plan, SP, baue_schnell, [nr for nr, _, _ in gebaeude_von(SP, 10)])
    if not V14:
        # 12.10. 01:49 (Daniel 01:46 "hier gibt es keinen Grund, das Vorratslager nicht umzuplatzieren"; 1012i: Umzug erst bei
        # 3.801-4.605, Holz verkauft, Holzfaeller standen): FRUEHER Umzug in einem Schritt - raeumen ab sofort (das Startholz
        # ist in Phase 1 verbaut), neues Lager genau am Plan-Platz, sobald das alte weg ist (lager_genau)
        wirt.umzug_ab, wirt.lager_genau, wirt.lager_ort = 0, True, tuple(plan["lager"])
        schreib("Lager: frueher Umzug an %s (Startlager raeumen und abreissen, neues in derselben Runde)" % (wirt.lager_ort,))
    if False:
        # 01:47 (1012j: Plan-Platz (78,256) "kein Platz im Umkreis 10", Holzfaeller standen mit 18 Holz; Daniel: "hier gibt es
        # keinen Grund, das Vorratslager nicht umzuplatzieren"): steht am Anker kein Lagerteil, sucht das Spiel selbst den
        # naechsten freien Lagerplatz (Platzsuche) im Umkreis 25 - der wird gebaut und ist ab dann der Anker
        if not [1 for _, x, y in gebaeude_von(SP, 10) if max(abs(x - wirt.lager_ort[0]), abs(y - wirt.lager_ort[1])) <= 10]:
            ort_l = freier_platz(10, wirt.lager_ort, 25)
            if ort_l:
                gebaut_l = baue_schnell(10, ort_l[0], ort_l[1], 3, zweck="Lager am Wald (Ausweichplatz)")
                if gebaut_l:
                    wirt.lager_ort = tuple(gebaut_l)
                    plan["lager"] = list(gebaut_l)
            schreib("Lager am Plan-Platz fehlte - Ausweichplatz %s, gebaut %s" % (ort_l, wirt.lager_ort))
        schreib("Lager: Startlager bleibt, Anker %s" % (wirt.lager_ort,))
    # Daniel 15.11.2026 22:29: "Theoretisch braucht es nie mehr als 4 Vorratslager ... sonst baut er einfach weitere ohne grund"
    # - immer hoechstens 4 Lagerplatz-Teile (vorher nur bei Streitkolben-Produktion 8, sonst unbegrenzt); Ueberschuss wird Gold
    wirt.lager_max_teile = LAGER_TEILE_MAX
    karte_laden()        # Begehbarkeit fuer kurze Rueckzuege - jetzt, solange das Spiel noch steht
    if trupp is not None:
        trupp.gelaende = list(_KARTE)   # einmal im Angriffsprotokoll: Gelände darf als Einfluss nicht vorab verschwinden
    lernlog = os.path.join(D, "ertrag_live_%s%s.jsonl" % (time.strftime("%Y%m%d_%H%M%S"), LAUF_ENDUNG))   # je Instanz: Serien laufen parallel
    # Daniel 22:39: jede Runde die ganze Lage (jede Einheit, jedes Gebaeude der Karte) - abfragbar mit lageprotokoll.py
    from selfaware.telemetry.lageprotokoll import Lageprotokoll
    try:      # B-182 (Daniel 10.11. 23:07): Schuss- und Gebaeudeziel der eigenen Einheiten aus dem Kern mitschreiben (S113, S114)
        from selfaware.game.kern_leitung import Leitung
        from selfaware.game.ucp.befehl import SPIEL as _SPIEL_ORDNER
        _kern_lage = Leitung(_SPIEL_ORDNER)
    except Exception as ex_k:
        _kern_lage = None
        schreib("Lageprotokoll ohne Kern (keine Tabelle eigen): %r" % (ex_k,))
    lage = Lageprotokoll(os.path.join(D, "lage_%s%s.jsonl.gz" % (time.strftime("%Y%m%d_%H%M%S"), LAUF_ENDUNG)), kern=_kern_lage)
    schreib("Lageprotokoll (jede Runde komplett): %s" % lage.pfad)
    # 17.11.2026 (#365, Daniel 19:04 "Ja, einbauen"): jede gelesene Weg-Ebene neben das Lageprotokoll (Plan_Wegaufzeichnung.md)
    import selfaware.services.wegkarte as _W_sichern
    _W_sichern.SICHERN_NACH = lage.pfad.replace("lage_", "wegebene_").replace(".jsonl.gz", ".txt.gz")
    schreib("Weg-Ebene (jedes Lesen): %s" % _W_sichern.SICHERN_NACH)
    # Daniel 17.11.2026 17:52 ("ja bauen solange du damit sicher so etwas sagen kannst"; docs/plans/Plan_Befehlsbuch.md): jeder Befehl an eigene
    # Einheiten (Kanal und Ring zum Kern) in ein Befehlsbuch neben dem Lageprotokoll, dazu die Stelle im Kern-Protokoll, an der diese Partie beginnt
    try:
        from selfaware.game.ucp.befehl import SPIEL as _SPIEL_B
        from selfaware.telemetry import befehlsbuch as _BB
        _kern_log = os.path.join(_SPIEL_B, "ucp", "villagestudio", "samurai_kern.log")
        _ziel_b = lage.pfad.replace("lage_", "befehle_").replace(".jsonl.gz", ".jsonl")
        if _BB.is_open():     # seit der Eroeffnung offen: weiterfuehren, Startstelle im Kern-Protokoll von dort
            _buch = _BB.move_book(_ziel_b, lage=os.path.basename(lage.pfad), spieler=SP, ab="phase2")
        else:
            _buch = _BB.open_book(_ziel_b, lage=os.path.basename(lage.pfad), kern_log=_kern_log,
                                  kern_ab=os.path.getsize(_kern_log) if os.path.exists(_kern_log) else None, spieler=SP)
        schreib("Befehlsbuch (jeder Befehl je Einheit): %s" % _buch)
    except Exception as ex_bb:
        schreib("Befehlsbuch NICHT offen - die Befehle je Einheit fehlen in dieser Partie: %r" % (ex_bb,))
    # B-182 Logbuch je Einheit (docs/plans/Plan_Unit_Status_Log.md; Daniel 12.11. 19:50: "Gedanken der Einheit ... oder Anweisungen des
    # Kriegsfuehrers zu jeder Einheit/Zeit", "Ohne Auftrag ist fuer mich das Schlimmste"): je Runde Absicht und Grund jeder eigenen
    # Einheit, Aenderungen als UNIT-Zeile in die Mitschrift, die ganze Tabelle ins Lageprotokoll (Schluessel "intents")
    from selfaware.micro.unit_log import UnitLog, collect_round
    ulog = UnitLog(SP)
    # B-182 Kettenpruefung je Befehl (Daniel 12.11. 22:34: "Wegberechnung -> Kern bekommt Befehle -> Ausfuehrung -> Aktion im
    # Spiel"): jeder Einheitenbefehl, der hinausgeht (Modulkanal und Kernring), wird bis ins Lagebild verfolgt
    global KETTE
    from selfaware.micro.chain_audit import ChainAudit
    import selfaware.game.ucp.befehl as kanal_kette
    # Daniel 13.11.2026 23:35 "Ja, umbauen": die Laufpruefung rechnet das Gelaende der gelaufenen Felder (Vermessung der Karte), sonst
    # wie bisher mit dem Tempowert je Runde - welcher Weg gilt, steht in der Mitschrift
    from selfaware.tools.experiments.gelaende_erheben import survey_file, tile_function
    vermessung = survey_file(plan.get("karte"))
    KETTE = ChainAudit(SP, tile=tile_function(vermessung) if vermessung else None)
    schreib("KETTE Laufpruefung: %s" % ("Gelaende aus %s" % os.path.basename(vermessung) if vermessung else
                                        "keine Vermessung fuer %s - Tempowert je Runde" % plan.get("karte")))
    kanal_kette.BEOBACHTER[:] = [KETTE.from_module]
    kampfschutz.ERFUELLT[:] = [KETTE.from_guard]   # S142: was der Kampfschutz zurueckhaelt, tut die Einheit schon
    if NEUBAU_SICHER:
        import selfaware.services.gefahrenzone as gefahrenzone
        GZ = gefahrenzone.Gefahrenzonen(SP, groesse=lambda typ: NACH_TYP.get(typ, {"b": 3})["b"])
    # 19.10. 18:25 Makro-Uebersicht (uebersicht.py) - der Waechter liest daraus, ob ein Feind steht oder laeuft
    import selfaware.services.uebersicht as UB_m
    UB = UB_m.Uebersicht(SP)
    if w is not None:
        w.uebersicht = UB
    es = None
    if ENDSPURT:
        # 19.10. (Daniel 16:51 "er koennte jetzt einsehen, ok ich bin schon verloren, lass versuchen den Gegner zu rushen"):
        # der Partievergleich laeuft mit; bricht unsere Wirtschaft ein, geht alles auf den Lord (endspurt.py)
        from selfaware.strategy.endspurt import Endspurt
        es = Endspurt(SP, lernlog)
    ausbau = STECK.klasse("ertragsplaner")(plan, SP, baue_schnell, wirt, s32(peek(PD + 0x2188)[0]), ende=ZIEL_TICK, protokoll=lernlog, wegtest=wegtest)
    ausbau.rohstoffe_extern = ROHSTOFFE_ALLE          # S170   # lernt im Spiel (Daniel 19:44)

    def gold_bremst(st, G):
        """Es sollen Assassinen her, aber das Gold reicht nicht fuer den naechsten (70 + B-Ruecklage) - oder Gold ist selbst
        das Ziel (gold_ziel, Testpartie gegen die leere KI)."""
        if gold_ziel and st.get("gold", 0) < gold_ziel:
            return True
        if streitkolben and st.get("T26", 0) < streitkolben and st.get("gold", 0) < KAEMPFER_GOLD + wirt.ruecklage(G)["gold"]:
            return True
        return bool(assassinen) and (assassinen < 0 or a_stand["lebend"] < assassinen) and st.get("gold", 0) < 70 + wirt.ruecklage(G)["gold"]

    def holz_verwerten(st, L, G):
        """Altes Lager: Holz verkaufen, solange Gold das Anwerben bremst (Daniel 06.10. 19:33, vorerst); sonst Holzfaeller."""
        if prod is not None:
            # Der Umzug ist Voraussetzung fuer die ganze Eisen- und Waffenwirtschaft. Reserviertes Holz darf deshalb
            # nicht unbegrenzt im alten Lager festgehalten werden. Reihenfolge: produktiver Holzfaeller, nuetzlicher
            # Wohnraum weit ausserhalb der Produktionsflaeche, erst als echte Notloesung Verkauf. Verkauft wird nur,
            # wenn die Gebaeudeliste belegt, dass mindestens ein Los tatsaechlich in den ALTEN Lagerteilen liegt.
            ort, text = ausbau.holzfaeller_statt_verkauf(st, L, G)
            if ort is not None:
                return ort, "Holzfaeller fuer Lagerumzug (%s)" % text
            alt_holz = sum(g.get("vorrat", 0) for n, g in G.items()
                           if n in wirt.alt and g.get("typ") == 10 and g.get("ware") == WAREN_NR["holz"])
            if alt_holz >= 5:
                haus = baue_schnell(1, BERGFRIED[0] - 7, BERGFRIED[1] - 2, 120,
                                    zweck="Lagerumzug-Fernhaus")
                if haus:
                    return haus, "Fernhaus statt Holzverkauf; alter Lagerbestand %d" % alt_holz
                befehl({"spielbefehl": {"nr": 38, "werte": [1, WAREN_NR["holz"]]}}, 1.0, bis="SPIELBEFEHL")
                ausbau.messer.verkauft("holz")
                return "verkauft", "weder Holzfaeller noch Fernhaus moeglich; %d Holz sicher im alten Lager" % alt_holz
            return None, "im alten Lager kein volles Holzlos mehr (%d); %s" % (alt_holz, text)
        if gold_bremst(st, G) and not V14:
            # v14+ nicht: E4 (23:06) verkaufte so beim Lagerumzug bei Tick 353 Startholz - am Anfang wird nicht angeworben
            befehl({"spielbefehl": {"nr": 38, "werte": [1, WAREN_NR["holz"]]}}, 1.0, bis="SPIELBEFEHL")
            ausbau.messer.verkauft("holz")
            return "verkauft", "Gold bremst das Anwerben"
        ort, text = ausbau.holzfaeller_statt_verkauf(st, L, G)
        if ort is None and (streitkolben or OHNE_ANGRIFF):          # 23:21: auch in der v5-Bauweise keine Huette als Holz-Abfluss
            # v15 (Daniel 22:29: "10 Haeuser helfen nur bedingt"; v14 baute 11 Huetten fuer 15 Leute, Platz 98): keine Huette
            # als Holz-Abfluss - Huetten nur als Puffer (Platz - Leute < 6). Holz bleibt fuer B (Seasoning vor der ersten
            # Holzlieferung), ein volles 20er-Los wird verkauft, wenn das Holz ueber der Ruecklage liegt.
            if st.get("holz", 0) - wirt.ruecklage(G)["holz"] >= 20:
                befehl({"spielbefehl": {"nr": 38, "werte": [1, WAREN_NR["holz"]]}}, 1.0, bis="SPIELBEFEHL")
                ausbau.messer.verkauft("holz")
                return "verkauft", "kein Holzfaeller-Platz (%s), Los ueber der Ruecklage" % text
            return None, text
        if ort is None and (streitkolben or OHNE_ANGRIFF):
            # v11: "kein erreichbarer Holzfaeller-Platz" -> das alte Lager wurde nie leer, der Umzug blieb bis 11.520 haengen.
            # Dann Huetten (Wohnplatz-Puffer, Daniel 21:55), sonst verkaufen - nie liegen lassen.
            if st.get("holz", 0) >= 5:
                h = baue_haus()
                if h:
                    return h, "Huette statt Holzfaeller (%s)" % text
            befehl({"spielbefehl": {"nr": 38, "werte": [1, WAREN_NR["holz"]]}}, 1.0, bis="SPIELBEFEHL")
            ausbau.messer.verkauft("holz")
            return "verkauft", "kein Holzfaeller-/Huettenplatz (%s)" % text
        return ort, text
    wirt.holz_verbauen = holz_verwerten
    wirt.b_versatz = B_VERSATZ
    global BUCH, ZWISCHENZIEL
    leder, hf_spaeter = None, []
    # Auftragsbuch und die allgemeinen Knoepfe in JEDER Bauweise (Lernkreis 23:20: sonst kann er nach einem Sieg der
    # v5-Bauweise nichts mehr verbessern; Daniel 22:08: jeder Bau wird geprueft - nicht nur in v14)
    from selfaware.execution.auftragsbuch import Auftragsbuch
    BUCH = Auftragsbuch(SP, ARBEITER_JE, NACH_TYP)
    ausbau.holz_max, ausbau.je_arbeiter, ausbau.huetten_je_baum = HF_MAX, JE_ARBEITER, HUETTEN_JE_BAUM
    ausbau.steuer_runter, ausbau.steuer_ende = STEUER_RUNTER, STEUER_ENDE
    ausbau.kasse, kasse = False, {"an": None}
    ausbau.kasse_grenze, ausbau.kasse_stufe = KASSE_GRENZE, KASSE_STUFE
    ausbau.kasse_modus = KASSE                       # ist die Kasse eingestellt, setzt NUR sie Stufe 11 (steuer_ende schweigt)
    ausbau.wachstum = bool(BEV_ZIEL)                 # bis zur Ziel-Bevoelkerung keine Steuer
    haus = None
    if KASSE == "haushalt":
        from selfaware.macro.haushalt import Haushalt
        haus = Haushalt(HAUSHALT_RAND, RATIONEN == "doppelt")
        haus.stufe = ausbau.steuer                   # Steuerstufe beim Start (PlayerData +0x2188)
        ausbau.steuer_extern = True                  # Steuer setzt nur noch der Haushalt (auch nach dem Endspiel)
        schreib("Haushalt: Boden Wachstum %.2f, Kasse %.2f (50 + Rand), Rationen %s, Gute Dinge %d, Regel 50 %s" % (
            WACHSTUM_BODEN / 100.0, (5000 + HAUSHALT_RAND) / 100.0, RATIONEN, GUTE_DINGE, REGEL50))
    if V14:
        wirt.umzug_ab, wirt.lager_genau, wirt.lager_ort = None, True, tuple(V14_PLAN["lager"])
        wirt.umzug_nach_b = UMZUG == "nachb"
        if UMZUG == "frueh":
            wirt.umzug_ab = 0
        elif UMZUG == "nein":
            wirt.alt = set()                    # die Startteile SIND das Lager - kein Abriss, kein neues
            wirt.lager_ort = BASIS_LAGER
            plan["lager"] = list(BASIS_LAGER)   # Planer misst Wege zum Lager am Bergfried
        schreib("Versuch: Umzug %s, Experiment (ohne Tempo-Regel) %s" % (UMZUG, EXPERIMENT))
        ausbau.ohne, ausbau.sperr = ({3, 5, 7, 20, 32} if STEIN_ZUERST else {20}), v14_sperrflaechen()
        RESERVIERT[:] = [((x, y, x + 9, y + 9), (x, y)) for x, y in (tuple(o) for o in wirt.B)]   # Apfelplantage 10x10
        ausbau.sperr = ausbau.sperr + [(r[0] - 1, r[1] - 1, r[2] + 1, r[3] + 1) for r, _ in RESERVIERT]
        hf_spaeter = [tuple(p) for p in v16_holzfaeller(plan)[HF_VORAB:]] if HF_VORAB is not None else []
        ausbau.holz_max, ausbau.je_arbeiter = HF_MAX, JE_ARBEITER
        ausbau.huetten_je_baum = HUETTEN_JE_BAUM
        schreib("v17: Holzfaeller je Baum %s, Holz kaufen bei untaetigen Bauern %s" % (HUETTEN_JE_BAUM, HOLZ_KAUFEN))
        schreib("v16: Holzfaeller hoechstens %s Felder vom Lager (Plan: %s), Planer nach Gewinn je Arbeiter: %s" % (
            HF_MAX, v16_holzfaeller(plan), JE_ARBEITER))
        schreib("v15: Holzfaeller vorab %s, spaeter %d aus dem Plan; Steinbrueche zuerst besetzen: %s; Lagerumzug nach B" % (
            HF_VORAB, len(hf_spaeter), STEIN_ZUERST))
        leder = LederKette({}) if weg != "produktion" else None
        schreib("v14: Auftragsbuch an; Steinbrueche %s, Joche %s, Lager %s (Umzug ab Tick %d), Leder: Hoefe %s, Gerberei %s, "
                "Waffenlager %s; Fruehabbruch: Steinbrueche+Joche bis %d, neues Lager bis %d" % (
                    V14_PLAN["brueche"], V14_PLAN["joche"] + V14_PLAN["joche_zwei"], V14_PLAN["lager"], V14_UMZUG_AB, V14_PLAN["hoefe"],
                    V14_PLAN["gerberei"], V14_PLAN["waffenlager"], V14_STEIN_BIS, V14_LAGER_BIS))
    schreib("Ertrags-Planer: Baukosten aus dem Spiel %s; Protokoll %s" % (
        {t: {w: v for w, v in k.items() if v} for t, k in ausbau.kosten.items()}, os.path.basename(lernlog)))
    schreib("Ertrags-Planer: " + ausbau.startwerte)
    schreib("Wirtschaft: Apfel A %s, B %s; alte Lagerteile %s" % (wirt.A, wirt.B, sorted(wirt.alt)))
    soeldner, geworben = None, 0
    a_stand = {"lebend": 0, "zuletzt": -10 ** 6}    # 19.10.: lebende Assassinen, Tick der letzten Anwerbung
    if not (UEBERNEHMEN or MENSCH_GEGNER):      # 20:05: im Spiel eines Menschen weder Kamera noch Tempo noch Pause anfassen
        befehl({"kamera": list(plan["lager_mitte"])}, 0.8)
        befehl({"tempo": tempo}, 0.5)
        befehl({"pause": False}, 0.5)
    ende, letzter_tick, stand, runde, t0 = time.time() + 60 * minuten, None, 0, 0, time.time()
    schreib("Tick | Holz Stein Eisen | Aepfel Brot | Beliebt | Leute/Platz (Feuer) | Holzf. Apfelb. | Ereignis")
    zeiten, diese_runde, feindlord = {}, {}, {}
    wirtschaft_tick, steuer_takte = None, []        # S158: Takt des letzten Wirtschaftslaufs, Takt jeder Steuerschleife
    stopp_grund = None
    def uhr(name, t0):
        zeiten[name] = zeiten.get(name, 0.0) + time.time() - t0
        diese_runde[name] = time.time() - t0
        return time.time()
    gold_marke = 1000
    kaempfer_marken = {}
    prod = Produktion(streitkolben, kaempfer_marken, plan.get("lager"), ZIEL_TICK) if streitkolben and weg == "produktion" else None
    # 18.10. (Daniel: "maximal 20 Assassinen, den Rest in Wirtschaft und Waffen; 30 Streitkolben pro Nomade, gestackt, eins
    # nach dem anderen"): weg=feldzug - kein Bilanz-Endspiel (die Wirtschaft bleibt), Ruestung laufend aus dem Gold ueber
    # der Ruecklage auf streitkolben lebende Kaempfer aufgefuellt, Angriff ueber feldzug.py; Assassinen ohne Lord-Angriff
    feldzug = bier = None
    brand = reiter = deckung = raid_e = None
    vorstoss = None                    # B-172: frueher Vorstoss der Schuetzen, Schalter vorstoss=ja
    raid_b = STECK.klasse("raidbestellung")(RAID_REIHENFOLGE)     # B-179: die eine Stelle, die entscheidet, was an Raid-Einheiten gekauft wird
    schreib("RAID-BESTELLUNG %s, Reihenfolge %s, ohne Angriff %s" % (type(raid_b).__name__, ",".join(RAID_REIHENFOLGE), OHNE_ANGRIFF))
    if RAIDS:
        # 19.10. (Daniel 16:57 "Sklaven am Anfang richtig OP ... wenn Feuer erkannt werden kann"): Feuer = fireDuration im
        # Gebaeudedatensatz (gemessen raid_messen.py: Sklave zuendet, das Gebaeude brennt allein ab)
        import selfaware.micro.tasks.raids as RA
        # B-129 (Daniel 19.10. 23:32 "Bogenschuetzen vor, mit Sklaven abgefackelt, nie lockergelassen"): Schleuderer decken
        # die Sklaven; Knopf deckung_soll (0 = aus)
        RA.DECKUNG_SOLL = DECKUNG_SOLL
        if SKLAVEN_SOLL is not None:
            RA.SKLAVEN_SOLL = SKLAVEN_SOLL
        _SKLAVEN_BASIS["soll"] = RA.SKLAVEN_SOLL     # Kern 89: der Startschalter bleibt die Untergrenze
        if REITER_SOLL is not None:
            RA.REITER_SOLL = REITER_SOLL
        if VORSTOSS:
            from selfaware.micro.tasks.vorstoss import Vorstoss     # die Zeile bleibt fuer die Code-Kennung, gebaut wird in RaidEinsatz
        raid_e = STECK.klasse("raideinsatz")(SP, BERGFRIED, lambda nr: peek(0xF98520 + nr * 0x32C + 0x14 + 702)[0] & 0xFFFF, STECK,
                                             VORSTOSS_BIS if VORSTOSS else None, list(_KARTE) or None)
        brand, reiter, deckung, vorstoss = raid_e.brand, raid_e.reiter, raid_e.deckung, raid_e.vorstoss
    # B-182 (Daniel 11.11. 21:48 auf die Frage "Sollen die Waechter ueber die Wegfuehrung laufen und unter Beschuss angreifen duerfen?":
    # "Ja, freigeben"): eine Wegfuehrung je Partie fuer Raid und Waechter; der Lenker rechnet sie einmal je Runde am Rundenende
    wegf = raid_e.weg if raid_e is not None else None
    if wegf is None and w is not None:
        from selfaware.baukasten import raid as RB_w
        from selfaware.micro.wegfuehrung import Wegfuehrung
        wegf = Wegfuehrung(SP, list(_KARTE) or None, trotz_gefahr=RB_w.TROTZ_GEFAHR)
    if raid_e is not None:
        raid_e.weg_selbst = False
    if trupp is not None and wegf is not None:
        # 16.11.2026 (#365): Assassinen-Wegpunkte auf Felder, die die Weg-Ebene des Spiels erlaubt (dieselbe Karte wie die Wegfuehrung)
        trupp.feld_nah = wegf.erreichbar_nah   # 16.11.2026: im Gebiet der Einheit (Probe 16)
    erster_angriff_uebergeben(raid_e, wegf)            # S167
    if raid_e is not None:
        vorstoss = raid_e.vorstoss                      # Daniel 23:11: der Vorstoss der Eroeffnung (erster_angriff_uebergeben)
    wegf_karte_runde = None           # B-182: Runde der letzten Weg-Ebene fuer die Wegfuehrung
    wegf_karte_geb = None             # S146: {Gebaeude: Art} beim letzten Lesen - kommt eines dazu, wird neu gelesen
    if w is not None:
        w.weg = wegf
    if weg == "feldzug" and streitkolben:
        from selfaware.micro.tasks.feldzug import Feldzug
        feldzug = STECK.klasse("feldzug")(SP, BERGFRIED, LORD_SCHUTZ_BIS, n=streitkolben)

        def feldzug_weg(L_, G_, start, ziel):
            """19.10.: Weg mit dem geringsten Beschuss (schussfeld wie bei den Assassinen), letzter Punkt = ziel."""
            if trupp is None or not getattr(trupp, "gelaende", None):
                return [ziel]
            import selfaware.services.schussfeld as schussfeld
            try:
                wp = schussfeld.sicherer_weg(trupp.gelaende, L_, SP, start, ziel, gitter=trupp._gitter(L_, G_))[0]
            except Exception:
                wp = []
            return list(wp) if wp else [ziel]
        feldzug.wegplaner = feldzug_weg
    raid_laeuft = raid_e is not None and (feldzug is not None or OHNE_ANGRIFF)     # B-179: ohne Schalter nur mit Feldzug, so war es bisher
    if feldzug is not None or OHNE_ANGRIFF:
        # 19.10. (Daniel: "warum wird keine Waffenproduktion gebaut? Wenn die Streitis es nicht schaffen, muesste teuer
        # nachgebaut werden - longterm denken"): produktion=ja - eigene Kette (Minen, Schmieden, Kuhhoefe, Gerber), Groesse
        # aus PRODUKTION_FENSTER (30 Kaempfer in so vielen Ticks); bis sie steht, nur bei grossem Ueberschuss Markt-Kauf
        # 19.10. (Startkarte The Killing Plains: 59 Hofplaetze 10x10 auf unserer Seite, 7 davon bis 50 Felder - bis zur
        # Spielmitte belegt der Planer alle mit Apfelplantagen): Kuhhof- und Hopfenplaetze gleich zu Beginn vom Spiel holen
        # und fuer andere Bauten sperren (ausbau.sperr, 1 Feld Rand)
        reserve = []
        if PRODUKTION and feldzug is not None:
            prod = Produktion(streitkolben, kaempfer_marken, plan.get("lager"), PRODUKTION_FENSTER + 5000)
            reserve += [(33, q) for q in prod.hof_orte[:prod.hoefe]]
            schreib("PRODUKTION fuer den Feldzug: %d Minen, %d Schmieden, %d Gerber, %d Hoefe (Plaetze %d, vom Spiel geprueft)" % (
                prod.minen, prod.schmieden, prod.gerber, prod.hoefe, len(prod.hof_orte)))
        if BIER:
            from selfaware.macro.bierkette import Bierkette
            # 19.10. (1018x: die dritte Brauerei stand auf einem fuer Kuhhoefe reservierten Platz): reservierte Flaechen
            # (ausbau.sperr) meidet die Bierkette - ausser fuer die eigenen Hopfen-Reserven
            # 19.10. (1018z: Hopfenfarm 2 und 3 standen auf den Kuhhof-Reserven (93, 277) und (106, 290) - "ausser fuer die
            # eigenen Hopfen-Reserven" galt fuer ALLE Reserven): Hopfen darf nur auf seine eigenen Reserven
            hopfen_sperr = []

            def bier_plaetze(typ, kern, r):
                b = NACH_TYP[typ]["b"]
                sperr = [s for s in (getattr(ausbau, "sperr", None) or []) if not (typ == 31 and s in hopfen_sperr)]
                return [q for q in plaetze_live(typ, kern, r)
                        if not any(q[0] <= s[2] and q[0] + b - 1 >= s[0] and q[1] <= s[3] and q[1] + b - 1 >= s[1] for s in sperr)]
            bier = STECK.klasse("bierkette")(SP, lambda typ, x, y, r: baue_schnell(typ, x, y, r, zweck="Bierkette"), bier_plaetze, preis)
            belegt = [q for _t, q in reserve]
            hopfen = [q for q in plaetze_live(31, BERGFRIED, 80)
                      if all(abs(q[0] - o[0]) >= 10 or abs(q[1] - o[1]) >= 10 for o in belegt)][:bier.RESERVE]
            bier.reserviert = list(hopfen)
            reserve += [(31, q) for q in hopfen]
            hopfen_sperr[:] = [(x - 1, y - 1, x + NACH_TYP[31]["b"], y + NACH_TYP[31]["b"]) for x, y in hopfen]
        if reserve:
            ausbau.sperr = list(getattr(ausbau, "sperr", None) or []) + [
                (x - 1, y - 1, x + NACH_TYP[t_]["b"], y + NACH_TYP[t_]["b"]) for t_, (x, y) in reserve]
            schreib("RESERVE fuer Hoefe/Hopfen (fuer Aepfel gesperrt): %s" % [(NACH_TYP[t_]["name"], q) for t_, q in reserve])
        if trupp is not None:
            trupp.lord_aus = True
    if trupp is not None and LORD_SOFORT:           # S162
        trupp.lord_aus, trupp.LORD_SPAETESTENS = False, 0
    if prod:
        BEV_ZIEL = max(BEV_ZIEL, prod.bevoelkerung_ziel)
        schreib("PRODUKTION skaliert auf Ziel %d: Minen %d, Schmieden %d, Gerber %d, Hoefe %d, Holzfaeller %d, Bevoelkerung %d" % (
            prod.ziel, prod.minen, prod.schmieden, prod.gerber, prod.hoefe, prod.holzfaeller, BEV_ZIEL))
        # Die Zielkette baut exakt die fuer Ziel und Zeit berechneten Minen selbst; der allgemeine Gewinnplaner darf weder davor denselben
        # Platz doppelt bestellen noch danach ueber den gemessenen Bedarf hinaus weitere Minen setzen.
        # 19.10.: im Feldzug laeuft die normale Wirtschaft weiter (Nahrung, Holz, Verkauf) - die Waffenkette kommt nur dazu
        if feldzug is None:
            ausbau.ohne = set(getattr(ausbau, "ohne", set())) | {3, 5, 7, 32}
    endspiel = {"fertig": False, "tabelle": None}
    fruehpruefung = {}
    # Stillstand-Waechter (Daniel 17:22 "das Vorratslager ist voll - sollte direkt auffallen"; 22:37 "ja mach weiter"):
    # wartet ein Lagertraeger (Holzfaeller Zustand 7, Getreidebauer Zustand 9, andere mit Ware ab 1.500 Ticks) und ist kein
    # Lagerteil leer, wird ein Lagerteil angebaut - die Wirtschaft zaehlte nur Holz als unterwegs. Proben:
    # src/selfaware/tools/checks/stillstand_trocken.py (11 Faelle) und stillstand_live.py (22:51 bestanden: Anbau nach 325 Ticks Stillstand)
    import selfaware.macro.brotbau as BB
    brot_bau = STECK.klasse("brotbau")(plan.get("brot"), SP, wirt.lager_ort, plan["kornspeicher"],
                          lambda typ, x, y, r: baue_schnell(typ, x, y, r, zweck="Brot"), kosten_spiel) if plan.get("brot") else None
    jagd_bau = STECK.klasse("jagdbau")(plan.get("jaeger"), SP, lambda typ, x, y, r: baue_schnell(typ, x, y, r, zweck="Jagd"),
                          kosten_spiel) if plan.get("jaeger") else None
    if jagd_bau is not None:
        # nur EIN Weg zum Jaeger: plant die Nahrungswahl Jaeger, baut der Ertragsplaner/Kausal keine eigenen (Daniel 23:20)
        ausbau.ohne = set(getattr(ausbau, "ohne", set())) | {7}
    import selfaware.runtime.live.stillstand as STW
    still_w = STW.Stillstand(SP, lambda n: peek(0xF98520 + 0x14 + int(n) * 0x32C + 0x184)[0],
                             lambda: baue_schnell(10, wirt.lager_ort[0], wirt.lager_ort[1], 10, zweck="Stillstand"),
                             lambda: BUCH is not None and any(a["typ"] == 10 for a in BUCH.offen), max_teile=LAGER_TEILE_MAX)
    serie, fortgesetzt, ende_grund = PT.Serie(), 0, None      # 18.10. (1v1 robust, partner.py)
    korn = None                                                # 18.10.: Kornring (kornring.py), sobald ein Kornspeicher steht
    graben = None                                              # 19.10.: Burggraben um den Kornspeicher (kornring.Graben)
    fallen = None                                              # 19.10.: Fallenwache (fallenwache.py)
    probe = {"fehler": FEHLERPROBE, "pause": PAUSEPROBE}
    while time.time() < ende and not os.path.exists(os.path.join(_workspace.STATE, 'STOP')):
        try:
            tz = time.time()
            befehlskanal.belege()
            st, L, G = runde_lesen()
            # S158: volle Runde (mit Wirtschaft) oder nur Steuerung der Einheiten
            t_v = (st or {}).get("t", 0)
            voll = (not SCHNELLE_STEUERUNG or bool(streitkolben) or wirtschaft_tick is None
                    or t_v - wirtschaft_tick >= WIRTSCHAFT_TAKTE or t_v < wirtschaft_tick)
            steuer_takte.append(t_v)
            hunger_r = False
            if voll and st and HEER_ANTEIL > 0 and wirt is not None:
                wirt.heer_einnahme(st.get("gold", 0), HEER_ANTEIL)     # B-132 Heereskasse
            if st:
                roh_l = lage.schreibe(st)
                kampfschutz.stand(L, G)   # B-182 S118/S122: wer gerade gegen welches Ziel kaempft, fuer den Befehlsweg
                try:      # B-182 Kettenpruefung: offene Befehle gegen das Lagebild und den Kernstand dieser Runde
                    KETTE.tick = st.get("t", 0)
                    eigen_k = ({n: e for n, e in lage.welt.einheiten.items() if e.get("besitzer") == SP}
                               if lage.welt is not None else {})
                    for z_k in KETTE.check(st.get("t", 0), L, G, eigen_k):
                        print(z_k, flush=True)
                    if voll and runde % 100 == 0:
                        print(KETTE.summary(), flush=True)
                except Exception as ex_k:
                    print("KETTE FEHLER %r - Partie laeuft weiter" % (ex_k,), flush=True)
                # 19.10. 18:25 MAKRO (uebersicht.py, Daniel 18:07 "was habe ich, was haben die Gegner, wer davon was und wo"):
                # Verbaende + Bewegung je Einheit; alle ZEILE_RUNDEN Runden eine LAGE-Zeile in die Mitschrift
                if UB is not None and L:
                    try:
                        UB.runde(st.get("t"), L, G)
                        if UB.runden % UB_m.ZEILE_RUNDEN == 1:
                            print(UB.zeile([(g["x"], g["y"]) for g in G.values() if g["besitzer"] == SP]), flush=True)
                    except Exception as ex_u:
                        print("UEBERSICHT FEHLER %r" % (ex_u,), flush=True)
                if GZ is not None:
                    # B3 (Daniel 21:47): Brand und Bodenfeuer sperren den Neubau in ihrem Umkreis (services/gefahrenzone.py)
                    from selfaware.micro import wegfuehrung as WF_gz
                    GZ.runde(st.get("t"), G, boden=WF_gz.bodenfeuer())
                    ausbau.gefahr = GZ.rechtecke()
                try:
                    for z_b in brand_steuer.schritt(G, st.get("t", 0), lambda nr: befehl({"abreissen": {"nr": nr}}, 0.8, bis="ABREISSEN")):
                        print(z_b, flush=True)
                except Exception as ex_b:                      # der Brandschutz beendet nie die Partie, meldet aber laut
                    print("BRANDSCHUTZ FEHLER %r - Partie laeuft weiter" % (ex_b,), flush=True)
                # 19.10. HUNGER-NOTKAUF (Regel 50; 1018l/1018m: Regelbruch bei Beliebtheit 48,5/48,75 - ab ~35.000-42.000 keine
                # Nahrung, die Beliebtheit fiel 100 -> 92 -> 76 -> 49, Gold war zeitweise da (158-174), floss aber in Assassinen,
                # Notwerbung und Holz; der Wochen-Notkauf im Haushalt verlangt 150 freies Gold ueber der Ruecklage): Nahrung 0 und
                # Beliebtheit unter HUNGER_BELIEBT -> ZUERST in der Runde ein 5er-Los Aepfel, sobald das Gold dafuer reicht (L65: 8 je
                # Stueck), vor allen anderen Ausgaben
                nahrung_n = sum(st.get(w_n, 0) for w_n in ("apfel", "brot", "kaese", "fleisch"))
                # 19.10. 17:51 (Rang 1, Daniel "ja mach Rang 1"; 1018n: der Notkauf bei Nahrung 0 kaufte je Runde ein Los, dazwischen
                # 3.000 Ticks ohne Essen, Beliebtheit 88,75 -> 48,25): HUNGER schon am Puffer, so viele Lose wie das Gold hergibt
                # (hoechstens HUNGER_LOSE je Runde), und solange Hunger herrscht, wirbt niemand an (Assassinen, Notwerbung, Raids)
                hunger_r = nahrung_n <= nahrung_puffer(st.get("leute", 0)) and st.get("beliebt", 10000) < HUNGER_BELIEBT
                lose_h = min(st.get("gold", 0) // APFEL_LOS_GOLD, HUNGER_LOSE) if hunger_r and voll else 0
                for _ in range(lose_h):
                    befehl({"spielbefehl": {"nr": 38, "werte": [0, WAREN_NR["apfel"]]}}, 1.0, bis="SPIELBEFEHL")
                if lose_h:
                    schreib("HUNGER-NOTKAUF bei Tick %s: %d x 5 Aepfel (Nahrung %d, Beliebtheit %.2f, Gold %d) - Werbung ruht" % (
                        st.get("t"), lose_h, nahrung_n, st.get("beliebt", 0) / 100.0, st.get("gold", 0)))
                if voll and es is not None and roh_l:
                    try:
                        es.runde(st.get("t"), st, *roh_l)
                    except Exception as ex_e:            # ein Fehler im Endspurt beendet nie die Partie
                        schreib("ENDSPURT FEHLER %r - Endspurt aus, Partie laeuft weiter" % (ex_e,))
                        es = None
            tz = uhr("lesen", tz)
            if PARTNER:
                # 18.10.: der andere Lenker hat aufgehoert - Regelbruch/Niederlage entscheidet die Partie fuer uns, ein Absturz
                # nicht (sein Platz bleibt dann ungesteuert, wir spielen weiter)
                m_p = ENDE.neu_vom_partner()
                if m_p and m_p["art"] in PT.SIEG_DURCH:
                    ende_grund = ("sieg", "Spieler %s: %s (%s)" % (m_p["sp"], m_p["art"], m_p["grund"]))
                    schreib("SIEG bei Tick %s: Spieler %s hat die Partie verloren - %s: %s (Tick %s)" % (
                        st.get("t"), m_p["sp"], m_p["art"], m_p["grund"], m_p["tick"]))
                    break
                if m_p:
                    schreib("1v1: der Lenker von Spieler %s hat aufgehoert (%s: %s, Tick %s) - Partie laeuft weiter, sein Platz "
                            "ist ab jetzt ungesteuert" % (m_p["sp"], m_p["art"], m_p["grund"], m_p["tick"]))
            if probe.get("fehler") is not None and st.get("t", 0) >= probe["fehler"]:
                probe["fehler"] = None
                raise RuntimeError("FEHLERPROBE bei Tick %d (Pruefschalter fehlerprobe)" % st["t"])
            if probe.get("pause") is not None and st.get("t", 0) >= probe["pause"]:
                probe["pause"] = None
                schreib("PAUSEPROBE: Lenker haelt das Spiel bei Tick %d an (Pruefschalter pauseprobe)" % st["t"])
                befehl({"pause": True}, 0.5)
            if bis_tick and st.get("t", 0) >= bis_tick:
                ende_grund = ("ende", "bis_tick %d erreicht" % bis_tick)
                break
            # Goldmarken (Daniel 06.10.: "wie man am schnellsten 10k Gold bekommt") - jede 1.000 einmal, am Ziel Schluss
            while gold_ziel and st.get("gold", 0) >= gold_marke and gold_marke <= gold_ziel:
                schreib("GOLD-MARKE %d bei Tick %d" % (gold_marke, st.get("t", 0)))
                gold_marke += 1000
            if gold_ziel and st.get("gold", 0) >= gold_ziel:
                schreib("GOLD-ZIEL %d erreicht bei Tick %d" % (gold_ziel, st.get("t", 0)))
                break
            if voll:
                runde += 1
                wirtschaft_tick = t_v
            if not st:
                continue
            if st.get("over") == 0 and st.get("ansicht") not in (14, 16):
                # 07.10. (Lauf 24/27/50/51: Daniel schaut zu, Ansicht 16 bei pause 0 -> Abbruch, Lauf verloren): Ansicht 16 ist
                # Spiel mit offenem Menue (Spiel laeuft weiter) und zaehlt wie 14; andere Ansicht: warten, nach 120 s abbrechen
                if "ansicht_weg" not in fruehpruefung:
                    fruehpruefung["ansicht_weg"] = time.time()
                    schreib("ANSICHT %s bei Tick %s (von aussen?) - Lenker wartet" % (st.get("ansicht"), st.get("t")))
                if time.time() - fruehpruefung["ansicht_weg"] < 120:
                    time.sleep(0.5)
                    continue
            else:
                fruehpruefung.pop("ansicht_weg", None)
            if st.get("over") != 0 or st.get("ansicht") not in (14, 16):
                # Spielende deutlich melden (Daniel 05.10. 00:44): wer hat wessen Lord getoetet? (PlayerData +8720)
                if st.get("over") == 1:
                    # 24.11.2026 (1v2-Partie Versuch 4: 60 Runden "KeyError: 3", SamurAI auf Platz 3, gelesen wurden nur Spieler 1-2):
                    # alle 8 Plaetze lesen, Gegner = wer einen lebenden Lord hat oder dessen Lord getoetet wurde
                    getoetet = {sp: s32(peek(0x0115BDF8 + sp * 0x39F4 + 8720)[0]) for sp in range(1, 9)}
                    team = {s: peek(TEAM_ADRESSE + s)[0] & 0xFF for s in range(1, 9)}
                    ende = spielende(getoetet, SP, {o for (o, _x, _y) in lords()}, team)
                    feinde = ende[1] if ende and ende[0] == "sieg" else []
                    if ende and ende[0] == "sieg":
                        ende_grund = ("sieg", "Lord des Gegners getoetet")
                        schreib("SIEG bei Tick %d: %s" % (st["t"], ", ".join("Lord von Spieler %d getoetet durch Spieler %d" % (
                            sp, getoetet[sp]) for sp in feinde))); break
                    if getoetet[SP] > 0:     # 19.10. (1v1): unser Lord = Spieler SP (vorher fest Spieler 1)
                        ende_grund = ("niederlage", "unser Lord getoetet durch Spieler %d" % getoetet[SP])
                        schreib("NIEDERLAGE bei Tick %d: unser Lord getoetet durch Spieler %d" % (st["t"], getoetet[SP])); break
                schreib("ABBRUCH - Testbedingung weg: %s" % {k: st.get(k) for k in ("ansicht", "over", "pause", "t")}); break
            if letzter_tick is not None and st["t"] - letzter_tick > 400:
                schreib("WARNUNG: Runde dauerte %d Ticks (%d -> %d) - Waechter war so lange blind; Zeit der Runde davor: %s" % (
                    st["t"] - letzter_tick, letzter_tick, st["t"], ", ".join("%s %.2f s" % kv for kv in sorted(diese_runde.items(), key=lambda kv: -kv[1]))))
            diese_runde.clear()
            # 18.10. (1018o: Abbruch bei Tick 14.621 - die Spielzeit stand 1,7 s ohne Pause, 4 Runden zu je 0,4 s): Stillstand in
            # SEKUNDEN messen, nicht in Runden - der schnellere Lenker machte aus "4 Runden" einen Ausrutscher von gut 1 Sekunde
            if st["t"] != letzter_tick:
                if stand and time.time() - stand >= 1.0:
                    schreib("SPIELZEIT stand %.1f s bei Tick %s (Pause %s)" % (time.time() - stand, letzter_tick, st.get("pause")))
                stand, fortgesetzt = 0, 0
            elif not stand:
                stand = time.time()
            elif time.time() - stand >= 30 and MENSCH_GEGNER:
                # 19.10. 19:30: gegen einen Menschen - er darf pausieren, so lange er will; die KI setzt nie fort und bricht nie ab
                if not fruehpruefung.get("mensch_pause"):
                    schreib("SPIELZEIT steht bei Tick %d - der Mensch hat pausiert, die KI wartet" % st["t"])
                fruehpruefung["mensch_pause"] = True
                stand = time.time()
            elif time.time() - stand >= 30:
                # 18.10. (1018b/c/d: der Partner hielt das Spiel an, dieser Lenker brach nach 30 s ab): mit Partner das Spiel
                # fortsetzen (hoechstens partner.FORTSETZEN_MAX Mal in Folge), ohne Partner wie bisher abbrechen
                if PT.stillstand(time.time() - stand, fortgesetzt, PARTNER) == "fortsetzen":
                    fortgesetzt += 1
                    schreib("SPIELZEIT steht seit %.0f s bei Tick %d (Pause %s) - 1v1: Spiel fortgesetzt (%d. Mal)" % (
                        time.time() - stand, st["t"], st.get("pause"), fortgesetzt))
                    befehl({"pause": False}, 0.5)
                    stand = time.time()
                else:
                    ende_grund = ("absturz", "Spielzeit steht bei %d" % st["t"])
                    schreib("ABBRUCH - Spielzeit steht bei %d (seit %.0f s)" % (st["t"], time.time() - stand)); break
            letzter_tick = st["t"]
            if REGEL50 and st.get("t", 0) > 0 and st.get("beliebt", 10000) < 5000:
                schreib("REGELBRUCH bei Tick %d: Beliebtheit %.2f unter 50 - Lauf abgebrochen" % (st["t"], st["beliebt"] / 100.0))
                ende_grund = ("regelbruch", "Beliebtheit %.2f unter 50" % (st["beliebt"] / 100.0))
                break
            if voll:
                ausbau.beobachte(st, L, G)    # Buchfuehrung des Planers: Zugang je Ware seit der letzten Runde
            eig = [g for g in G.values() if g["besitzer"] == SP]
            gebs = [(g["x"] + NACH_TYP.get(g["typ"], {"b": 2})["b"] // 2, g["y"] + NACH_TYP.get(g["typ"], {"b": 2})["b"] // 2)
                    for g in eig if g["typ"] in EIGENE_ARTEN]
            tz = time.time()
            # 19.10. (1018y: das "Stapeln" des Waechters holte die angreifenden Streitkolben alle 5 Runden heim): Feldzug-Truppen
            # ausnehmen
            # 19.10. (Daniel, 1019b: "die lassen sich einfach angreifen ohne Grund"): solange der Feldzug sammelt, sind seine
            # Streitkolben Reserve des Waechters - nur bei einer Bedrohung und nur, wenn die Gefechtsbewertung den Angriff lohnt
            if feldzug is not None and es is not None and es.aktiv:
                feldzug.heimwache = set()          # 19.10. Endspurt: die Heimwache zieht mit
            elif feldzug is not None:
                # 19.10. (Daniel, 1019f: "nur zum Verteidigen ist das Overkill ... danach besser verteilen um auch zu raiden"):
                # eine kleine Heimwache bleibt am Bergfried (zuerst Schuetzen, dann Nahkaempfer, die naechsten am Bergfried, nur
                # wer hoechstens 40 Felder weg ist), alle anderen Truppen sind das Heer des Feldzugs
                import selfaware.micro.tasks.feldzug as FZ
                heer_alle = {n: e for n, e in L.items() if e["besitzer"] == SP and e["typ"] in FZ.HEER
                             and (vorstoss is None or n not in vorstoss.mitglieder)}
                hw = {n for n in feldzug.heimwache if n in heer_alle}
                nah_heim = lambda n: max(abs(heer_alle[n]["x"] - BERGFRIED[0]), abs(heer_alle[n]["y"] - BERGFRIED[1]))
                for arten, soll in ((FZ.FERN_REICH, HEIM_FERN), (None, HEIM_NAH)):
                    drin = [n for n in hw if (heer_alle[n]["typ"] in FZ.FERN_REICH) == (arten is not None)]
                    frei = sorted((n for n in heer_alle if n not in hw and (heer_alle[n]["typ"] in FZ.FERN_REICH) == (arten is not None)
                                   and nah_heim(n) <= 40), key=nah_heim)
                    hw |= set(frei[:max(0, soll - len(drin))])
                feldzug.heimwache = hw
            if feldzug is not None and vorstoss is not None:
                feldzug.ausgeliehen = set(vorstoss.mitglieder)
            if feldzug is not None and raid_e is not None and raid_e.nahkampf.mitglieder:     # B-181: Raid-Nahkaempfer gehoeren nicht dem Feldzug
                feldzug.ausgeliehen = set(getattr(feldzug, "ausgeliehen", None) or ()) | raid_e.nahkampf.mitglieder
            reserve_w = feldzug.einheiten(L) if feldzug is not None and feldzug.phase == "sammeln" else set()
            ausgenommen_w = set(trupp.mitglieder if trupp else ()) | ((feldzug.einheiten(L) - reserve_w) if feldzug is not None else set())
            if brand is not None:          # 19.10.: Raid-Sklaven und -Reiter gehoeren nicht dem Waechter und graben nicht
                ausgenommen_w |= brand.einheiten(L) | reiter.einheiten(L) | raid_e.nahkampf.mitglieder
            if vorstoss is not None:       # B-172: im Vorstoss gehoeren sie nicht dem Waechter; beim Alarm gibt der Vorstoss sie frei
                ausgenommen_w |= vorstoss.anspruch(st["t"], L)   # 13.11. Partie 6: auch die, die er in dieser Runde erst aufnimmt
            ausgenommen_w |= graben.graeber if graben is not None and not graben.fertig else set()   # 19.10.: Graeber graben
            # Kern 120 (Daniel 22.11.2026 16:50 "Deine räte"): der Kern verteidigt selbst - Einheiten seiner Arten bekommen weder Rollen noch
            # Waechter-Befehle (Lauf 111: bis zu 3 von 19 "verteidigen", auch Kern-Arten - zwei Chefs)
            from selfaware.micro import rollen as RO_k
            from selfaware.micro.tasks import nahkampf as NK_k

            ausgenommen_w |= RO_k.kern_einheiten(L, SP, NK_k.KERN_GRUPPE)
            rollen_text = None
            if raid_e is not None and w is not None:
                # Daniel 13.11.2026 23:07 "Was macht der gegner und wird verteidigung, raid oder angriff gebraucht? Und dann wird bestimt
                # was pro einheit passiert", 23:14 "Ja, bauen": Rolle je Einheit jede Runde neu (micro/rollen.py). Kandidaten sind alle,
                # die der Nahkampf-Raid fuehren kann und die kein anderes Modul fuehrt - auch die Starttruppen
                import selfaware.micro.rollen as RO
                import selfaware.micro.tasks.nahkampf as NKR
                nk = raid_e.nahkampf
                eigen_alle = {n for n, e in L.items() if e["besitzer"] == SP and e.get("leben", 1) > 0}
                kand = {n for n in eigen_alle if L[n]["typ"] in NKR.KANN} - (ausgenommen_w - nk.mitglieder) - reserve_w
                rollen, rollen_text = RO.verteilen(L, gebs, SP, kand, geschuetzt=eigen_alle, raid=True)
                raid_neu = {n for n, r in rollen.items() if r == RO.RAID}
                nk.zuteilen(raid_neu, set(rollen) - raid_neu)
                ausgenommen_w = (ausgenommen_w - (set(rollen) - raid_neu)) | raid_neu
            try:
                lord_ereignis = lord_steuer.schritt(L, G, st.get("t", 0), lambda c: befehl(c, 1.0))
            except Exception as ex_lord:                   # ein Fehler im Lord-Modul beendet nie die Partie, wird aber laut gemeldet
                lord_ereignis = ["LORD-MODUL FEHLER %r - Partie laeuft weiter" % (ex_lord,)]
                lord_steuer.frei = True
            if lord_steuer.nr is not None and not lord_steuer.frei:
                ausgenommen_w = set(ausgenommen_w) | {lord_steuer.nr}       # in Gefahr fuehrt ihn nur das Lord-Modul
            ereignis = w.schritt(L, gebs, ausgenommen=ausgenommen_w, reserve=reserve_w) if w is not None else []
            ereignis += lord_ereignis
            if rollen_text and rollen_text != getattr(raid_e, "rollen_text", None):    # eine Zeile je Aenderung
                ereignis.append("ROLLEN: " + rollen_text)
                raid_e.rollen_text = rollen_text
            if feldzug is not None and w is not None:
                feldzug.verteidiger = {n for n in w.auftrag if n in reserve_w}
            tz = uhr("waechter", tz)
            if voll and NOTWERBUNG and BESTELLUNG.darf("verteidigung") and st.get("t", 0) > 0 and not hunger_r:     # 19.10.: bei Hunger geht das Gold in Nahrung
                # 12.10. (Daniel 11.10. 23:40 "du siehst doch, dass du angegriffen wirst und nicht ausbildest"; 23:45 "arabische
                # Einheiten"): Soeldnerposten frueh bauen; stehen Gegnertruppen in unserem Gebiet, sofort nachwerben - je Gegner
                # eine Einheit, abwechselnd Schwertkaempfer (75) und Bogenschuetzen (70), bis Gold oder Bauern am Feuer fehlen.
                # Welche Art gegen Assassinen/Sklaven wirklich toetet, misst die Kampfpartie (Frage-Agent 00:08)
                import selfaware.game.ucp.bauen as BA
                from selfaware.micro.tasks.waechter import TRUPPE as W_TRUPPE
                posten_n = next((n for n, g in G.items() if g["besitzer"] == SP and g["typ"] == 8), None)
                if posten_n is None and st.get("gold", 0) >= kosten_spiel(8).get("gold", 0)                     and st["t"] - fruehpruefung.get("posten_bestellt", -10 ** 6) > 600:
                    fruehpruefung["posten_bestellt"] = st["t"]
                    ereignis.append("NOTWERBUNG Soeldnerposten bestellt: %s" % (baue_schnell(8, BERGFRIED[0], BERGFRIED[1], 25),))
                orte_n = gebs + [BERGFRIED]
                # 19.10. (Daniel, 1019f: 53 Soeldner fuer gut 4.000 Gold - "nur zum Verteidigen ist das Overkill"): vorher je Feind
                # bis 40 Felder von IRGENDEINEM unserer Gebaeude eine Einheit, ohne Obergrenze - auf Green Haven zaehlten die
                # Truppen vor den feindlichen Burgen mit. Jetzt nur Feinde bis NOT_R Felder an unseren Gebaeuden, und nur wenn die
                # Gefechtsrechnung sagt, dass unsere Truppen bis 60 Felder dort nicht gewinnen; hoechstens NOT_JE_RUNDE je Runde
                feinde_n = [e for e in L.values() if e["besitzer"] not in (0, SP) and e["typ"] in W_TRUPPE
                            and min(max(abs(e["x"] - o[0]), abs(e["y"] - o[1])) for o in orte_n) <= NOT_R]
                if feinde_n and posten_n is not None:
                    import selfaware.services.gefecht as GF
                    mx = sorted(e["x"] for e in feinde_n)[len(feinde_n) // 2]
                    my = sorted(e["y"] for e in feinde_n)[len(feinde_n) // 2]
                    wir_n = [dict(typ=e["typ"], leben=e["leben"], x=e["x"], y=e["y"]) for e in L.values()
                             if e["besitzer"] == SP and e["typ"] in W_TRUPPE and e["typ"] not in (73, 55)
                             and max(abs(e["x"] - mx), abs(e["y"] - my)) <= 60]
                    sie_n = [dict(typ=e["typ"], leben=e["leben"], x=e["x"], y=e["y"], steht=True) for e in feinde_n]
                    try:
                        reicht_n, text_n = GF.bewerte(wir_n, sie_n)
                    except Exception as ex:
                        reicht_n, text_n = False, "Rechnung fehlgeschlagen (%s)" % ex
                    if reicht_n:
                        feinde_n = []
                if feinde_n and posten_n is not None:
                    gold_n, feuer_n, n_n = st.get("gold", 0), st.get("feuer", 0), 0
                    for i in range(min(len(feinde_n), NOT_JE_RUNDE)):
                        # zwei Schwertkaempfer je Bogen (Editor-Duelle: arab. Schwert 180 je Takt bei 28.000 Leben, arab. Bogen im
                        # Nahkampf 16-27)
                        typ_n = 70 if (fruehpruefung.get("werb_zaehler", 0) + i) % 3 == 2 else 75
                        if gold_n < SOELDNER_GOLD[typ_n] or feuer_n <= 0:
                            break
                        BA.werbe(typ_n, posten_n)
                        gold_n -= SOELDNER_GOLD[typ_n]
                        feuer_n -= 1
                        n_n += 1
                    fruehpruefung["werb_zaehler"] = fruehpruefung.get("werb_zaehler", 0) + n_n
                    if n_n:
                        ereignis.append("NOTWERBUNG %d Einheiten gegen %d Gegner an unseren Gebaeuden (%s), Gold danach %d - %s" % (
                            n_n, len(feinde_n), ",".join(sorted({str(e["typ"]) for e in feinde_n})), gold_n, text_n))
            if voll:
                ereignis += still_w.schritt(st["t"], L, G, lager_stopp=getattr(wirt, "lager_stopp", False))
            # 18.10. (Daniel: "bau den Kornspeicher ein bis auf die Ecken" wie der Nomade): Ring aus hoher Steinmauer um den
            # ersten eigenen Kornspeicher; Flaeche (Speicher, Ring, Ecken) bleibt fuer andere Bauten frei
            if voll and KORNRING and korn is None:
                eig_k = [(g["x"], g["y"]) for g in G.values() if g["besitzer"] == SP and g["typ"] == 19]
                if eig_k:
                    import selfaware.macro.kornring as KR
                    feind_k = next(((e["x"], e["y"]) for e in L.values() if e["typ"] == 55 and e["besitzer"] not in (0, SP)), None)
                    korn = STECK.klasse("kornring")(min(eig_k, key=lambda q: abs(q[0] - plan["kornspeicher"][0]) + abs(q[1] - plan["kornspeicher"][1])),
                                       lies_mauer, setze_mauer, setze_grube=setze_grube if GRUBEN else None, feind=feind_k,
                                       # 19.10. (Daniel 16:50): Behelfsgruben auf den Seiten weichen der Mauer, sobald Stein da ist
                                       abreisse=lambda nr: befehl({"abreissen": {"nr": nr}}, 0.8, bis="ABREISSEN"))
                    box_k = KR.kasten(*korn.ort)
                    if GRABEN:
                        graben = STECK.klasse("graben")(korn.ort, feind_k, lies_logik, plane_graben, schicke_graeber)
                        graben.weg = wegf      # B-182: wer graebt, den laesst die Wegfuehrung los (ein Fuehrer je Einheit)
                        korn.tor = list(graben.tor)
                        box_k = graben.kasten()          # Speicher bis einschliesslich Grabenring frei halten
                    RESERVIERT.append((box_k, korn.ort))
                    ausbau.sperr = ausbau.sperr + [box_k]
                    ereignis.append("KORNRING um den Kornspeicher %s angelegt, Flaeche %s frei gehalten%s" % (
                        korn.ort, box_k, ("; Burggraben %d Felder, Eingang %s" % (len(graben.soll), graben.tor)) if graben else ""))
            if voll and korn is not None:
                ereignis += korn.schritt(st["t"], st.get("stein", 0), holz=st.get("holz", 0),
                                         gruben={(g["x"], g["y"]): n for n, g in G.items() if g["besitzer"] == SP and g["typ"] == 67})
            if graben is not None:
                ereignis += graben.schritt(st["t"], L, SP, ausgenommen=ausgenommen_w | reserve_w)
            if voll and FALLEN:
                if fallen is None:
                    import selfaware.micro.tasks.fallenwache as FW
                    FW.GROESSE.update({t_: g_["b"] for t_, g_ in NACH_TYP.items()})
                    fallen = STECK.klasse("fallenwache")(SP, setze_grube)
                ereignis += fallen.schritt(st["t"], L, G, st.get("holz", 0))
            if voll and speicher_nachbauen(G, BUCH.offen if BUCH is not None else [], st["t"],
                                  fruehpruefung.get("speicher_nachbau", -10 ** 6)):
                fruehpruefung["speicher_nachbau"] = st["t"]
                ort_k = None
                if korn is not None:     # zuerst genau in den Ring (Mauer steht schon, der Vorrat ist dort geschuetzt)
                    ort_k = baue_schnell(19, korn.ort[0], korn.ort[1], 0, zweck="Kornspeicher im Ring")
                    ereignis.append("KORNSPEICHER fehlt - Nachbau im Ring %s: %s" % (korn.ort, ort_k))
                if ort_k is None:
                    ereignis.append("KORNSPEICHER fehlt - Nachbau am Planplatz %s: %s" % (tuple(plan["kornspeicher"]), baue_schnell(
                        19, plan["kornspeicher"][0], plan["kornspeicher"][1], 12, zweck="Kornspeicher nachbauen")))
            rueck = {}
            if voll and jagd_bau is not None:
                ereignis += jagd_bau.schritt(st["t"], st, L, G)
                rueck = jagd_bau.bedarf(st["t"], G, L)
            if voll and brot_bau is not None:
                ereignis += brot_bau.schritt(st["t"], st, G)
                b_r = brot_bau.bedarf(st["t"], G)
                rueck = {w: rueck.get(w, 0) + b_r.get(w, 0) for w in ("holz", "gold")}
            if voll and (jagd_bau is not None or brot_bau is not None):
                wirt.brot = rueck                             # Ruecklage: Planer/Huetten/Holzfaeller halten das Holz frei
            if voll and BUCH is not None:
                ereignis += BUCH.abgleich(G, L, st)            # jeder Bau bestaetigt oder gescheitert, jede Belegung
                while BUCH.unerreichbar:                        # v18: laut Spiel unerreichbar -> abreissen, Platz sperren
                    n_u, typ_u, ort_u = BUCH.unerreichbar.pop()
                    befehl({"abreissen": {"nr": n_u}}, 0.8, bis="ABREISSEN")
                    ausbau.fehlschlag[(typ_u, ort_u)] = ausbau.fehlschlag.get((typ_u, ort_u), 0) + 1
                    ausbau.unerreichbar.add(tuple(ort_u))       # auch der Wegtest-Speicher: nie wieder als erreichbar anbieten
                    ausbau.erreichbar_ok.discard(tuple(ort_u))
                tz = uhr("buch_abgleich", tz)
                if ROHSTOFFE_ALLE and not endspiel["fertig"]:              # S170: alle Stein- und Eisenvorkommen, das naechste zuerst
                    ereignis += rohstoffe_bauen(st, G, wegf)
                    tz = uhr("rohstoffe", tz)
                # 19.10. (1019e/f: Auftragsbuch-Abschnitt 0,26 s je Runde auf Green Haven gegen 0,04 auf The Killing Plains - auf
                # der fruchtbaren Karte pruefte der Kausal-Planer jede Runde viel mehr Bauplaetze): nur jede KAUSAL_RUNDEN-te Runde
                if ENTSCHEIDER == "kausal" and not endspiel["fertig"] and runde % KAUSAL_RUNDEN == 0:
                    # Kausalmodell (kausal.py): fuer jede Handlung die Wirkungskette bis ZIEL_TICK aus der aktuellen Lage
                    import selfaware.learning.kausal as KM
                    ausbau.kausal = True
                    feuer_g = next(((g["x"] + 1, g["y"] + 1) for g in G.values() if g["besitzer"] == SP and g["typ"] == 55), BERGFRIED)
                    lager_m = tuple(plan["lager"])
                    speicher_m = tuple(plan["kornspeicher"])
                    # 23:48 (Daniel: "warum wird hier keine Plantage gebaut"): je Art die 4 naechsten Plaetze zur Abgabe bewerten -
                    # vorher nur EINEN (den "besten" des Planers, (101,200) ganz oben); die Flaeche neben den Obstgaerten sah es nie
                    # 12.10. (Daniel 01:09 "Cash von Steinen/Eisen/Brot"): Hopfen 31, Eisenmine 5, Steinbruch 20 dazu - gemessene
                    # Ketten (kausal.py, Wissensregister L71/L72); Ablage am Lager
                    abgabe_k = {3: lager_m, 32: speicher_m, 7: speicher_m, 31: lager_m, 5: lager_m, 20: lager_m}
                    kand_k = []
                    # 10.11. (Daniel 21:43: "zu viele Hopfenfarmen" - 15 vom Kausal-Planer, der Hopfen mit 18 Gold je Stueck als Ware rechnet): mit bier=ja
                    # baut Hopfen nur die Bierkette, nach Bedarf
                    for typ_a in (3, 32, 7) + (() if ROHSTOFFE_ALLE else (5, 20)) + (() if BIER else (31,)):   # S170
                        if typ_a in getattr(ausbau, "ohne", ()):
                            continue
                        b_a = ausbau.groesse.get(typ_a, 3) // 2
                        orte_a = sorted(ausbau._orte(typ_a, L, G), key=lambda p: max(abs(p[0] + b_a - abgabe_k[typ_a][0]), abs(p[1] + b_a - abgabe_k[typ_a][1])))
                        # 08.10. 00:08 (Daniel, Bild: Holzfaeller jenseits des Flusses): nur Plaetze mit Weg laut Wegtest des Spiels -
                        # vorher die 4 naechsten ungeprueft (Lauf s25/5: 21 Huetten bei x 8-54, nie besetzt)
                        for p in ausbau.erreichbare(orte_a, L, 4):
                            kost = dict(ausbau.kosten_von(typ_a))
                            d_a = max(abs(p[0] + b_a - abgabe_k[typ_a][0]), abs(p[1] + b_a - abgabe_k[typ_a][1]))
                            if typ_a == 20:            # Steinbruch als Paket: Bruch + so viele Ochsen, wie der Weg verlangt (L71)
                                for w_o, m_o in ausbau.kosten_von(4).items():
                                    kost[w_o] = kost.get(w_o, 0) + KM.ochsen_fuer(d_a) * m_o
                            kand_k.append((typ_a, p, kost, KM.arbeiter(typ_a, d_a)))
                    R_k = wirt.ruecklage(G)
                    st_k = dict(st, holz=st["holz"] - R_k["holz"], gold=st["gold"] - R_k["gold"])
                    # offene Stellen: unbesetzte Plaetze in stehenden Betrieben + Arbeiter der bestellten, noch nicht stehenden
                    offen_k = wohnraum_fehlt(st, G)[1] + sum(ARBEITER_JE.get(a["typ"], 0) for a in BUCH.offen)
                    # 12.10. 01:36 (1012h: bis Tick 11.000 nur 23 Apfelplantagen, kein Hopfen/Eisen - der feste ZIEL_TICK 16.753 liess
                    # Ketten mit langem Anlauf (Hopfen ~8.000, Eisen ~6.600) nie lohnen): mitlaufendes Fenster - eine Investition muss
                    # sich in den naechsten KAUSAL_HORIZONT Ticks lohnen, egal wann sie faellt
                    ziel_k = st["t"] + KAUSAL_HORIZONT if OFFENES_ENDE else max(ZIEL_TICK, st["t"] + KAUSAL_HORIZONT)
                    for w_k, typ_k, ort_k, text_k in KM.entscheide(st["t"], ziel_k, st_k, kand_k, feuer_g,
                                                                    {3: lager_m, 32: speicher_m, 7: speicher_m}, kosten_spiel(1)["holz"],
                                                                    offene_stellen=offen_k, sparen=KAUSAL_SPAREN):
                        if typ_k == 1:
                            o_k = baue_haus()
                        else:
                            o_k = baue_schnell(typ_k, ort_k[0], ort_k[1], 3, zweck="kausal")
                            if not o_k:
                                ausbau.fehlschlag[(typ_k, ort_k)] = ausbau.fehlschlag.get((typ_k, ort_k), 0) + 1
                            elif typ_k == 20:          # die Ochsen des Pakets gleich mitbauen
                                d_k = max(abs(ort_k[0] - lager_m[0]), abs(ort_k[1] - lager_m[1]))
                                # S168: am Haufen des gesetzten Bruchs (o_k), mit Abstand - nicht mehr links am Bruch
                                ochsen_k = [baue_joch(o_k, zweck="kausal Ochse", r=10) for _ in range(KM.ochsen_fuer(d_k))]
                                text_k += " + %d Ochsen %s" % (len(ochsen_k), ochsen_k)
                        ereignis.append("KAUSAL %s bei %s: %s -> %s" % (NACH_TYP[typ_k]["name"], ort_k, text_k, o_k))
                    # Holz aus dem Modell (Daniel 23:48 "mach das direkt aus dem Modell, sofort"): hat keine Handlung mit Holz mehr
                    # positiven Wert, ist Holz nur noch Verkaufsware -> alles ueber 20 verkaufen, Lager waechst nicht mehr
                    bedarf_holz = KM.entscheide(st["t"], ziel_k, dict(st_k, holz=999, gold=999), kand_k, feuer_g, abgabe_k, kosten_spiel(1)["holz"],
                                                offene_stellen=offen_k)
                    # 12.10. Ochsen nachruesten (L71: der Ochse ist der Engpass, Steinhaufen lief auf 48): Haufen ueber 30 und weniger
                    # als ochsen_max Ochsen im Umkreis 12 -> ein Ochse dazu (je Runde hoechstens einer, nicht doppelt bestellt)
                    for n_h, g_h in G.items():
                        if g_h["besitzer"] != SP or g_h["typ"] != 21 or (g_h.get("vorrat") or 0) <= 30:
                            continue
                        o_h = (g_h["x"], g_h["y"])
                        ochsen_h = sum(1 for g2 in G.values() if g2["besitzer"] == SP and g2["typ"] == 4
                                       and max(abs(g2["x"] - o_h[0]), abs(g2["y"] - o_h[1])) <= 12)
                        if ochsen_h < KM.MODELL[20]["ochsen_max"] and not BUCH.offen_bei(4, o_h, 12) and st["holz"] >= ausbau.kosten_von(4).get("holz", 0):
                            ereignis.append("OCHSE NACHGERUESTET am Steinhaufen %s (Vorrat %s, %d Ochsen): %s" % (
                                o_h, g_h.get("vorrat"), ochsen_h, baue_joch(haufen=o_h, zweck="Ochse nachruesten", r=10)))
                            break
                    fruehpruefung["holz_ueberfluessig"] = not bedarf_holz
                    ausbau.endphase = not bedarf_holz
                if V14 and not endspiel["fertig"] and fruehpruefung.get("holz_ueberfluessig"):
                    # Daniel 23:46: gegen Ende Holz direkt verkaufen statt neue Lagerplaetze - Holzfaeller legen sofort ab
                    ausbau.lager_stopp = wirt.lager_stopp = True
                    lose_h = min(3, max(0, (st["holz"] - 20) // 20))
                    if lose_h:
                        sende({"befehle": [{"player": 1, "id": neue_id(), "spielbefehl": {"nr": 38, "werte": [1, WAREN_NR["holz"]]}}
                                           for _ in range(lose_h)]}, 1.0, bis="SPIELBEFEHL")
                        ereignis.append("HOLZ VERKAUFT %d Lose (Holz %d, Lager waechst nicht mehr)" % (lose_h, st["holz"]))
                if HUETTEN_VORAUS and not endspiel["fertig"] and ENTSCHEIDER != "kausal":
                    # v18 (Daniel 23:10 Punkt 3: "Haeuser bauen, bevor du Menschen brauchst, weil sie Spawnzeit brauchen"):
                    # freie Wohnplaetze >= offene Arbeitsplaetze + 4 (mind. 6)
                    fehlt_w, offene = wohnraum_fehlt(st, G)
                    frei_wohn = st.get("platz", 0) - st.get("leute", 0)
                    if fehlt_w and st["holz"] >= 5 and not any(a["typ"] == 1 for a in BUCH.offen):
                        ereignis.append("HUETTE VORAUS (frei %d, offene Arbeitsplaetze %d): %s" % (frei_wohn, offene, baue_haus()))
                # Daniel 07.10. 00:17/00:20: "maximal viel Bevoelkerung und Holzfaeller, dann relativ frueh bei 60-70 Leuten -40
                # Steuern, Essen stoppen und verkaufen". Wachstum: Huetten, bis BEV_ZIEL Plaetze stehen (nur wenn fast voll).
                # Daniel 00:48: "einfach maximal Bevoelkerung, aber bei 70 anfangen auf -40, dann kommen wir eher auf 80-90" -
                # das Wachstum laeuft nach dem Kasse-Start weiter, solange noch Leute zuziehen (Beliebtheit >= 50, Liga +5 bei 50-54)
                if BEV_ZIEL and not endspiel["fertig"] and (not kasse["an"] or st.get("beliebt", 0) >= 5000):
                    # Daniel 00:40: "ohne ausreichend Holzfaeller werden niemals 70 erreicht, da maximal 24 Leute im Pennerhof sind" -
                    # am Lagerfeuer warten hoechstens 24, dann zieht niemand mehr zu. Wartende bekommen sofort Arbeit: der billigste
                    # Arbeitsplatz ist der Holzfaeller (3 Holz, 1 Arbeiter, liefert Holz fuer Huetten und Verkauf)
                    # 00:44 (Daniel "er baut immer noch keine Holzfaeller"; Lauf 42: 2 Stueck, bei Tick 6.122 lagen 39 Holz bei 19
                    # Wartenden): nicht ueber holzfaeller_statt_verkauf (haelt Holz fuer den "besten Bau" zurueck, Entfernungsgrenze),
                    # sondern direkt: naechster Baum-Platz des Planers, sonst ein geplanter Holzfaeller-Platz; jede Absage mit Grund
                    R_w = wirt.ruecklage(G)
                    # Daniel 01:35: "Holz gekauft kurz bevor Holz reinkommt - unnoetig": was Holzfaeller gerade tragen, kommt gleich
                    holz_kommt = sum(e.get("ladung", 0) for e in L.values() if e["besitzer"] == SP and e["typ"] == 3 and e.get("ladung", 0) > 0)
                    # erst wenn die Steinbrueche besetzt sind (v15: Bauern nehmen Holzfaeller vor Steinbruch, Steinbrueche blieben 0/6)
                    # Daniel 00:54: "es muss noch Platz fuer Penner sein - wenn alle direkt Holzfaeller werden, ist kein Platz": die
                    # Wartenden sind der Puffer (sie gehen bei niedriger Beliebtheit zuerst, aus ihnen wird angeworben); Holzfaeller
                    # erst, wenn das Feuer fast voll ist (hoechstens 24, dann kein Zuzug) - Knopf penner
                    if st.get("feuer", 0) >= PENNER and "stein_besetzt" in fruehpruefung and not any(a["typ"] == 3 for a in BUCH.offen):
                        if st["holz"] - R_w["holz"] >= kosten_spiel(3)["holz"]:
                            ort_w, weg_w = ausbau._bester_ort(3, L, G)
                            # Daniel 01:03 (rote Marker = "ausserhalb gebaut", jenseits des Flusses): der Plan-Platz wurde nicht auf
                            # einen Weg geprueft und die Platzsuche durfte 3 Felder abweichen. Jetzt jeder Platz per Wegtest des
                            # Spiels, Abweichung hoechstens 1 Feld
                            if not ort_w:
                                ort_w = ausbau._erreichbarer([tuple(q) for q in v16_holzfaeller(plan) if not steht_bei(G, 3, tuple(q), 1)], L)
                            plaetze_w = [ort_w] if ort_w else []
                            if plaetze_w:
                                o_w = baue_schnell(3, plaetze_w[0][0], plaetze_w[0][1], 1, zweck="Wachstum")
                                if not o_w and ort_w:
                                    ausbau.fehlschlag[(3, ort_w)] = ausbau.fehlschlag.get((3, ort_w), 0) + 1
                                ereignis.append("WACHSTUM Holzfaeller fuer %d Wartende bei %s (Weg %s): %s" % (
                                    st["feuer"], plaetze_w[0], weg_w, o_w))
                            elif runde % 20 == 0:
                                ereignis.append("WACHSTUM kein Holzfaeller-Platz (Planer und Plan leer) bei %d Wartenden" % st["feuer"])
                        elif holz_kommt + st["holz"] - R_w["holz"] >= kosten_spiel(3)["holz"]:
                            if runde % 20 == 0:
                                ereignis.append("WACHSTUM wartet auf %d Holz unterwegs (statt kaufen)" % holz_kommt)
                        elif HOLZ_KAUFEN and st["gold"] - R_w["gold"] >= 15 and st["t"] - fruehpruefung.get("holz_gekauft_w", -999) >= 12:
                            # Daniel 00:44: "Gold am Anfang fuer Holz ausgeben, bis das erste Holz reinkommt, und noch mehr Holzfaeller"
                            # - 5 Holz fuer 15 Gold (L11) = ein Holzfaeller fuer einen Wartenden
                            lose_w = int(min((st["gold"] - R_w["gold"]) // 15, max(1, st["feuer"] // 2)))
                            sende({"befehle": [{"player": 1, "id": neue_id(), "spielbefehl": {"nr": 38, "werte": [0, WAREN_NR["holz"]]}}
                                               for _ in range(lose_w)]}, 1.0, bis="SPIELBEFEHL")
                            fruehpruefung["holz_gekauft_w"] = st["t"]
                            ereignis.append("WACHSTUM Holz gekauft: %d Lose fuer %d Wartende (Holz %d, Gold %d)" % (
                                lose_w, st["feuer"], st["holz"], st["gold"]))
                        elif runde % 20 == 0:
                            ereignis.append("WACHSTUM wartet: %d am Feuer, Holz %d (Ruecklage %d), Gold %d (Ruecklage %d)" % (
                                st["feuer"], st["holz"], R_w["holz"], st["gold"], R_w["gold"]))
                    frei_w = st.get("platz", 0) - st.get("leute", 0)
                    if frei_w <= 4 and st["holz"] >= kosten_spiel(1)["holz"]                         and not any(a["typ"] == 1 for a in BUCH.offen):
                        ereignis.append("WACHSTUM Huette (Platz %d, Ziel %d, frei %d): %s" % (st.get("platz", 0), BEV_ZIEL, frei_w, baue_haus()))
                # mit Ziel-Bevoelkerung wartet die Kasse auf das Ziel (Daniel 00:34 "erst 60-70, dann -40"); frueher nur, wenn die
                # Bevoelkerung einen Monat (~800 Ticks, L23) nicht mehr gewachsen ist und nichts mehr lohnt
                if st.get("leute", 0) > kasse.get("leute_max", -1):
                    kasse["leute_max"], kasse["wuchs_tick"] = st.get("leute", 0), st["t"]
                stillstand = st["t"] - kasse.get("wuchs_tick", st["t"]) >= 800
                # B-120 (19.10.): ohne Kasse endete das Wachstum nie - "bis zur Ziel-Bevoelkerung keine Steuer" (Daniel 00:38)
                # galt so die ganze Partie (Partie 20261019_2240: Stufe 2 = 0 Gold je Kopf, kein Goldsprung an 34 Monatswechseln).
                # Ab der Ziel-Bevoelkerung gilt die Beliebtheitsregel des Planers (hoch ab steuer_runter + 2, runter darunter)
                if KASSE == "nein" and ausbau.wachstum and BEV_ZIEL and st.get("leute", 0) >= BEV_ZIEL:
                    ausbau.wachstum = False
                    ereignis.append("STEUER FREI ab Tick %d: Ziel-Bevoelkerung %d erreicht (Leute %d, Beliebtheit %.2f) - Steuer "
                                    "nach Beliebtheit (unter %d senken)" % (st["t"], BEV_ZIEL, st.get("leute", 0),
                                                                          st.get("beliebt", 0) / 100.0, STEUER_RUNTER))
                if KASSE != "nein" and not kasse["an"] and not endspiel["fertig"] and (
                        (BEV_ZIEL and st.get("leute", 0) >= BEV_ZIEL)
                        or (fruehpruefung.get("holz_ueberfluessig") and (not BEV_ZIEL or stillstand))):
                    kasse["an"] = st["t"]
                    ausbau.kasse, ausbau.wachstum = True, False
                    ereignis.append("KASSE ab Tick %d (%s): %s, Leute %d, Beliebtheit %.1f%s" % (
                        st["t"], "Haushalt bis Beliebtheit %.2f" % ((5000 + HAUSHALT_RAND) / 100.0) if haus else "Steuer 11 bis zum Ende", "Ziel-Bevoelkerung" if BEV_ZIEL and st.get("leute", 0) >= BEV_ZIEL else "nichts lohnt mehr" + (", Bevoelkerung steht seit Tick %d" % kasse["wuchs_tick"] if BEV_ZIEL else ""),
                        st.get("leute", 0), st.get("beliebt", 0) / 100.0, ", keine Rationen, Nahrung wird verkauft" if KASSE == "steuer_essen" else ""))
                if kasse["an"] and KASSE == "steuer_essen":
                    # Lauf 38/39: unter der Grenze ging nur die Steuer aus, Rationen blieben 0 und Nahrung wurde weiter verkauft ->
                    # Beliebtheit bis 0, Lauf 39 von 34 auf 4 Leute, kein Kaempfer. Jetzt: unter der Grenze Rationen normal (2) und
                    # kein Nahrungsverkauf mehr, darueber Rationen 0 und alles verkaufen
                    essen_aus = st.get("beliebt", 0) / 100.0 >= KASSE_GRENZE
                    if essen_aus != kasse.get("essen_aus"):
                        befehl({"spielbefehl": {"nr": 35, "werte": [0 if essen_aus else 2]}}, 1.0, bis="SPIELBEFEHL")
                        kasse["essen_aus"] = essen_aus
                        ereignis.append("KASSE Rationen %s (Beliebtheit %.1f, Grenze %d)" % (
                            "aus, Nahrung wird verkauft" if essen_aus else "normal, kein Verkauf", st.get("beliebt", 0) / 100.0, KASSE_GRENZE))
                if kasse["an"] and KASSE == "steuer_essen" and kasse.get("essen_aus") and runde % 3 == 1:
                    lose_n = [{"player": 1, "id": neue_id(), "spielbefehl": {"nr": 38, "werte": [1, WAREN_NR[w]]}}
                              for w in ("apfel", "brot", "kaese", "fleisch") for _ in range(st.get(w, 0) // 5)]
                    if lose_n:
                        sende({"befehle": lose_n}, 1.0, bis="SPIELBEFEHL")
                        ereignis.append("KASSE Nahrung verkauft: %d Lose" % len(lose_n))
                # Schub (07.10., Daniel 01:07 "macht was ihr koennt"): Lauf 45/46 - im Endspiel bei Beliebtheit 0 ging der 10.
                # Angeworbene auf dem Weg verloren, Nachkauf 460 Gold = ~1.100 Ticks. Die ersten 5 Kaempfer darum schon waehrend
                # der Kasse, solange die Beliebtheit hoeher ist (Liga-Wegzug -5 bei 25-29 statt -40 bei 0-4)
                # schub=immer (25er, Rat 23:50): ein Schub nach dem anderen, solange Gold und Bauern reichen - unter der Regel 50
                # wandert niemand ab, und 25 = 5 x 5 geht in 5er-Kaeufen genau auf
                if SCHUB and kasse["an"] and not endspiel["fertig"] and (st.get("T26", 0) == 0 or kasse.get("schub") == "gekauft" or SCHUB == "immer") \
                        and kasse.get("schub") != "geworben" and st.get("T26", 0) < streitkolben:
                    v_s = vorrat(SP)
                    kas_s = [n for n, g in G.items() if g["besitzer"] == SP and g["typ"] == 9]
                    wl_s = [n for n, g in G.items() if g["besitzer"] == SP and g["typ"] == 11]
                    bedarf_s = LOS_PREIS[21] + LOS_PREIS[23] + 5 * KAEMPFER_GOLD
                    if kasse.get("schub") == "gekauft":
                        # eine Anwerbung je Runde, bis die Waffen aufgebraucht sind (siehe Endspiel, 01:25)
                        werben_s = min(v_s.get("keule", 0), v_s.get("leder", 0), st.get("feuer", 0), v_s.get("gold", 0) // KAEMPFER_GOLD)
                        if abwanderer_zuerst(L):
                            werben_s = 0                     # Bauer wandert gerade ab (Zustand 110) - eine Runde warten
                        if kas_s and werben_s > 0 and BESTELLUNG.darf("angriff"):
                            befehl({"werbe": {"typ": 26, "gebaeude": kas_s[0]}}, 1.0, bis="WERBE")
                            kasse["schub_n"] = kasse.get("schub_n", 0) + 1
                            ereignis.append("SCHUB %d. Streitkolbenkaempfer angeworben (Beliebtheit %.1f, Wartende %d)" % (
                                kasse["schub_n"], st.get("beliebt", 0) / 100.0, st.get("feuer", 0)))
                        elif kasse.get("schub_n"):
                            kasse["schub"] = None if SCHUB == "immer" else "geworben"
                            kasse["schub_n"] = 0
                    elif v_s.get("gold", 0) >= bedarf_s and st.get("feuer", 0) >= 5:
                        if not kas_s:
                            if st.get("stein", 0) < 12:
                                for _ in range(-(-(12 - st.get("stein", 0)) // 5)):
                                    befehl({"spielbefehl": {"nr": 38, "werte": [0, 4]}}, 1.0, bis="SPIELBEFEHL")
                            elif not any(a["typ"] == 9 for a in BUCH.offen):
                                ereignis.append("SCHUB Kaserne am Feuer %s" % (kaserne_am_feuer(G),))
                        if not wl_s and not any(a["typ"] == 11 for a in BUCH.offen):
                            ereignis.append("SCHUB Waffenlager %s" % (baue_schnell(11, BERGFRIED[0] - 14, BERGFRIED[1] + 14, 25),))
                        if kas_s and wl_s:
                            for ware, name in ((21, "keule"), (23, "leder")):
                                if v_s.get(name, 0) < 5 and st.get("T26", 0) + v_s.get(name, 0) < streitkolben:
                                    befehl({"spielbefehl": {"nr": 38, "werte": [0, ware]}}, 1.0, bis="SPIELBEFEHL")
                            kasse["schub"] = "gekauft"
                            ereignis.append("SCHUB je 1 Los Keulen + Leder gekauft (Gold %d, Beliebtheit %.1f)" % (v_s.get("gold", 0), st.get("beliebt", 0) / 100.0))
                # Daniel 01:29: "deine Starteinheiten einschlaefern - die werden dann zu Bevoelkerung". Gegen die leere KI nutzlos:
                # Bogenschuetzen (22, 5 ab Start), Speertraeger (24, 7 spaeter) usw. aufloesen (disbandUnit -> Bauer am Feuer,
                # M10.04); Streitkolbenkaempfer (26) und Lord (55) bleiben
                # 01:39 (Daniel: "die 12 Starteinheiten chillen dann nur und werden nicht zu Arbeitern - eleganter loesen"; Lauf 61:
                # alle 12 auf einmal fuellten den Wohnraum 26, 17 sassen am Feuer): nach Bedarf - ein Soldat wird erst Bauer, wenn
                # ein Arbeitsplatz offen ist und niemand am Feuer wartet (er ersetzt den Bauern, auf den man ~52 Ticks warten muesste)
                offene_a = wohnraum_fehlt(st, G)[1] if AUFLOESEN == "ja" else 0
                if AUFLOESEN == "ja" and not endspiel["fertig"] and st.get("feuer", 0) == 0 and offene_a > 0:
                    opfer = [n for n, e in L.items() if e["besitzer"] == SP and 22 <= e["typ"] <= 30 and e["typ"] != 26][:min(offene_a, 2)]
                    if opfer:
                        # das Modul erwartet eine LISTE von Nummern (aufloesen_ersetzen.py; Lauf 61: einzelne Nummer -> "0 Einheiten")
                        befehl({"aufloesen": {"nr": [int(n) for n in opfer[:12]]}}, 1.0)
                        ereignis.append("AUFGELOEST %d Soldaten fuer %d offene Arbeitsplaetze (Typen %s) -> Bauern" % (len(opfer[:12]), offene_a, 
                            sorted({L[n]["typ"] for n in opfer[:12]})))
                ausbau.nach_abriss = bool(endspiel["fertig"])
                if haus is not None:
                    # Wochenrechnung: erst den letzten Schritt messen, dann Rationen und Stufe fuer die naechste Woche
                    txt_h = haus.beobachte(st)
                    if txt_h:
                        ereignis.append(txt_h + ", Gold %d, Leute %d" % (st.get("gold", 0), st.get("leute", 0)))
                    regel_h = 5000 + HAUSHALT_RAND
                    if haus.jetzt_entscheiden(st, regel_h):
                        haus.entschieden = st["t"]
                        nahrung_h = sum(st.get(w, 0) for w in ("apfel", "brot", "kaese", "fleisch"))
                        if nahrung_notkauf(nahrung_h, st.get("gold", 0) - wirt.ruecklage(G)["gold"]):
                            befehl({"spielbefehl": {"nr": 38, "werte": [0, WAREN_NR["apfel"]]}}, 1.0, bis="SPIELBEFEHL")
                            ereignis.append("NOTKAUF 5 Aepfel (Nahrung %d, Gold vorher %d)" % (nahrung_h, st.get("gold", 0)))
                        ration_h = haus.waehle_ration(st, 3 + st.get("leute", 0) // 10)
                        if ration_h != haus.ration:
                            befehl({"spielbefehl": {"nr": 35, "werte": [ration_h]}}, 1.0, bis="SPIELBEFEHL")
                            ereignis.append("HAUSHALT Rationen %s -> %d (Nahrung %d)" % (haus.ration, ration_h, nahrung_h))
                            haus.ration = ration_h
                        boden_h = max(regel_h, 0 if kasse["an"] else WACHSTUM_BODEN)
                        if kasse.get("stufe2_hoch"):
                            boden_h = 9000
                            stufe_h = haus.waehle_stufe(st, boden_h, ration_h, not_boden=boden_h)
                        else:
                            stufe_h = haus.waehle_stufe(st, boden_h, ration_h)
                        if stufe_h != haus.stufe:
                            befehl({"spielbefehl": {"nr": 34, "werte": [stufe_h]}}, 1.0, bis="SPIELBEFEHL")
                            ereignis.append("HAUSHALT Steuer %s -> %d (Beliebtheit %.2f, Boden %.2f, Rest %+d)" % (
                                haus.stufe, stufe_h, st.get("beliebt", 0) / 100.0, boden_h / 100.0, haus.rest))
                            haus.stufe = ausbau.steuer = stufe_h
                        # Lauf s25/1 (07.10. 23:55): 6 Apfelplantagen fuer 85 Leute - doppelte Rationen fielen fast jede Woche
                        # aus Mangel aus, die Steuer pendelte 2/3 (kaum Gold). Doppelt statt normal = +250 je Woche = rund 3
                        # Stufen mehr Steuer. Fehlt die Nahrung dafuer, eine Apfelplantage mehr (hoechstens eine je Woche)
                        # Lauf s25/3 gegen 4 (08.10. 00:06): Plantagen im Wachstum kosten Holz/Gold, wenn beides am knappsten ist
                        # (Lauf 3 Kasse erst bei 9.922 gegen 9.460) - Wert "kasse": erst ab Kasse-Start
                        if (NAHRUNG_AUSBAU == "ja" or (NAHRUNG_AUSBAU == "kasse" and kasse["an"])) and RATIONEN == "doppelt" \
                                and ration_h != 4 and not endspiel["fertig"] \
                                and st.get("feuer", 0) >= 1 and not any(a["typ"] == 32 for a in BUCH.offen):
                            R_n = wirt.ruecklage(G)
                            k_n = kosten_spiel(32)
                            if st["holz"] - R_n["holz"] >= k_n["holz"] and st["gold"] - R_n["gold"] >= k_n["gold"]:
                                ort_n, weg_n = ausbau._bester_ort(32, L, G)
                                if ort_n:
                                    o_n = baue_schnell(32, ort_n[0], ort_n[1], 1, zweck="Nahrung")
                                    if not o_n:
                                        ausbau.fehlschlag[(32, ort_n)] = ausbau.fehlschlag.get((32, ort_n), 0) + 1
                                    ereignis.append("HAUSHALT Apfelplantage fuer doppelte Rationen bei %s (Weg %s, Nahrung %d, Leute %d): %s" % (
                                        ort_n, weg_n, nahrung_h, st.get("leute", 0), o_n))
                    if kasse["an"] and GUTE_DINGE and not endspiel["fertig"]:
                        gd = sum(1 for g in G.values() if g["besitzer"] == SP and g["typ"] == 66) + \
                            sum(1 for a in BUCH.offen if a["typ"] == 66)
                        if gd < GUTE_DINGE and st.get("gold", 0) - wirt.ruecklage(G)["gold"] >= kosten_spiel(66)["gold"]:
                            ereignis.append("GUTE DINGE Garten %d/%d: %s" % (gd + 1, GUTE_DINGE, baue_schnell(
                                66, BERGFRIED[0] + 8, BERGFRIED[1] - 8, 20, zweck="Gute Dinge")))
                if runde % 10 == 1:
                    schreib(BUCH.stand(G, st))
                hf_jetzt = sum(1 for g in G.values() if g["besitzer"] == SP and g["typ"] == 3) + \
                    sum(1 for a in BUCH.offen if a["typ"] == 3)
                # E4: erste ECHTE Holzlieferung = ein Holzfaeller (Typ 3) gibt Ladung ab (Lagebild), nicht "Holz im Lager steigt"
                # (23:06: der Kauf "Holz fuer B" bei Tick 1.190 galt als Lieferung)
                lad_jetzt = {n: e.get("ladung", 0) for n, e in L.items() if e["besitzer"] == SP and e["typ"] == 3}
                lad_vor = fruehpruefung.get("hf_ladung", {})
                if "holz_geliefert" not in fruehpruefung and any(lad_vor.get(n, 0) > l for n, l in lad_jetzt.items()):
                    fruehpruefung["holz_geliefert"] = st["t"]
                    ereignis.append("ERSTE HOLZLIEFERUNG bei Tick %d (Holzfaeller gibt Ladung ab; Holzfaeller %d, Holz %d)" % (
                        st["t"], hf_jetzt, st["holz"]))
                fruehpruefung["hf_ladung"] = lad_jetzt
                # Spam endet bei HOLZ_SPAM Holzfaellern ODER mit der ersten Lieferung (E4: 19 von 20 - die Steinbrueche kamen nie)
                spam_offen = bool(HOLZ_SPAM) and hf_jetzt < HOLZ_SPAM and "holz_geliefert" not in fruehpruefung
                holz_unterwegs = sum(e.get("ladung", 0) for e in L.values() if e["besitzer"] == SP and e["typ"] == 3 and e.get("ladung", 0) > 0)
                if HOLZ_KAUFEN and not endspiel["fertig"] and st.get("feuer", 0) >= 4 and st["holz"] + holz_unterwegs < 5 \
                        and st["gold"] >= 60 + wirt.ruecklage(G)["gold"] and st["t"] - fruehpruefung.get("holz_gekauft", -999) >= 100:
                    # v17 (22:57): untaetige Bauern bringen 0 - 5 Holz fuer 15 Gold (L11) = ein Arbeitsplatz; in jeder Bauweise
                    fruehpruefung["holz_gekauft"] = st["t"]
                    vor = vorrat(SP)["gold"]
                    befehl({"spielbefehl": {"nr": 38, "werte": [0, 2]}}, 1.0, bis="SPIELBEFEHL")
                    ereignis.append("HOLZ GEKAUFT (Feuer %d untaetig, Holz %d): Gold %d -> %d" % (st["feuer"], st["holz"], vor, vorrat(SP)["gold"]))
                if VOLLBESCHAEFTIGUNG and ENTSCHEIDER != "kausal" and not endspiel["fertig"] and st.get("feuer", 0) >= 2:
                    # Lernlauf 1 (23:22): 93 % der Zeit >= 4 Bauern untaetig, am Ende 448 Holz + 510 Gold ungenutzt - ein Bauer am
                    # Feuer bringt 0. Jede freie Hand bekommt sofort einen Arbeitsplatz (beste Art je Platz laut Planer, ohne
                    # Horizont-Pruefung), bis zu 3 je Runde, Kosten ueber den Ruecklagen
                    frei_b = st["feuer"]
                    R = wirt.ruecklage(G)
                    habe_v = {"holz": st["holz"] - R["holz"], "stein": st["stein"], "gold": st["gold"] - R["gold"]}
                    gebaut_v = 0
                    for k in ausbau.kandidaten(st, L, G):
                        if k["typ"] not in (3, 32, 7) or k["arbeiter"] > frei_b or gebaut_v >= 3:
                            continue
                        if all(habe_v[w] >= k["kosten"][w] for w in habe_v):
                            o = baue_schnell(k["typ"], k["ort"][0], k["ort"][1], 3, zweck="Vollbeschaeftigung")
                            ereignis.append("VOLL %s bei %s: %s (Feuer %d)" % (NACH_TYP[k["typ"]]["name"], k["ort"], o, st["feuer"]))
                            if o:
                                for w_v in habe_v:
                                    habe_v[w_v] -= k["kosten"][w_v]
                                frei_b -= k["arbeiter"]
                                gebaut_v += 1
                            else:
                                ausbau.fehlschlag[(k["typ"], k["ort"])] = ausbau.fehlschlag.get((k["typ"], k["ort"]), 0) + 1
                if spam_offen and not endspiel["fertig"]:
                    # E3: so viele Holzfaeller wie das Holz hergibt (ueber der B-Ruecklage), naechste zum Lager, mehrere je Baum
                    holz = st["holz"] - wirt.ruecklage(G)["holz"]
                    for _ in range(3):
                        if holz < 5 or hf_jetzt >= HOLZ_SPAM:
                            break
                        ort, weg_hf = ausbau._bester_ort(3, L, G)     # NICHT w - das ist der Waechter (E3-Absturz 23:03)
                        if ort is None:
                            ereignis.append("HOLZ-SPAM: kein Platz mehr (%d Holzfaeller)" % hf_jetzt)
                            break
                        o = baue_schnell(3, ort[0], ort[1], 1, zweck="E3 Holz-Spam")
                        ereignis.append("HOLZ-SPAM %d/%d bei %s (Weg %d): %s" % (hf_jetzt + 1, HOLZ_SPAM, ort, weg_hf, o))
                        if not o:
                            ausbau.fehlschlag[(3, ort)] = ausbau.fehlschlag.get((3, ort), 0) + 1
                            break
                        holz -= 5
                        hf_jetzt += 1
                # E4 (Daniel 23:03: "wenn die ersten 20 Holzfaeller Holz geladen haben, direkt Steinbrueche, so viele wie geht")
                stein_frei = STEIN_PARALLEL or not spam_offen
                if not V14 and STEIN_FRUEH and plan.get("stein") and not endspiel["fertig"] and not ROHSTOFFE_ALLE:    # S170
                    ereignis += stein_pflicht(st, G, wirt, plan, STEIN_FRUEH)
                if V14 and not endspiel["fertig"] and stein_frei and not ROHSTOFFE_ALLE:    # S170
                    # Die zwei Lager-Brueche sind immer Pflicht. Nur die drei zusaetzlichen Brueche am zweiten Feld warten
                    # auf die erste Holzlieferung; vorher blockierte STEIN_MAX versehentlich sogar den fehlenden Pflichtbruch.
                    ereignis += v14_steinpflicht(st, G, wirt, "holz_geliefert" in fruehpruefung)
                    if "stein_besetzt" not in fruehpruefung:
                        brueche = [n for o in V14_PLAN["brueche"] for n in steht_bei(G, 20, o)]
                        joche = stein_joche(G)
                        brueche_voll = (len(brueche) == 2 and len(joche) >= 4
                                and all(BUCH.hat.get(n, 0) >= ARBEITER_JE[20] for n in brueche)
                                and all(BUCH.hat.get(n, 0) >= ARBEITER_JE[4] for n, _g in joche[:4]))
                        if brueche_voll:  # eigener Name: frueher ueberschrieb dies 'voll' (volle Runde) - der Verkauf darunter lief dann nie
                            fruehpruefung["stein_besetzt"] = st["t"]
                            ausbau.ohne.add(20)
                            ereignis.append("STEINBRUECHE BESETZT bei Tick %d (6/6 + Joche 4/4) - Planer und restliche Holzfaeller frei" % st["t"])
                    if "stein_besetzt" in fruehpruefung and hf_spaeter and st["holz"] - wirt.ruecklage(G)["holz"] >= 5:
                        o = hf_spaeter.pop(0)
                        ereignis.append("HOLZFAELLER aus dem Plan nach den Steinbruechen bei %s: %s" % (o, baue_schnell(3, o[0], o[1], 1, zweck="Plan")))
                tz = uhr("auftragsbuch", tz)
            # Markt und Verkauf gehoeren zur Wirtschaft, nicht zu den Assassinen (gold10k_1: mit assassinen=0 wurde 60.000
            # Ticks lang nichts verkauft - der Block stand im Assassinen-Teil; Gold am Ende 1.013, nur aus Steuern)
            if voll and not [n for n, g in G.items() if g["besitzer"] == SP and g["typ"] == 26] and runde % 20 == 2:
                ereignis.append("Markt gesetzt %s" % (baue_schnell(26, BERGFRIED[0], BERGFRIED[1], 25),))
            elif voll:  # Daniel 15.11.2026 22:29: nur lagern, was die naechste Wirtschaft braucht - jede volle Runde verkaufen (vorher jede 3.)
                bremst = gold_bremst(st, G)
                # 12 Stein fuer die Kaserne nicht verkaufen, solange sie fehlt (v2 Tick 5.246: "verkauft: stein" und "Kaserne
                # gesetzt" in derselben Runde - danach reichte der Stein nicht mehr)
                kas_fehlt = streitkolben and not [n for n, g in G.items() if g["besitzer"] == SP and g["typ"] == 9]
                # Produktion darf Stein oberhalb ihrer noch offenen Minen/Werkstaetten/Kaserne verkaufen. Das fruehere
                # Totalverbot liess im 18-Monats-Lauf 133 Stein ungenutzt liegen, obwohl 500 Gold zum Anwerben gebraucht werden.
                stein_reserve = (prod.stein_bedarf(G) if prod else ausbau.reserve()["stein"] + (12 if kas_fehlt else 0))
                stein_reserve += korn.stein_bedarf() if korn is not None else 0     # 18.10.: Stein fuer den Kornring
                es_an = es is not None and es.aktiv
                if es_an:
                    stein_reserve, bremst = 0, False     # 19.10. Endspurt: alle Waren ausser Nahrung werden Gold
                v = verkaufen(st, stein_reserve,
                              ausbau.messer, holz_verkaufen=bremst, eisen_reserve=0 if es_an else (10 if prod else 0),
                              # Haushalt: Nahrung fuer doppelte Rationen behalten (2 x 0,1 je Kopf und 1.000 Ticks, gemessen 05.10.)
                              nahrung_puffer_h=(3 + st.get("leute", 0) // 3) if haus else None,
                              obergrenzen={"holz": ES_HOLZ_BLEIBT, "stein": 0, "eisen": 0} if es_an else
                              {"holz": 150, "stein": 50, "eisen": 10} if prod else
                              # 12.10. (L66: Holz wurde im Kausal-Zweig nie verkauft): Holz ueber Baureserve + 40 ist Ware
                              ({"holz": max(60, wirt.ruecklage(G)["holz"] + 40)} if ENTSCHEIDER == "kausal" else None))
                if v:
                    ereignis.append(v)
                # Daniel 07.10. (Lauf 14: 9 statt 10 Kaempfer, "hier fehlt ein Arbeiter, schlecht kalkuliert"): nach dem Endspiel-
                # Abriss lagen 59 Holz, daraus wurde ein Holzfaeller statt Gold - im Endspiel und ohne Holzbedarf nie
                if (not bremst and st["holz"] > HOLZ_RESERVE + 4 and not endspiel["fertig"]
                        and not fruehpruefung.get("holz_ueberfluessig")):
                    ort, text = ausbau.holzfaeller_statt_verkauf(st, L, G)
                    if ort:
                        ereignis.append("Holzfaeller statt Holzverkauf bei %s (Holz %d; %s)" % (ort, st["holz"], text))
            posten = [n for n, g in G.items() if g["besitzer"] == SP and g["typ"] == 8]
            assassine_erlaubt, ziel_a = False, assassinen
            if trupp is not None:
                # Soeldnerlager (120 Gold) einmal bauen, dann Assassinen (Typ 73) anwerben bis zur Zahl; Mitglieder = alle eigenen 73er
                # 19.10.: Zahl der LEBENDEN (ASSASSINEN_EXTRA); mehr, solange jede ein Ziel hat und es weitere Raid-Plaetze gibt
                a_stand["lebend"] = sum(1 for e in L.values() if e["besitzer"] == SP and e["typ"] == 73)
                ueber_a = getattr(trupp, "ohne_ziel_zuletzt", None) == 0 and (getattr(trupp, "_raid_plaetze", 0) or 0) > len(trupp.ziel) \
                    and st["gold"] >= 70 + wirt.ruecklage(G)["gold"] + HEER_GOLD_RAND
                ziel_a = assassinen + (ASSASSINEN_EXTRA if ueber_a and assassinen > 0 else 0)
                # S162: fehlen fuer den Lord-Angriff Assassinen (Lord-Bedarf aus der Rechnung der Assassinen), wird nachgeworben, auch
                # wenn gerade welche ohne Ziel warten - sie warten ja auf genau diesen Angriff
                lord_n = (getattr(trupp, "bedarf_zuletzt", None) or (0,))[0] if LORD_SOFORT else 0
                lord_fehlt = lord_n > a_stand["lebend"]
                ziel_a = max(ziel_a, lord_n)
                if voll and not posten and (soeldner is None or runde % 10 == 0) and not ausbau.braucht_gold:
                    # nicht am Lagerplatz (9i: Markt/Soeldnerlager belegten ihn - 14 Holzfaeller warteten Tick 4500-9035)
                    soeldner = baue_schnell(8, BERGFRIED[0], BERGFRIED[1], 25)
                    ereignis.append("Soeldnerlager gesetzt %s (Gold %d)" % (soeldner, st["gold"]))
                # Daniel 16.11.2026 23:49 ("du kannst so viel von was auch immer machen wie du willst"): kein Anwerbestopp mehr, wenn mehr als
                # A_OHNE_ZIEL_MAX ohne Ziel warten (Probe 22: bis 641 Gold ungenutzt, waehrend Assassinen auf den Lord-Angriff warteten); die Zahl
                # begrenzt nur noch die Aufstellung (lobby_wie_partie34: assassinen=-1, ohne Grenze)
                elif posten and (assassinen < 0 or a_stand["lebend"] < ziel_a) and st["t"] - a_stand["zuletzt"] >= WERB_ABSTAND \
                        and not ausbau.braucht_gold \
                        and not loewen_am_posten(L, G, posten[0]) \
                        and not wirt.a_offen(G):   # Daniel 23:09: Farmen nicht vergessen - erst die fehlenden A-Plantagen (45 Gold)   # erst rollen (Daniel 18:51/19:05)
                    assassine_erlaubt = True
            # Daniel 16.11.2026 23:56 ("mache weiter unter 500 gold ist der massstab"): Probe 23 liess spaet bis 671 Gold liegen, angeworben wurden
            # nur 11 Assassinen je 2.000 Takte - jede Runde mit Gold ueber 150 ohne Anwerbung nennt die blockierende Bedingung (nur Mitschrift)
            if trupp is not None and posten and not assassine_erlaubt and st["gold"] > 150:
                warum = [n for n, w in (("Abstand", st["t"] - a_stand["zuletzt"] < WERB_ABSTAND), ("Planer braucht Gold", bool(ausbau.braucht_gold)),
                                        ("Loewen am Posten", loewen_am_posten(L, G, posten[0])), ("A-Farmen offen", bool(wirt.a_offen(G))),
                                        ("Zahl erreicht", assassinen >= 0 and a_stand["lebend"] >= ziel_a)) if w]
                ereignis.append("ANWERBEN-BLOCKIERT: Gold %d, %s" % (st["gold"], ", ".join(warum) or "kein bekannter Grund"))
            if trupp is not None:
                if voll and posten and runde % 50 == 0:     # ganz_1: in 28.700 Ticks nur 1 Assassine - welche Bedingung bremst?
                    ereignis.append("ANWERBEN-BREMSE: Gold %d (braucht %d), Feuer %d, Planer braucht Gold %s, A-Farmen offen %d" % (
                        st["gold"], 70 + wirt.ruecklage(G)["gold"], st["feuer"], bool(ausbau.braucht_gold), len(wirt.a_offen(G))))
                tz = uhr("bauen_werben_verkauf", tz)
                trupp.aufnehmen([n for n, e in L.items() if e["besitzer"] == SP and e["typ"] == 73])
                # nur begehbare Plaetze (9g: Gebaeudemitten waren nicht begehbar - die Wartenden blieben im Schussfeld)
                erg = trupp.schritt(L, G, sichere_orte=[tuple(plan["lager_mitte"]), BERGFRIED], tick=st.get("t"))
                if isinstance(erg, tuple):          # Einzeln: Befehle der Runde gesammelt in EINEM Aufruf
                    erg, liste = erg
                    if KERNWEG and (liste or getattr(trupp, "folgeziele", None)):   # 08.11. (P5, B-157): kernweg=ja; #359 Folgeziele
                        from selfaware.execution import kernweg as KW_r
                        liste = kernweg_senden(liste, [n for n, e in L.items() if e["besitzer"] == SP and e["typ"] == 73], ereignis,
                                               folge=getattr(trupp, "folgeziele", None),
                                               routen=KW_r.routen_vereinen(getattr(trupp, "route", None),
                                                                           trupp.bereit_routen() if hasattr(trupp, "bereit_routen") else None))
                    if liste:
                        # Kern 39: "durchsetzen" gilt nur dem Kern (wie wegfuehrung._ueber_kern) - ans Modul ohne den Schluessel
                        liste = [dict(b, angriff={k: v for k, v in b["angriff"].items() if k != "durchsetzen"}) if isinstance(b.get("angriff"), dict)
                                 else b for b in liste]
                        sende({"befehle": [dict(b, player=1, id=neue_id()) for b in liste]}, 1.0,
                              bis="ANGRIFF" if any("angriff" in b for b in liste) else "HALTEN")
                ereignis += erg
                if trainingsstand and trupp.lordtrupp.get("phase") == "sammeln":
                    punkt = trupp.lordtrupp.get("sammelpunkt")
                    angekommen = [n for n in trupp.lordtrupp["mitglieder"] if n in L and max(
                        abs(L[n]["x"] - punkt[0]), abs(L[n]["y"] - punkt[1])) <= trupp.LORD_SAMMEL_R]
                    # trainingsstand_ab: so viele muessen am Treffpunkt stehen (bedarf_partie_2: in der ganzen Partie kamen nie
                    # 40 zusammen, hoechstens 27 - die Lage, in der wirklich angegriffen wuerde, braucht einen eigenen Stand)
                    if len(angekommen) >= trainingsstand_ab:
                        befehl({"pause": True}, 0.5)
                        from selfaware.game.ucp.speichern import speichere
                        pfad = speichere(trainingsstand)
                        schreib("TRAININGSSTAND gesichert: %s mit %d gemeinsam angekommenen Assassinen bei Tick %d -> %s" % (
                            trainingsstand, len(angekommen), st["t"], pfad))
                        break
                tz = uhr("assassinen", tz)
                # 19.10. (Daniel: "einen Run durchspielen, auch wenn 5 oder mehr Assassinen sterben - das soll nur markiert werden")
                if not STOPP_TOTE and trupp.bilanz.get("tote", 0) >= MARKE_TOTE and not fruehpruefung.get("marke_tote"):
                    fruehpruefung["marke_tote"] = st["t"]
                    ereignis.append("MARKE: %d Assassinen tot bei Tick %d - Partie laeuft weiter (stopp_tote=0)" % (
                        trupp.bilanz["tote"], st["t"]))
                if STOPP_TOTE and trupp.bilanz.get("tote", 0) >= STOPP_TOTE and not stopp_grund:
                    befehl({"pause": True}, 0.5)          # sofort anhalten, die Runde wird nur noch zu Ende geschrieben
                    stopp_grund = "STOPP: %d Assassinen tot bei Tick %d - Spiel angehalten (stopp_tote=%d)" % (
                        trupp.bilanz["tote"], st["t"], STOPP_TOTE)
            if V14 and streitkolben:
                # v14-Fruehabbruch (Daniel 22:05: "ich brauche nicht noch einen Run, wo nicht zwei Steinbrueche direkt neben dem
                # Vorratslager sind"): nach dem Holz-Zeitplan stehen beide Steinbrueche + Joche bei ~350 (30 Holz bei 120,
                # +28 je 110 Ticks; Kornspeicher 5, Steinbruch 25, A-Plantagen 9, Joch 5, Steinbruch 25, Joch 5)
                if st["t"] >= V14_STEIN_BIS and not fruehpruefung.get("stein") and not HOLZ_SPAM:   # E3: Steinbrueche absichtlich spaeter
                    fehlt = ["%s %s" % (NACH_TYP[typ]["name"], o) for typ, o in [(20, q) for q in V14_PLAN["brueche"]] +
                             ([] if JOCH_NACH_STEIN else [(4, j) for j in V14_PLAN["joche"] + V14_PLAN["joche_zwei"]])
                             if not steht_bei(G, typ, o)]
                    if fehlt:
                        schreib("FRUEHABBRUCH bei Tick %d: fehlt %s" % (st["t"], ", ".join(fehlt)))
                        break
                    fruehpruefung["stein"] = True
                    schreib("PRUEFUNG bestanden bei Tick %d: beide Steinbrueche + Joche stehen an den Plan-Plaetzen" % st["t"])
                lager_bis = min(2000, wirt.B_tick + 400) if wirt.B_tick else 2000      # v15: Umzug erst nach B
                teile = [g for g in G.values() if g["besitzer"] == SP and g["typ"] == 10]
                if not teile:
                    fruehpruefung.setdefault("ohne_lager_seit", st["t"])
                    if st["t"] - fruehpruefung["ohne_lager_seit"] > 150:
                        schreib("FRUEHABBRUCH bei Tick %d: seit Tick %d kein Lager (Holz und Stein kommen nicht an)" % (
                            st["t"], fruehpruefung["ohne_lager_seit"]))
                        break
                else:
                    fruehpruefung.pop("ohne_lager_seit", None)
                if STEIN_ZUERST and st["t"] >= 1500 and "stein_besetzt" not in fruehpruefung:
                    schreib("FRUEHABBRUCH bei Tick %d: Steinbrueche + Joche nicht besetzt (%s)" % (st["t"], BUCH.stand(G, st)))
                    break
                if st["t"] >= lager_bis and not fruehpruefung.get("lager") and UMZUG != "nein":
                    neu = steht_bei(G, 10, V14_PLAN["lager"], 6)   # 23:40: Platzwahl haelt Abstand zum Steinhaufen -> (91,268) statt (89,270)
                    alt = [n for n, g in G.items() if g["besitzer"] == SP and g["typ"] == 10 and
                           max(abs(g["x"] - BASIS_LAGER[0]), abs(g["y"] - BASIS_LAGER[1])) <= 6]
                    if not neu or alt:
                        schreib("FRUEHABBRUCH bei Tick %d: Lager nicht umgezogen (neu bei %s: %s, alt am Bergfried: %s)" % (
                            st["t"], V14_PLAN["lager"], neu or "keins", alt or "weg"))
                        break
                    fruehpruefung["lager"] = True
                    schreib("PRUEFUNG bestanden bei Tick %d: neues Lager steht bei %s, altes weg" % (st["t"], V14_PLAN["lager"]))
            if streitkolben and not V14 and not EXPERIMENT and not fruehpruefung.get("ok4000"):   # Lernkreis: diese Regel wuergte alle 4 1-Jahr-Versuche ab
                # schaerfer (Daniel 21:56: "er baut nur einen Steinbruch, hier wuerde ich auch abbrechen ... gleiches fuer
                # andere nicht optimal platzierte Gebaeude"): genug Steinbrueche, keiner weit vom Lager
                lager_teile = [g for g in G.values() if g["besitzer"] == SP and g["typ"] == 10]
                weit = [(g["x"], g["y"]) for g in G.values() if g["besitzer"] == SP and g["typ"] == 20 and lager_teile and
                        min(max(abs(g["x"] - l["x"]), abs(g["y"] - l["y"])) for l in lager_teile) > 40]
                # strenger (Daniel 21:57: "wenn das so frueh passiert und die Gewinnmarge so gering ist, musst du strenger sein")
                soll = 3 if st["t"] >= FRUEH_TICK else 2 if st["t"] >= 1500 else 0
                if st.get("G20", 0) < soll or (weit and st["t"] >= FRUEH_TICK):
                    schreib("FRUEHABBRUCH bei Tick %d: %d Steinbrueche (soll %d)%s" % (st["t"], st.get("G20", 0), soll,
                            ", weit vom Lager: %s" % weit if weit else ""))
                    break
                if st["t"] >= FRUEH_TICK:
                    fruehpruefung["ok4000"] = True
            if streitkolben and st["t"] >= FRUEH_TICK and not EXPERIMENT and not fruehpruefung.get("ok"):
                # Fruehabbruch (Daniel 21:55: "wenn du merkst, dass schon der Steinbruch nicht richtig gesetzt ist, muesstest du
                # eigentlich schon aufhoeren ... das sind alles verschwendete Zeiten/Versuche")
                fehlt = []
                if not st.get("G20", 0) and not HOLZ_SPAM:          # E3/E4: Steinbrueche absichtlich nach dem Holz
                    fehlt.append("kein Steinbruch")
                if [n for n in wirt.alt if n in G and G[n]["typ"] == 10 and max(abs(G[n]["x"] - BASIS_LAGER[0]), abs(G[n]["y"] - BASIS_LAGER[1])) <= 6]:
                    fehlt.append("Lager nicht umgezogen")
                if wirt.B_offen:
                    fehlt.append("B-Seasoning offen")
                if fehlt:
                    schreib("FRUEHABBRUCH bei Tick %d: %s" % (st["t"], ", ".join(fehlt)))
                    break
                fruehpruefung["ok"] = True
                schreib("FRUEHPRUEFUNG bestanden bei Tick %d (Steinbruch, Lager umgezogen, B-Seasoning)" % st["t"])
            if streitkolben and endspiel.get("abbruch"):
                schreib("FRUEHABBRUCH bei Tick %d: %s" % (st["t"], endspiel["abbruch"]))
                break
            if streitkolben:
                # Daniel 00:54: "Gerber und Kaesereien machen keinen Sinn, wenn kein Platz fuer Bevoelkerung ist, wenn's als letztes
                # gebaut wird" - mit Kasse gehen die Leute am Ende weg; Leder wird im Endspiel gekauft
                if leder is not None and KASSE == "nein" and not endspiel["fertig"] and not (BUCH is not None and HOLZ_SPAM and
                        sum(1 for g in G.values() if g["besitzer"] == SP and g["typ"] == 3) < HOLZ_SPAM):
                    ereignis += leder.schritt(st, G, wirt)
                if feldzug is not None:
                    if es is not None and not es.aktiv:
                        try:
                            neu_es = es.pruefen(st.get("t"))
                        except Exception as ex_e:            # ein Fehler im Endspurt beendet nie die Partie
                            neu_es, es = ["ENDSPURT FEHLER %r - Endspurt aus, Partie laeuft weiter" % (ex_e,)], None
                        ereignis += neu_es
                        if es is not None and es.aktiv:
                            feldzug.endspurt = True
                            if trupp is not None:            # Assassinen: auch sie auf den Lord, sobald es machbar ist
                                trupp.lord_aus = False
                                trupp.LORD_SPAETESTENS = 0
                            # der Planer baut nur noch Nahrung (KORREKTUR 1018l: ganz aus -> Apfelplantagen kamen nicht wieder)
                            ausbau.ohne = set(getattr(ausbau, "ohne", None) or ()) | ES_NICHT_NAHRUNG
                    es_an = es is not None and es.aktiv
                    if es_an:
                        pass                                 # 19.10. Endspurt: kein Waffenkauf, keine Produktion - Gold geht in Soeldner
                    elif prod is not None:
                        prod.stein_extra = bier.stein_bedarf() if bier is not None else 0
                        # 18.10. (1018f): auch der Stein-gegen-Holz-Tausch laesst den Stein fuer den Kornring liegen
                        prod.stein_extra += korn.stein_bedarf() if korn is not None else 0
                        # 19.10. (1019i: ein Fehler im Werkstattplaner beendete den Lauf mitten im Feldzug): ein Fehler in der
                        # Produktion wird gemeldet, beendet aber nie die Partie
                        try:
                            ereignis += prod.schritt(st, L, G, wirt, ausbau)
                        except Exception as ex_p:
                            ereignis.append("PRODUKTION FEHLER %r - Partie laeuft weiter" % (ex_p,))
                        if prod.stufe < 4 and st["gold"] - wirt.ruecklage(G)["gold"] >= Produktion.UEBERSCHUSS:
                            ereignis += ruestung_kaufen(st, G, wirt, ausbau, streitkolben, kaempfer_marken)
                    else:
                        ereignis += ruestung_kaufen(st, G, wirt, ausbau, streitkolben, kaempfer_marken)
                    # 19.10. Rang 3 (lordwache.py, Daniel 17:51 "berechnen, ob es reicht, deinen Lord zu killen"): faellt unser Lord
                    # in der Rechnung gegen den Anmarsch, greift das ganze Heer (mit Heimwache) den naechsten Feind am Lord an, der
                    # Feldzug ruht so lange; reicht es fuer den Gegner nicht, passiert nichts
                    # 19.10. 18:20 NEU nach 1018o (195-mal ausgeloest, das ganze Heer jagte Assassinen - Lord war nie gemessen): nur
                    # die KLEINSTE Gruppe, mit der der Lord die Rechnung ueberlebt, Heimwache zuerst (lordwache.abwehr); der
                    # Feldzug ruht nur, wenn er Leute dafuer abgeben muss
                    gefahr_l, feldzug_ruht = False, False
                    # 19.10. 18:45 MESSUNG (1018q: der Lord verlor 51.000 Leben an der Bergfried-Tuer, ohne dass ein Feind bis 6
                    # Felder stand oder auf ihn zielte - Feuer vermutet, nicht belegt): verliert der Lord Leben ohne Angreifer,
                    # die Brandzeit (fireDuration, raids.py) aller Gebaeude bis 6 Felder um ihn mitschreiben - erst messen
                    try:
                        lord_m = next(((n, e) for n, e in L.items() if e["besitzer"] == SP and e["typ"] == 55), None)
                        if lord_m:
                            ln_m, le_m = lord_m
                            vorher_m = fruehpruefung.get("lord_leben")
                            fruehpruefung["lord_leben"] = le_m["leben"]
                            angreifer_m = [n for n, e in L.items() if e["besitzer"] not in (0, SP)
                                           and (e.get("nahziel") == ln_m or e.get("zieleinheit") == ln_m)]
                            # 18:52 GEGENPROBE (1018r: 22 von 22 Verlusten ohne Angreifer mit Brand bis 6 Felder - aber brennt
                            # dort auch etwas, wenn er NICHTS verliert?): alle 3 Runden Leben, Verlust seit der letzten Probe,
                            # Angreifer und Brandwerte bis 6 Felder - Auswertung als Vierfeldertafel Brand x Verlust
                            if runde % 3 == 0:
                                p_alt = fruehpruefung.get("lord_probe")
                                fruehpruefung["lord_probe"] = le_m["leben"]
                                brand_p = []
                                for n, g in G.items():
                                    if max(abs(g["x"] - le_m["x"]), abs(g["y"] - le_m["y"])) <= 6 and len(brand_p) < 12:
                                        f_p = peek(0xF98520 + n * 0x32C + 0x14 + 702)[0] & 0xFFFF
                                        if f_p:
                                            brand_p.append("%d/%d/%d" % (n, g["typ"], f_p))
                                print("LORD-FEUER-PROBE Tick %s: Leben %d, Verlust seit Probe %d, Angreifer %d, Brand (nr/typ/wert): %s" % (
                                    st.get("t"), le_m["leben"], (p_alt - le_m["leben"]) if p_alt else 0, len(angreifer_m),
                                    " ".join(brand_p) or "-"), flush=True)
                            if vorher_m and le_m["leben"] < vorher_m and not angreifer_m:
                                # 19:10: bis 12 Felder (1018t: 8 Verluste ohne Brand bis 6 Felder) - mit Abstand, um den Radius zu messen
                                nah_m = sorted([(n, g["typ"], g["x"], g["y"]) for n, g in G.items()
                                                if max(abs(g["x"] - le_m["x"]), abs(g["y"] - le_m["y"])) <= 12],
                                               key=lambda z: max(abs(z[2] - le_m["x"]), abs(z[3] - le_m["y"])))
                                brand_m, brand_orte = [], []
                                for n, typ_m, gx_m, gy_m in nah_m[:25]:
                                    f_m = peek(0xF98520 + n * 0x32C + 0x14 + 702)[0] & 0xFFFF
                                    if f_m:
                                        d_m = max(abs(gx_m - le_m["x"]), abs(gy_m - le_m["y"]))
                                        brand_m.append("%d Typ %d (%d,%d) Abstand %d Brand %d" % (n, typ_m, gx_m, gy_m, d_m, f_m))
                                        if d_m <= 6:
                                            brand_orte.append((gx_m, gy_m))
                                ereignis.append("LORD-VERLUST ohne Angreifer: %d -> %d bei (%d,%d); Gebaeude bis 12 Felder %d, brennend: %s" % (
                                    vorher_m, le_m["leben"], le_m["x"], le_m["y"], len(nah_m), "; ".join(brand_m) or "keines"))
                                # 19.10. 19:05 FEUER-FLUCHT (lordwache.fluchtpunkt; 1018q/r/s gemessen, Gegenprobe 1018s): weg vom Brand
                                if brand_orte and LORD_FEUER:
                                    import selfaware.micro.tasks.lordwache as LWf
                                    ziel_f = LWf.fluchtpunkt((le_m["x"], le_m["y"]), brand_orte,
                                                             belegt=[(g["x"], g["y"]) for g in G.values()])
                                    if ziel_f:
                                        befehl({"halten": {"nr": [ln_m], "x": ziel_f[0], "y": ziel_f[1]}}, 1.0, bis="HALTEN")
                                        fruehpruefung.setdefault("lord_feuer", ((le_m["x"], le_m["y"]), runde))
                                        fruehpruefung["lord_feuer_frei"] = runde
                                        ereignis.append("LORD-FEUER-FLUCHT nach %s (Braende %s)" % (ziel_f, brand_orte))
                            # zurueck an den alten Platz, wenn dort BRAND_FREI_RUNDEN Runden lang (Probe alle 3) nichts mehr brennt
                            lf = fruehpruefung.get("lord_feuer")
                            if lf and LORD_FEUER and runde % 3 == 0:
                                import selfaware.micro.tasks.lordwache as LWf
                                brennt_f = any((peek(0xF98520 + n * 0x32C + 0x14 + 702)[0] & 0xFFFF)
                                               for n, g in G.items()
                                               if max(abs(g["x"] - lf[0][0]), abs(g["y"] - lf[0][1])) <= LWf.BRAND_R)
                                if brennt_f:
                                    fruehpruefung["lord_feuer_frei"] = runde
                                elif runde - fruehpruefung.get("lord_feuer_frei", runde) >= LWf.BRAND_FREI_RUNDEN:
                                    befehl({"halten": {"los": [ln_m]}}, 1.0, bis="HALTEN")
                                    ereignis.append("LORD-FEUER vorbei: Lord frei (alter Platz %s seit %d Runden ohne Brand)" % (
                                        lf[0], runde - fruehpruefung["lord_feuer_frei"]))
                                    fruehpruefung.pop("lord_feuer", None)
                    except Exception as ex_m:
                        ereignis.append("LORD-VERLUST-MESSUNG FEHLER %r" % (ex_m,))
                    try:
                        import selfaware.micro.tasks.lordwache as LW_m
                        gefahr_l, text_l, feinde_l, ln_l = LW_m.bedrohung(L, SP)
                        if gefahr_l and feinde_l:
                            fz_l = set(feldzug.einheiten(L))
                            heer_l = sorted(fz_l | set(feldzug.heimwache))
                            wahl_l, reicht_l, wtext_l = LW_m.abwehr(L, SP, feinde_l, heer_l, vorrang=feldzug.heimwache)
                            feldzug_ruht = bool(set(wahl_l) & fz_l)
                            if wahl_l and runde - fruehpruefung.get("lordwache_befehl", -99) >= 5:
                                # Wegfuehrung frei: Abwehr am eigenen Lord - Lordwache gegen den naechsten Angreifer
                                befehl({"angriff": {"einheiten": sorted(wahl_l), "ziel": feinde_l[0]}}, 1.0, bis="ANGRIFF")
                                fruehpruefung["lordwache_befehl"] = runde
                                ereignis.append("LORDWACHE: %s - %s: %d von %d greifen Feind %d an%s" % (
                                    text_l, wtext_l, len(wahl_l), len(heer_l), feinde_l[0], " (Feldzug ruht)" if feldzug_ruht else ""))
                    except Exception as ex_l:
                        ereignis.append("LORDWACHE FEHLER %r - Partie laeuft weiter" % (ex_l,))
                    try:
                        if not feldzug_ruht:
                            ereignis += feldzug.schritt(st, L, G, befehl)
                    except Exception as ex_z:
                        ereignis.append("FELDZUG FEHLER %r - Partie laeuft weiter" % (ex_z,))   # 19.10. (1019i): nie den Lauf beenden
                    # 19.10. (1019g: das Heer blieb bei 5 Mann, Gold 1.163 lag brach; Daniel: "beim naechsten Run sollen beide
                    # Nomaden sterben"): Soeldner fuers Heer, sobald Gold ueber der Ruecklage + HEER_GOLD_RAND liegt - arab.
                    # Schwertkaempfer (Editor-Duelle: 28.000 Leben, ~180 je Takt), jeder vierte ein arab. Bogen; hoechstens 2 je
                    # Runde und bis HEER_MAX im Heer
                    posten_h = next((n for n, g in G.items() if g["besitzer"] == SP and g["typ"] == 8), None)
                    if posten_h is not None and es_an and BESTELLUNG.darf("angriff"):
                        # 19.10. Endspurt (Daniel: "all mein Gold in Schwertkaempfer"): alles Gold, so viele wie Bauern am Feuer
                        import selfaware.game.ucp.bauen as BA_h
                        nahrung_h = sum(st.get(k_, 0) for k_ in NAHRUNG_PREIS)
                        n_h = es_schwertkaempfer(st["gold"], st.get("feuer", 0), nahrung_h, nahrung_puffer(st.get("leute", 0)))
                        for _ in range(n_h):
                            BA_h.werbe(ES_SCHWERT, posten_h)
                        if n_h:
                            ereignis.append("ENDSPURT-WERBUNG: %d arab. Schwertkaempfer (Gold %d, Feuer %d, Heer jetzt %d)" % (
                                n_h, st["gold"], st.get("feuer", 0), len(feldzug.einheiten(L)) + n_h))
                    elif posten_h is not None and runde % 2 == 0 and BESTELLUNG.darf("angriff"):
                        import selfaware.game.ucp.bauen as BA_h
                        if HEER_ANTEIL > 0:      # B-132: die Heereskasse zahlt (ohne Rand - sie ist der Rand)
                            frei_h = min(getattr(wirt, "heer_kasse", 0.0), st["gold"] - wirt.ruecklage(G, ohne_heer=True)["gold"])
                        else:
                            frei_h = st["gold"] - wirt.ruecklage(G)["gold"] - HEER_GOLD_RAND
                        heer_n, n_h, feuer_h = len(feldzug.einheiten(L)), 0, st.get("feuer", 0)
                        while n_h < 2 and heer_n + n_h < HEER_MAX and feuer_h - n_h >= 1:
                            typ_h = 70 if (fruehpruefung.get("heer_zaehler", 0) + n_h) % 4 == 3 else 75
                            if frei_h < SOELDNER_GOLD[typ_h]:
                                break
                            BA_h.werbe(typ_h, posten_h)
                            frei_h -= SOELDNER_GOLD[typ_h]
                            if HEER_ANTEIL > 0:
                                wirt.heer_ausgabe(SOELDNER_GOLD[typ_h])
                            n_h += 1
                        if n_h:
                            fruehpruefung["heer_zaehler"] = fruehpruefung.get("heer_zaehler", 0) + n_h
                            if fruehpruefung["heer_zaehler"] % 10 < n_h or fruehpruefung["heer_zaehler"] <= 2:
                                ereignis.append("HEER-WERBUNG: %d Soeldner fuers Heer angeworben (zusammen %d, Heer jetzt %d), Gold %d" % (
                                    n_h, fruehpruefung["heer_zaehler"], heer_n + n_h, st["gold"]))
                else:
                    ereignis += bilanz_schritt(st, L, G, ausbau, streitkolben, endspiel, runde, kaempfer_marken)
                if feldzug is None and not endspiel["fertig"] and weg != "bilanz":     # weg=bilanz: nur Wirtschaft + Bilanz-Endspiel (v5)
                    ereignis += prod.schritt(st, L, G, wirt, ausbau) if prod else ruestung_kaufen(st, G, wirt, ausbau, streitkolben, kaempfer_marken)
                # Daniel 11.10. "Nomade installieren, gegen sie gewinnen": ab ANGRIFF_AB Streitkolbenkaempfern alle auf den
                # feindlichen Lord (Befehl wie der Lord-Angriff der Assassinen); Ende erst bei SIEG/NIEDERLAGE
                # Daniel 11.10. 16:41/16:44: der gegnerische Lord darf im ersten Spieljahr (bis Tick 9.600) keinen Schaden nehmen
                if ANGRIFF_AB and st.get("T26", 0) >= ANGRIFF_AB and runde % 10 == 0 and st["t"] < LORD_SCHUTZ_BIS                     and "lordschutz_gemeldet" not in fruehpruefung:
                    fruehpruefung["lordschutz_gemeldet"] = st["t"]
                    ereignis.append("ANGRIFF wartet: %d Streitkolbenkaempfer bereit bei Tick %d, Lord-Schutz bis Tick %d" % (
                        st.get("T26", 0), st["t"], LORD_SCHUTZ_BIS))
                if ANGRIFF_AB and st.get("T26", 0) >= ANGRIFF_AB and runde % 10 == 0 and st["t"] >= LORD_SCHUTZ_BIS:
                    feind = next((n for n, e in L.items() if e["typ"] == 55 and e["besitzer"] not in (0, SP)), None)
                    kolben = [n for n, e in L.items() if e["besitzer"] == SP and e["typ"] == 26]
                    if feind and kolben:
                        befehl({"angriff": {"einheiten": kolben, "ziel": feind}}, 1.0, bis="ANGRIFF")
                        if "angriff_start" not in fruehpruefung:
                            fruehpruefung["angriff_start"] = st["t"]
                            ereignis.append("ANGRIFF auf den feindlichen Lord Nr %d mit %d Streitkolbenkaempfern ab Tick %d (Lord-Leben %d)" % (
                                feind, len(kolben), st["t"], L[feind]["leben"]))
                            if ZUSCHAU_TEMPO:
                                if not (UEBERNEHMEN or MENSCH_GEGNER):
                                    befehl({"tempo": ZUSCHAU_TEMPO}, 1.0, bis="TEMPO")
                                ereignis.append("TEMPO %d ab dem ersten Angriff (zum Zuschauen)" % ZUSCHAU_TEMPO)
                        # Beleg, dass der Befehl wirkt: Abstand der Kaempfer zum Lord und dessen Leben je Angriffsrunde
                        lx, ly = L[feind]["x"], L[feind]["y"]
                        abst = sorted(max(abs(L[n]["x"] - lx), abs(L[n]["y"] - ly)) for n in kolben)
                        ereignis.append("ANGRIFF Stand Tick %d: %d Kaempfer, Abstand zum Lord naechster %d / Mitte %d, Lord-Leben %d" % (
                            st["t"], len(kolben), abst[0], abst[len(abst) // 2], L[feind]["leben"]))
                if feldzug is None and st.get("T26", 0) >= streitkolben and not kasse.get("endziel"):
                    schreib("ZIEL %d Streitkolbenkaempfer erreicht bei Tick %d" % (streitkolben, st["t"]))
                    # Daniel 11.10. 14:28 "erst die 50, dann 100 Streitis in einem Run": gestufte Ziele - nach jeder Stufe
                    # beginnt die naechste mit frischem Endspiel, die Wirtschaft laeuft weiter (vor dem letzten Ziel kein Abriss)
                    weiter = [z for z in (STUFEN or []) if z > streitkolben]
                    if not weiter:
                        if ANGRIFF_AB:
                            kasse["endziel"] = True       # weiterspielen bis SIEG/NIEDERLAGE
                            continue
                        break
                    streitkolben = weiter[0]
                    endspiel = {"fertig": False, "tabelle": None}
                    ausbau.nach_abriss = False
                    if prod is not None:
                        prod.ziel = streitkolben
                    ZWISCHENZIEL = streitkolben != STUFEN[-1]
                    # 11.10. (Lauf 50,100: nach Ziel 50 nur noch 0-1 Bauern am Feuer, Beliebtheit 57 = Liga-Zuzug 8 statt 36 bei 90):
                    # Knopf stufe2_beliebt=hoch - der Haushalt holt die Beliebtheit auf 90 zurueck, notfalls mit Bestechung
                    kasse["stufe2_hoch"] = STUFE2_BELIEBT == "hoch"
                    schreib("NAECHSTES ZIEL %d Streitkolbenkaempfer ab Tick %d (Endspiel neu, Wirtschaft laeuft weiter)" % (
                        streitkolben, st["t"]))
                tz = uhr("ruestung", tz)
            # B-179: Raid und Bierkette stehen nicht mehr im Angriffszweig. Mit Feldzug laufen sie wie bisher, ohne ihn nur mit ohne_angriff=ja.
            if raid_laeuft:
                try:
                    if AUSWEICHEN and brand.kern is None:
                        from selfaware.execution import kernweg as KW
                        ausweichen_kern([(vorstoss, KW.VORSTOSS), (brand, KW.BRANDTRUPP)], ereignis)
                    # S162: greifen die Assassinen den Lord an, gehen die Raid-Nahkaempfer mit
                    lt_r = getattr(trupp, "lordtrupp", None) or {}
                    raid_e.nahkampf.lord = lt_r.get("lord") if LORD_SOFORT and lt_r.get("phase") == "angriff" else None
                    # Daniel 16.11.2026 21:41/21:42: die Schuetzen des Vorstosses ruecken mit vor (vorstoss.LORD_SCHUETZEN_R)
                    if vorstoss is not None:
                        vorstoss.lord = raid_e.nahkampf.lord
                    # Daniel 16.11.2026 23:13: Sklaven auf den Kornspeicher am Lord (raids.KORN_SKLAVEN)
                    l_r = raid_e.nahkampf.lord
                    raid_e.brand.lord_ort = (L[l_r]["x"], L[l_r]["y"]) if l_r is not None and l_r in L else None
                    ereignis += raid_e.schritt(st["t"], L, G, befehl)
                except Exception as ex_r:
                    ereignis.append("RAIDS FEHLER %r - Partie laeuft weiter" % (ex_r,))
            # B-179: Alle Raid-Werbungen an einer Stelle. Was gekauft wird, entscheidet die Bestellung (Steckplatz raidbestellung), hier wird nur ausgefuehrt.
            if voll and BESTELLUNG.darf("raid") and posten and not hunger_r:
                try:
                    import selfaware.game.ucp.bauen as BA_r
                    # B-181: was ein Modul fuehren kann und welche Ziele schon vergeben sind - nur die Bestellung nach Wirkung nutzt es
                    steuerbar_r, belegt_r = set(), set()
                    if raid_e is not None:
                        steuerbar_r |= {RA.SKLAVE, RA.PFERDEBOGEN} | set(NK.KANN) | ({RA.SCHLEUDER} if RA.DECKUNG_SOLL > 0 else set())
                        steuerbar_r |= {70} if vorstoss is not None and vorstoss.fuehrt(st["t"]) else set()     # arabische Bogenschuetzen fuehrt der Vorstoss (vorstoss.SCHUETZEN), B-182: nur bis zu seinem Ende
                        belegt_r |= {("g", nr) for nr in brand.ziel.values()} | set(raid_e.nahkampf.ziel.values())
                        belegt_r |= {("e", v[1]) for v in reiter.befohlen.values() if v[0] == "jagd"}
                    if trupp is not None:
                        steuerbar_r.add(RB.ASSASSINE)
                    ereignis += _sklaven_nach_bedarf(RA, L, st["t"])     # Kern 89
                    for typ_r, n_r in raid_b.schritt(RB.Lage(
                            runde=runde, gold=st["gold"], ruecklage=wirt.ruecklage(G)["gold"],
                            ruecklage_soeldner=wirt.ruecklage(G, ohne_heer=HEER_ANTEIL > 0)["gold"], feuer=st.get("feuer", 0),
                            endspurt=es is not None and es.aktiv, soeldner_erlaubt=raid_laeuft, assassine_erlaubt=assassine_erlaubt,
                            # 17.11.2026 20:13: alle eigenen Sklaven zaehlen (die fuehrt jetzt der Nahkampf-Raid, nicht mehr der Brandtrupp)
                            sklaven=sum(1 for e_s in L.values() if e_s.get("besitzer") == SP and e_s.get("typ") == RA.SKLAVE and e_s.get("leben", 1) > 0),
                            reiter=len(reiter.einheiten(L)) if reiter is not None else 0,
                            schleuderer=len(deckung.einheiten(L)) if deckung is not None else 0,
                            L=L, G=G, sp=SP, start=(G[posten[0]]["x"], G[posten[0]]["y"]), steuerbar=frozenset(steuerbar_r), belegt=frozenset(belegt_r),
                            greift_an=raid_e.greift_an if raid_e is not None else None,
                            sklaven_platz=raid_e.sklaven_platz if raid_e is not None else None,
                            vorhanden=raid_e.vorhanden(L) if raid_e is not None else (),
                            # Plan_Kornbrand.md (Daniel 17.11.2026 19:51/19:59): Sklaven zuerst, solange Pennerhof-Ziel und Nahkaempfer da sind
                            frueh=raid_e.frueh(L, G) if raid_e is not None and hasattr(raid_e, "frueh") else False)):
                        if typ_r == RB.ASSASSINE:
                            # 17.11.2026 (Daniel 16.11. 23:49/23:56, RaidBestellungAlles): die Bestellung kann mehrere je Runde kaufen - alle anwerben
                            for i_r in range(n_r):
                                befehl({"werbe": {"typ": RB.ASSASSINE, "gebaeude": posten[0]}}, 1.0, bis="WERBE")
                                geworben += 1
                                if geworben == 1 or geworben % 5 == 0:     # der erste zaehlt einzeln (gewinn_5: Zeitpunkt fehlte)
                                    ereignis.append("%d Assassinen angeworben (Gold jetzt %d, %d leben, Soll %d%s)" % (
                                        geworben, st["gold"], a_stand["lebend"] + i_r + 1, ziel_a, " mit Raid-Ueberschuss" if ziel_a > assassinen else ""))
                            if n_r > 1:
                                ereignis.append("ASSASSINEN ZUGLEICH: %d in dieser Runde angeworben (Gold %d, Ruecklage %d, Feuer %d)" % (
                                    n_r, st["gold"], wirt.ruecklage(G)["gold"], st.get("feuer", 0)))
                            a_stand["zuletzt"] = st["t"]
                            continue
                        for _ in range(n_r):
                            BA_r.werbe(typ_r, posten[0])
                        if HEER_ANTEIL > 0:
                            wirt.heer_ausgabe(n_r * EH.ARTEN[typ_r].gold)
                        if raid_e is not None:
                            raid_e.nahkampf.bestellt(typ_r, n_r)     # B-181: die bestellten Nahkaempfer fuehrt der Nahkampf-Raid
                        ereignis.append("RAID-WERBUNG: %d %s" % (n_r, {RA.SKLAVE: "Sklaven", RA.SCHLEUDER: "Schleuderer (Deckung)", RA.PFERDEBOGEN: "Pferdebogen"}.get(typ_r, EH.name(typ_r))))
                    ereignis += getattr(raid_b, "begruendung", [])
                except Exception as ex_r:
                    ereignis.append("RAIDS FEHLER %r - Partie laeuft weiter" % (ex_r,))
            # W1 Schlafwerbung (Daniel 24.11.2026 23:05 "Wir schlaefern einfach z.B. Eisenminen oder andere gebaeude ein rekrutieren und
            # lassen dann die bauern diese gebaeude wieder besetzen"): laeuft JEDE Runde - der Wecken-Waechter darf nie an einer Bedingung haengen;
            # anwerben und schlafen legen haengen nur am Gold (in schritt) und am Soeldnerposten; das Tor "raid" bleibt Ausschalter der Aufstellung.
            # Daniel 24.11.2026 23:33 "warum du die schlafwerbung ueberhaupt an irgendwas bindest anders als dass geld da ist", 23:35 "ja nur gold".
            # Versuch 7, Takt 59555-62403: sechsmal schlafen gelegt, 100-138 Bauern am Feuer, jedes Mal 0 Reiter - "volle Runde"/"kein Hunger"
            # (vom Nachbarblock abgeschrieben, ohne Grund) waren in der Werberunde falsch
            try:
                darf_s = bool(posten and BESTELLUNG.darf("raid"))
                schlaf_z = {a_s: peek(schlaf_adresse(SP, a_s))[0] & 0xFF for a_s in SCHLAF_ARTEN}
                bef_s, txt_s = schlaf_w.schritt(st["t"], st["gold"] - wirt.ruecklage(G)["gold"] - HEER_GOLD_RAND, st.get("feuer", 0), schlaf_z,
                                                posten[0] if darf_s else None)
                for b_s in bef_s:
                    if b_s[0] == "schlaf":
                        befehl({"spielbefehl": {"nr": BEFEHL_SCHLAF, "werte": [b_s[1]]}}, 0.8, bis="SPIELBEFEHL")
                    else:
                        befehl({"werbe": {"typ": b_s[1], "gebaeude": b_s[2]}}, 1.0, bis="WERBE")
                ereignis += txt_s
            except Exception as ex_s:
                ereignis.append("SCHLAFWERBUNG FEHLER %r - Partie laeuft weiter" % (ex_s,))
            if voll and HEER_UEBERSCHUSS and BESTELLUNG.darf("raid") and trupp is not None and posten and not hunger_r:     # S165
                frei_h = st.get("gold", 0) - wirt.ruecklage(G)["gold"] - HEER_GOLD_RAND
                n_h = min(max(frei_h, 0) // EH.ARTEN[RB.ASSASSINE].gold, max(st.get("feuer", 0) - rohstoffe_arbeiter(), 0))   # S170
                for _ in range(n_h):
                    befehl({"werbe": {"typ": RB.ASSASSINE, "gebaeude": posten[0]}}, 1.0, bis="WERBE")
                if n_h:
                    a_stand["zuletzt"] = st["t"]
                    ereignis.append("HEER AUS DEM UEBERSCHUSS: %d Assassinen (Gold %d, Ruecklage %d + Rand %d, Bauern am Feuer %d)" % (
                        n_h, st.get("gold", 0), wirt.ruecklage(G)["gold"], HEER_GOLD_RAND, st.get("feuer", 0)))
            if voll and bier is not None and not (es is not None and es.aktiv) and runde % 5 == 0:     # Endspurt: keine neuen Betriebe
                try:
                    ereignis += bier.schritt(st, G, wirt.ruecklage(G))
                except Exception as ex_z:
                    ereignis.append("BIER FEHLER %r - Partie laeuft weiter" % (ex_z,))   # 19.10. (1019i): nie den Lauf beenden
            # Feindlicher Lord: jede Runde mit Lebensverlust mitschreiben - wer steht bei ihm? (9i/9j: Sieg ohne Befehl auf ihn)
            for n, e in L.items():
                if e["typ"] == 55 and e["besitzer"] not in (0, SP):
                    alt = feindlord.get(n)
                    if alt is not None and e["leben"] < alt:
                        bei = {}
                        for m, u in L.items():
                            if u["besitzer"] == SP and max(abs(u["x"] - e["x"]), abs(u["y"] - e["y"])) <= 5:
                                bei[u["typ"]] = bei.get(u["typ"], 0) + 1
                        ereignis.append("MESSUNG Feindlord %d: leben %d -> %d bei (%d,%d), eigene in 5 Feldern %s" % (
                            n, alt, e["leben"], e["x"], e["y"], bei or "keine"))
                    feindlord[n] = e["leben"]
            tz = time.time()
            if voll and not (streitkolben and endspiel["fertig"]):    # nach dem Endspiel ruht die Wirtschaft (v6: baute A-Plantagen nach)
                ereignis += wirt.schritt(st, L, G)
                ereignis += ausbau.schritt(st, L, G, runde)    # im Endspurt nur Nahrung (ausbau.ohne, endspurt.NICHT_NAHRUNG)
            tz = uhr("wirtschaft", tz)
            import selfaware.services.wegkarte as W_karte
            # B-182 S146 (Daniel 14.11.2026 23:03 "ja probieren wir es so, sollte es zu sehr laggen müssen wir das vlt schlauer
            # gestalten"): neu gelesen auch, sobald ein Gebaeude dazukommt - Partie 18 legte einen Wegpunkt in einen Hof, den die Karte
            # nicht kannte; jedes Lesen steht in der Mitschrift, seine Zeit in ZEITEN als "wegkarte"
            wk_grund = W_karte.neu_lesen(runde, wegf_karte_runde, G, wegf_karte_geb, WEGKARTE_RUNDEN) if wegf is not None else None
            if wk_grund:
                # B-182 (Partie 11.11. 22:37, Daniel 22:41: "warum wird denn der soeldnerposten als unbegehbar gegolten? macht doch keinen sinn offensichtlich sammeln die sich dort ja"):
                # begehbar ist, was die Weg-Ebene des Spiels erlaubt. S147 (Daniel 23:10 "Ja, beide bauen"): bei neuen Gebaeuden nur
                # die Ausschnitte um sie (W_karte.AUSSCHNITT_BIS), sonst die ganze Karte
                rechtecke = (W_karte.rechtecke_fuer(G, wegf_karte_geb) if wk_grund.startswith("neue Gebaeude") and wegf.gelaende
                             else None)
                wegf_karte_runde, wegf_karte_geb = runde, {n: g.get("typ") for n, g in G.items()}
                t_wk = time.time()
                try:
                    if rechtecke is None:
                        neue_karte, wk_art = W_karte.karte_holen(befehl), "ganz"
                    else:
                        neue_karte, wk_art = wegf.gelaende, "Ausschnitte %d" % len(rechtecke)
                        for r_wk in rechtecke:
                            k_wk = W_karte.ausschnitt_holen(*r_wk, befehl_fn=befehl)
                            if k_wk is None:
                                neue_karte = None
                                break
                            neue_karte = W_karte.flicken(neue_karte, k_wk)
                    if neue_karte is None:
                        ereignis.append("WEGKARTE keine Antwort - die Wegfuehrung rechnet mit der alten Karte")
                    else:
                        wegf.karte(neue_karte)
                        # Daniel 16.11.2026 21:44 ("was spricht dagegen die wegebene jeder unserer einheit zu geben?"): die Assassinen planen
                        # auf derselben Weg-Ebene (Probe 16: Wegpunkte hinter eigenen Mauern/Graeben, die die Startkarte nicht kennt)
                        if trupp is not None and hasattr(trupp, "karte_neu"):
                            trupp.karte_neu(neue_karte)
                        ereignis.append("WEGKARTE gelesen Runde %d Takt %s (%s, %s), %.2f s" % (
                            runde, st.get("t"), wk_grund, wk_art, time.time() - t_wk))
                except Exception as ex_wk:
                    ereignis.append("WEGKARTE FEHLER %r - die Wegfuehrung rechnet mit der alten Karte" % (ex_wk,))
                tz = uhr("wegkarte", tz)
            if wegf is not None:              # B-182: einmal je Runde, nachdem Waechter und Raid ihre Ziele gesetzt haben
                try:
                    raid_kern(wegf, runde, ereignis)
                    gruppe_pruefen(wegf.kern, L, G, (wegf,) + ((_ERSTER["wf"],) if _ERSTER.get("wf") is not None else ()))
                    wegf.schritt(L, G, befehl)
                except Exception as ex_wf:
                    ereignis.append("WEGFUEHRUNG FEHLER %r - Partie laeuft weiter" % (ex_wf,))
            try:      # B-182 Logbuch je Einheit: Absicht jedes Moduls, Laufphase der Wegfuehrung, wer ohne Auftrag ist
                for z_ul in collect_round(ulog, st["t"], L, G, w, graben, trupp, raid_e if raid_laeuft else None, wegf):
                    print(z_ul, flush=True)
                lage.intents = ulog.table()
            except Exception as ex_ul:
                ereignis.append("LOGBUCH FEHLER %r - Partie laeuft weiter" % (ex_ul,))
            bedarf = sum(ARBEITER_JE[t] * st.get("G%d" % t, 0) for t in ARBEITER_JE)
            puffer = streitkolben and not endspiel["fertig"] and ENTSCHEIDER != "kausal" and wohnraum_fehlt(st, G)[0]   # Huetten vorab, aber nur mit Arbeit (23:21)
            if voll and st["holz"] >= 5 + wirt.ruecklage(G)["holz"] and ((bedarf > st["platz"] and st["feuer"] < 2) or puffer or (trupp is not None and st["feuer"] == 0 and st["platz"] - st["leute"] <= 2)):
                ereignis.append("Huette %s (Bedarf %d, Platz %d, Leute %d, Feuer %d)" % (baue_haus(), bedarf, st["platz"], st["leute"], st["feuer"]))
            zeile = "%5d | %3d %3d %3d | %3d %3d | %6.2f | %d/%d (%d) | %d %d | %s" % (
                st["t"], st["holz"], st["stein"], st["eisen"], st["apfel"], st["brot"], st["beliebt"] / 100.0, st["leute"],
                st["platz"], st["feuer"], st.get("T3", 0), st.get("T13", 0), "; ".join(ereignis) or "-")
            tz = uhr("haus_lager_zeile", tz)
            if ereignis or (voll and runde % 10 == 1):
                schreib(zeile)
            if voll and runde % 10 == 0:
                schreib("ZEITEN nach %d Runden: %s" % (runde, ", ".join("%s %.2f s" % kv for kv in sorted(zeiten.items(), key=lambda kv: -kv[1]))))
                schreib(steuer_zeile(steuer_takte))
            if stopp_grund:
                schreib(stopp_grund); break
            serie.gut()                   # 18.10.: diese Runde lief vollstaendig durch
        except (KeyboardInterrupt, SystemExit):
            raise
        except Exception as ex:
            # 18.10. (1v1 1018a/c: ein Fehler in einer Runde beendete den Lenker und hielt das Spiel fuer beide an; Daniel
            # 22:22 "fixe ... alle moeglichen auftretenden Fehlermeldungen"): mit Partner melden und weiterspielen,
            # aufgeben erst nach partner.GRENZE_S ohne vollstaendige Runde. Ohne Partner wie bisher laut abbrechen (06.10.)
            if not PARTNER:
                raise
            zeile_f, aufgeben, erstes_f = serie.fehler(ex, runde, letzter_tick)
            schreib(zeile_f)
            if erstes_f:
                import traceback
                traceback.print_exc()
            if aufgeben:
                ENDE.melde("absturz", zeile_f, letzter_tick, lage=lage.pfad, ertrag=lernlog)
                raise
            time.sleep(0.2)
    ende_art, ende_text = ende_grund or ("ende", "Phase 2 beendet")
    if PARTNER:
        ENDE.melde(ende_art, ende_text, letzter_tick, lage=lage.pfad, ertrag=lernlog)   # Dateien fuer den Partievergleich
    # 18.10.: im 1v1 haelt nur an, wer als Letzter aufhoert (oder wenn die Partie vorbei ist) - sonst stand das Spiel fuer den
    # Partner still und er brach nach 30 s ab (1018b, 1018d)
    if UEBERNEHMEN or MENSCH_GEGNER:
        schreib("Ende: das Spiel gehoert dem Menschen - kein Anhalten")
    elif not PARTNER or ENDE.anhalten_erlaubt(vorbei=ende_art in ("sieg", "niederlage")):
        befehl({"pause": True}, 0.5)
    else:
        schreib("1v1: Spiel bleibt fuer den anderen Lenker laufen (%s: %s)" % (ende_art, ende_text))
    schreib(serie.bericht())
    from selfaware.game.ucp import laden as _laden_og
    if _laden_og.OBERGRENZE is not None:
        schreib("OBERGRENZE am Ende: %s" % _laden_og.OBERGRENZE.stand())
    if brand is not None:
        schreib("RAIDS: %s; %s; %s; %s" % (brand.bericht(), reiter.bericht(), deckung.bericht(), raid_e.nahkampf.bericht()))
        if vorstoss is not None:
            schreib(vorstoss.bericht())
    if GZ is not None:
        schreib(GZ.bericht())
    st, L, G = runde_lesen()
    schreib("Ende Phase 2 bei Tick %s nach %d Runden (%.1f s je Runde); Kornspeicher %d, Holzfaeller %d, Apfelplantagen %d%s" % (
        st.get("t"), runde, (time.time() - t0) / max(runde, 1), st.get("G19", 0), st.get("G3", 0), st.get("G32", 0),
        (("; Waechter: " + w.bericht()) if w else "") + (("; Angriff: " + trupp.bericht()) if trupp else "")))
    schreib("Wirtschaft: " + wirt.bericht())
    schreib(ausbau.bericht())
    if haus is not None:
        schreib(haus.bericht())
    if BUCH is not None:
        BUCH.abgleich(G, L, st)
        schreib(BUCH.stand(G, st))
    try:
        # Daniel 22:44: "ALLES festhalten" - jeder Lauf wird vermessen und sein Wissen an data/research/wissen_ablauf_ab_20261115.jsonl gehaengt (B-196)
        import selfaware.telemetry.ablaufanalyse as AA
        erg, _ = AA.analyse(lage.pfad, SP)
        schreib(AA.text(erg))
        schreib("Wissen angehaengt: %s" % AA.wissen_anhaengen(erg))
    except Exception as ex:
        schreib("ABLAUFANALYSE fehlgeschlagen: %r" % ex)
    schreib("ENDSPURT: %s" % (("aktiv ab Tick %d - %s" % (es.aktiv_seit, es.grund)) if es is not None and es.aktiv
                              else "nicht ausgeloest" if es is not None else "aus"))
    try:
        # Daniel 19.10. 16:11: "baue solche Analysetools fuer jede zukuenftige Partie ein, damit man immer nachvollziehen
        # kann warum und dann auch ab wann jemand im Nachteil ist" - partie_vergleich.py. Im 1v1 kommen die Dateien des
        # Partners aus seiner Ende-Meldung; wer zuletzt aufhoert, hat beide (der andere vergleicht mit Gebaeuden und
        # Einheiten aus dem eigenen Lageprotokoll, das alle Spieler enthaelt)
        import selfaware.telemetry.partie_vergleich as PV
        lagen, ertraege = [lage.pfad], [lernlog]
        m_p = ENDE.partner() if PARTNER else None
        if m_p and m_p.get("lage"):
            lagen.append(m_p["lage"])
            ertraege.append(m_p.get("ertrag"))
        erg_v = PV.analyse(lagen, ertraege, haupt_sp=SP, nur=SP)
        schreib(PV.text(erg_v))
        schreib("Partievergleich gesichert: %s" % PV.sichern(erg_v, os.path.join(D, "vergleich_%s%s.json" % (
            time.strftime("%Y%m%d_%H%M%S"), LAUF_ENDUNG))))
    except Exception as ex:
        schreib("PARTIEVERGLEICH fehlgeschlagen: %r" % ex)
    ausbau.sichern(os.path.join(D, "ertrag_gelernt_%s%s.json" % (time.strftime("%Y%m%d_%H%M%S"), LAUF_ENDUNG)))

def main():
    global EINS_GEGEN_EINS, ANHAENGEN, ANGLEICH_TICK      # 19.10. (1v1) - vor jeder Verwendung in main
    global MENSCH, MENSCH_GEGNER, UEBERNEHMEN, STECK
    arg = dict(a.split("=", 1) for a in sys.argv[1:])
    arg, aufstellung_daten = AF.anwenden(arg)     # B-176: Name einer Aufstellung statt langer Schalterliste
    STECK = AF.Steckplaetze((aufstellung_daten or {}).get("versionen"))     # passt eine Version nicht, faellt es hier auf, vor dem Start
    MENSCH = arg.get("mensch", "nein") == "ja"
    UEBERNEHMEN = arg.get("uebernehmen", "nein") == "ja"
    MENSCH_GEGNER = arg.get("mensch_gegner", "nein") == "ja" or UEBERNEHMEN
    EINS_GEGEN_EINS = arg.get("eins_gegen_eins", "nein") == "ja"
    ANHAENGEN = arg.get("anhaengen", "nein") == "ja"
    ANGLEICH_TICK = int(arg.get("angleich_tick", ANGLEICH_TICK))
    global FEHLERPROBE, PAUSEPROBE
    FEHLERPROBE = int(arg["fehlerprobe"]) if arg.get("fehlerprobe") else None
    PAUSEPROBE = int(arg["pauseprobe"]) if arg.get("pauseprobe") else None
    if (EINS_GEGEN_EINS or ANHAENGEN) and not PARTNER:
        raise SystemExit("1v1 braucht SHC_PARTNER=ja (zwei Lenker teilen sich den Kanal)")
    if ANHAENGEN and SP == 1:
        raise SystemExit("anhaengen=ja ist fuer den Lenker von Spieler 2 (SHC_SPIELER=2)")
    import selfaware.telemetry.kennung as kennung                    # Daniel 20:46: sofort sehen, welcher Code-Stand diese Partie spielt
    schreib(kennung.zeile())
    # Daniel 17.10.: der Laptop musste den Startbefehl von 1017a-g raten (Karte, Gegner, Schalter) - jede Partie nennt ihn
    import subprocess
    schreib("START-BEFEHL Instanz %d: %s" % (INSTANZ, subprocess.list2cmdline(["uv", "run", "python", "-m", "selfaware.runtime.live.erstes_spiel"] + AF.startzeile(sys.argv[1:], arg, aufstellung_daten))))
    # Daniel 24.11.2026 20:11 "wichtig ist das solche leichen nicht mehr unerkannt im code bleiben": jede Partie nennt zu Beginn,
    # welche Module mit diesen Schaltern nicht laufen und woran es liegt (baukasten/leichen.py) - die Lord-Wache stand so 5 Wochen still
    try:
        from selfaware.baukasten import leichen as LEICHEN
        schreib(LEICHEN.text(arg, arg.get("aufstellung", "")))
    except Exception as ex_leichen:  # die Pruefung haelt nie eine Partie auf
        schreib("LEICHEN-PRUEFUNG FEHLER %r" % (ex_leichen,))
    if aufstellung_daten:
        schreib("AUFSTELLUNG %s, Version %s: %s Module: %s" % (aufstellung_daten["name"], aufstellung_daten.get("version"), aufstellung_daten.get("beschreibung"), STECK))
    # Plan je Startstand (Daniel 05.10. 18:55: erst schauen, wo der Bergfried steht) - karten_holen.py + eroeffnung.py start=...
    # Karte frei waehlbar (Daniel 11.10. 23:05 "ja beides"): eine unbekannte Karte wird einmal in einem EIGENEN Gefecht
    # vermessen (karten_holen.vermessen), der Eroeffnungsplan je Karte gerechnet (eroeffnung.plane) - die Partie selbst
    # laeuft danach ohne Pausen. Ohne karte= bleibt alles wie bisher (Grumpy Neighbors, Plan M19).
    import selfaware.tools.experiments.karten_holen as KH
    karte = arg.get("karte", "Liga_Grumpy Neighbors")
    # Mehrere Gegner und feste Startplaetze (Daniel 12.10. 00:52 "spiel gegen zwei Nomaden auf der rechten Seite",
    # 00:53 "du musst theoretisch gegen 7 Nomaden gewinnen koennen"): gegner=N, startliste=0,1,7 (Platz je Spieler,
    # Platz = Burgnummer der Karte - 1). Die Vermessung laeuft mit derselben Aufstellung; ihr Kurzname traegt die Plaetze.
    global GEGNER_ZAHL
    GEGNER_ZAHL = int(arg.get("gegner", 1))
    # 00:59 (Daniel: "Nomade 2 wird nicht wirklich geladen"): die Startliste des Spiels ist PLATZ -> Spieler (Index 0 = wir),
    # nicht Spieler -> Platz - startliste=0,1,7 setzte Platz 2 auf einen Spieler 7, den es nicht gibt. plaetze=0,1,7 nimmt
    # je Spieler seinen Platz (Burgnummer der Karte - 1) und baut daraus die Liste des Spiels.
    plaetze = [int(z) for z in arg["plaetze"].split(",")] if "plaetze" in arg else None
    startliste = [int(z) for z in arg["startliste"].split(",")] if "startliste" in arg else None
    if plaetze:
        startliste = [246] * 8
        for spieler, platz in enumerate(plaetze):
            startliste[platz] = spieler
    kurz = KH.kurz_von(karte) + ("_pl" + "-".join(map(str, plaetze)) if plaetze else "_p" + "-".join(map(str, startliste)) if startliste else "")
    KH.GEFECHT_EXTRA = dict(gegner=GEGNER_ZAHL, **({"startliste": (startliste + [246] * 8)[:8]} if startliste else {}))
    if GEGNER_ZAHL > 1 and arg.get("verbuendet", "ja") == "ja":
        KH.GEFECHT_EXTRA["teams"] = [1] * GEGNER_ZAHL     # alle Gegner in einer Mannschaft gegen uns (Mannschaft 0)
    if EINS_GEGEN_EINS or ANHAENGEN:
        # 19.10. (1v1): eigene Kurznamen - beide Plaetze werden in einem Gefecht mit zwei Menschen live vermessen
        kurz += "_1v1"
    if EINS_GEGEN_EINS:
        gegen = KH.kurz_von(karte) + "_pl" + "-".join(map(str, list(reversed(plaetze or [])))) + "_1v1"
        if not all(os.path.exists(os.path.join(D, "start_%s.json" % k)) for k in (kurz, gegen)):
            schreib("1v1: vermesse beide Plaetze in einem eigenen Gefecht mit zwei Menschen (%s, %s)" % (kurz, gegen))
            KH.eins_gegen_eins_vorbereiten(karte, (startliste + [246] * 8)[:8], [(1, kurz), (2, gegen)])
    if ANHAENGEN:
        # 19.10. (1v1): Spieler 2 wartet, bis der Lenker von Spieler 1 die Plaetze vermessen, das Gefecht gestartet und
        # pausiert hat; fehlt die Vermessung trotzdem, vermisst er seinen Platz selbst live
        schreib("1v1: Spieler %d wartet auf das Startsignal zur Vermessung (%s)" % (SP, BARRIERE_START))
        t0_ = time.time()
        while not signal_da(BARRIERE_START):
            if time.time() - t0_ > 900:
                raise SystemExit("1v1: kein Startsignal nach 15 Minuten")
            time.sleep(0.5)
        if not os.path.exists(os.path.join(D, "start_%s.json" % kurz)):
            schreib("1v1: vermesse den Platz von Spieler %d live -> start_%s.json" % (SP, kurz))
            KH.vermessen_live(kurz, SP)
    if UEBERNEHMEN:
        # Daniel 15.11.2026 21:49 "es muss sofort samurai uebernehmen": die KI unseres Platzes SOFORT aus - vorher erst nach Lord-Suche
        # und Vermessung (Partie 15.11. 21:50: bei Takt 438). shc losspielen laesst das Spiel erst nach dieser Meldung laufen.
        uebernehmen_start()
        # 19.10. 20:05: Karte und Platz kommen aus der Lobby des Menschen - Kurzname aus dem Ort unseres Lords, den Platz in
        # der laufenden Partie vermessen (wie Spieler 2 im 1v1; die KI-Burg steht anders als die eines Menschen, L-Fund 19.10.)
        # 20:35 (Lobby-Test: Umschaltung bei Tick 38, der Lord von Spieler 2 stand erst spaeter - er kommt mit dem Bergfried):
        # auf den eigenen Lord warten statt aufzugeben
        eig_l = []
        ende_l = time.time() + 180
        while not eig_l and time.time() < ende_l:
            eig_l = [(x, y) for sp_, x, y in lords() if sp_ == SP]
            if not eig_l:
                time.sleep(1.0)
        if not eig_l:
            raise SystemExit("UEBERNEHMEN: kein Lord von Spieler %d nach 180 s" % SP)
        schreib("UEBERNEHMEN: Lord von Spieler %d bei %s (Tick %s)" % (SP, eig_l[0], tick()))
        # 20:45: Name nach dem BERGFRIED, nicht nach dem Lord (der laeuft - ein Neustart rechnete sonst mitten in der Partie
        # einen neuen Plan: "keine 4 Apfelplantagen"); kurz= erlaubt, einen vorhandenen Plan ausdruecklich zu nehmen
        try:
            anker = KH.bergfriede()[SP]["anker"]
        except Exception:
            anker = eig_l[0]
        kurz, karte = arg.get("kurz") or "Lobby_sp%d_bf_%d_%d" % (SP, anker[0], anker[1]), "Lobby"
        if not os.path.exists(os.path.join(D, "start_%s.json" % kurz)):
            schreib("UEBERNEHMEN: vermesse den Platz von Spieler %d live -> start_%s.json" % (SP, kurz))
            KH.vermessen_live(kurz, SP)
    if not os.path.exists(os.path.join(D, "start_%s.json" % kurz)):
        schreib("KARTE %s unbekannt - einmalige Vermessung in eigenem Gefecht (vor der Partie)" % karte)
        KH.vermessen("gefecht:" + karte, kurz)
    # B-124: lager_max (Lager hoechstens so viele Felder vom Bergfried-Eingang) ist ein Knopf; andere Werte als 45 bekommen
    # eine eigene Plandatei, damit kein alter Plan mit anderem Lager gelesen wird
    lager_max = int(arg.get("lager_max", 45))
    datei = os.path.join(D, arg.get("plan", "eroeffnung_plan_%s%s.json" % (kurz, "" if lager_max == 45 else "_lm%d" % lager_max)))
    selbst = arg.get("eroeffnung", "fest" if arg.get("v14", "nein") == "ja" else "selbst") == "selbst"
    if not os.path.exists(datei):
        import selfaware.macro.eroeffnung as eroeffnung
        # 19.10. 21:08 (Daniel: "die Selfaware soll es berechnen, egal welche Map, egal welche Position, und auf andere Nahrung
        # umschalten je nachdem, was es gibt - Brot und/oder Jagd und/oder Apfel"). Anlass: Lobby, Spieler 2 bei (188,326) -
        # dort passen nur 2 Apfelplantagen, die Mindestzahl 4 hat SamurAI in der Eroeffnung beendet. Mit eroeffnung=selbst
        # plant die Eroeffnung nur Holz, Huetten, Stein (A=0); die Nahrung (Jaeger x Brotketten x Aepfel, auch ganz ohne
        # Aepfel) waehlt allein nahrungswahl.py weiter unten
        p_neu = eroeffnung.plane(K=14, A=0 if selbst else 6, start=kurz, lager_max=lager_max)      # K wie der M19-Plan (14 Holzfaeller)
        if "fehler" in p_neu and "Apfelplantagen" in str(p_neu["fehler"]):
            # 19.10. (1v1, Green Haven Platz 3: "keine 6 Apfelplantagen") - mit 4 Plantagen statt Abbruch
            schreib("Eroeffnungsplan %s: %s - neu mit 4 Apfelplantagen" % (kurz, p_neu["fehler"]))
            p_neu = eroeffnung.plane(K=14, A=4, start=kurz, lager_max=lager_max)
        if "fehler" in p_neu:
            raise SystemExit("EROEFFNUNGSPLAN %s: %s" % (kurz, p_neu["fehler"]))
        p_neu["karte"] = karte
        json.dump(p_neu, open(datei, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        schreib("Eroeffnungsplan fuer %s gerechnet: %s" % (karte, os.path.basename(datei)))
    plan = json.load(open(datei, encoding="utf-8")); plan["_datei"] = datei
    plan["karte"] = karte
    if kurz != "M19":
        # V14 und der Produktionsweg haben feste Grumpy-Plaetze (Steinbrueche, Lagerumzug, Joche, Hoefe, Gerberei) -
        # bis sie aus der Karte gerechnet werden (Stufe 3), auf anderen Karten klar abbrechen statt still falsch spielen
        if arg.get("v14", "nein") == "ja" or arg.get("weg") == "produktion":
            raise SystemExit("KARTE %s: v14=ja / weg=produktion haben feste Plaetze fuer Grumpy Neighbors - noch nicht aus "
                             "der Karte gerechnet (Stufe 3). Mit v14=nein und weg=bilanz/kauf starten." % karte)
    global BASIS, BERGFRIED
    BASIS = plan.get("spielstand", BASIS)
    BERGFRIED = tuple(plan.get("bergfried_eingang", BERGFRIED))
    import selfaware.micro.tasks.waechter as waechter
    waechter.BERGFRIED_EINGANG = BERGFRIED
    global LEERE_KI, V14
    LEERE_KI = arg.get("leere_ki", "nein") == "ja"
    global HF_VORAB, STEIN_ZUERST, HF_MAX, JE_ARBEITER, UMZUG, EXPERIMENT, HUETTEN_JE_BAUM, HOLZ_KAUFEN
    HUETTEN_JE_BAUM = int(arg["holzfaeller_je_baum"]) if arg.get("holzfaeller_je_baum") else None
    HOLZ_KAUFEN = arg.get("holz_kaufen", "nein") == "ja"
    global HOLZ_SPAM, STEIN_MAX, JOCH_NACH_STEIN, STEIN_PARALLEL, HUETTEN_VORAUS, VOLLBESCHAEFTIGUNG
    VOLLBESCHAEFTIGUNG = arg.get("vollbeschaeftigung", "nein") == "ja"
    global ENTSCHEIDER, ZIEL_TICK, B_VERSATZ, STEUER_RUNTER, STEUER_ENDE, BEV_ZIEL, KASSE, KASSE_GRENZE, PENNER, KASSE_STUFE, SCHUB, AUFLOESEN, EINZELKAUF, ABRISS
    BEV_ZIEL = int(arg.get("bevoelkerung_ziel", 0))
    KASSE = arg.get("kasse", "nein")
    KASSE_GRENZE = int(arg.get("kasse_grenze", 50))
    PENNER = int(arg.get("penner", 20))
    KASSE_STUFE = int(arg.get("kasse_stufe", 11))
    SCHUB = False if arg.get("schub", "nein") == "nein" else arg["schub"]    # "ja" = ein Schub, "immer" = einer nach dem anderen
    global LORD_FEUER
    global HAUSHALT_RAND, WACHSTUM_BODEN, GUTE_DINGE, RATIONEN, REGEL50, NAHRUNG_AUSBAU, STOPP_TOTE, PRODUKTION, PRODUKTION_FENSTER, BIER
    global STUFEN, ZWISCHENZIEL, STUFE2_BELIEBT, ANGRIFF_AB, LIGA_GEFECHT, GEGNER_ERWARTET
    GEGNER_ERWARTET = arg.get("gegner_erwartet", "")
    global ZUSCHAU_TEMPO, KERNWEG, RAID_KERN, SCHNELLE_STEUERUNG, LORD_SOFORT, HEER_UEBERSCHUSS, ROHSTOFFE_ALLE
    SCHNELLE_STEUERUNG = arg.get("schnelle_steuerung", "ja") == "ja"
    ZUSCHAU_TEMPO = int(arg.get("zuschau_tempo", 0))
    KERNWEG = arg.get("kernweg", "nein") == "ja"
    RAID_KERN = arg.get("raid_kern", "ja") == "ja"
    LORD_SOFORT = arg.get("lord_sofort", "ja") == "ja"
    ROHSTOFFE_ALLE = arg.get("rohstoffe", "ja") == "ja"
    HEER_UEBERSCHUSS = arg.get("heer_ueberschuss", "ja") == "ja"
    # B-182 (Daniel 10.11. 23:16 "unsere ki soll maximal 20 einheiten haben insgesamt"): einheiten_max=N - hoechstens N eigene
    # Kaempfer (ohne Lord), gezaehlt aus dem Kern; jeder Werbebefehl darueber geht nicht ans Spiel (game/ucp/laden.befehl)
    if int(arg.get("einheiten_max", 0)) > 0:
        from selfaware.baukasten.obergrenze import Obergrenze
        from selfaware.game.kern_leitung import Leitung
        from selfaware.game.ucp import laden as _laden_og
        from selfaware.game.ucp.befehl import SPIEL as _SPIEL_OG
        try:
            _kern_og = Leitung(_SPIEL_OG)
        except Exception as ex_og:
            raise SystemExit("einheiten_max braucht den Kern, er ist nicht bereit: %r" % (ex_og,))
        _laden_og.OBERGRENZE = Obergrenze(int(arg["einheiten_max"]), _kern_og, SP)
        schreib("OBERGRENZE: hoechstens %d eigene Kaempfer (ohne Lord), gezaehlt aus dem Kern" % _laden_og.OBERGRENZE.grenze)
    global NOTWERBUNG, KORNRING, GRUBEN
    KORNRING = arg.get("kornring", "ja") == "ja"
    GRUBEN = arg.get("gruben", "ja") == "ja"
    global GRABEN, FALLEN, ENDSPURT, RAIDS, NEUBAU_SICHER
    GRABEN = arg.get("graben", "ja") == "ja"
    FALLEN = arg.get("fallen", "ja") == "ja"
    ENDSPURT = arg.get("endspurt", "ja") == "ja"
    RAIDS = arg.get("raids", "ja") == "ja"
    NEUBAU_SICHER = arg.get("neubau_sicher", "ja") == "ja"
    NOTWERBUNG = arg.get("notwerbung", "nein") == "ja"
    STUFE2_BELIEBT = arg.get("stufe2_beliebt", "halten")
    ANGRIFF_AB = int(arg.get("angriff_ab", 0))
    LIGA_GEFECHT = dict(LIGA_GEFECHT, ki=int(arg.get("gegner_ki", LIGA_GEFECHT["ki"])), karte=karte, **KH.GEFECHT_EXTRA)   # 7 = Sultan-Platz (Nomade, Instanz 4)
    STUFEN =sorted(int(z) for z in str(arg.get("streitkolben", "0")).split(",") if z.strip() and int(z) > 0)
    ZWISCHENZIEL = len(STUFEN) > 1
    NAHRUNG_AUSBAU = arg.get("nahrung_ausbau", "nein")    # "ja" = immer, "kasse" = erst ab Kasse-Start, "nein"
    HAUSHALT_RAND = int(arg.get("haushalt_rand", HAUSHALT_RAND))
    WACHSTUM_BODEN = int(arg.get("wachstum_boden", WACHSTUM_BODEN))
    GUTE_DINGE = int(arg.get("gute_dinge", GUTE_DINGE))
    RATIONEN = arg.get("rationen", RATIONEN)
    REGEL50 = arg.get("regel50", "nein") == "ja"
    STOPP_TOTE = int(arg.get("stopp_tote", 0))
    LORD_FEUER = arg.get("lord_feuer", "nein") == "ja"     # 19.10. Feuer-Flucht des Lords (19:10 Standard aus, siehe oben)
    PRODUKTION = arg.get("produktion", "nein") == "ja"
    BIER = arg.get("bier", "nein") == "ja"
    PRODUKTION_FENSTER = int(arg.get("produktion_fenster", PRODUKTION_FENSTER))
    AUFLOESEN = arg.get("aufloesen", "nein")   # "ja" = nach Bedarf als Arbeiter, "ende" = als Rekruten im Endspiel
    EINZELKAUF = arg.get("einzelkauf", "nein") == "ja"
    ABRISS = arg.get("abriss", "ja") == "ja"
    STEUER_RUNTER = int(arg.get("steuer_runter", 95))
    STEUER_ENDE = arg.get("steuer_ende", "nein")
    B_VERSATZ = None if arg.get("b_versatz", "reif") == "reif" else int(arg["b_versatz"])
    ENTSCHEIDER = arg.get("entscheider", "regeln")
    # B-123 (19.10.): ziel_tick=offen - gegen einen Menschen ist das Ende unbekannt. Vorher stand dort 900000; das war zugleich
    # der Rechenhorizont des Kausalmodells (jede Apfelplantage "wert" Tausende, Partie 20261019_2240). Offen: Kausalmodell mit
    # mitlaufendem Fenster (jetzt + kausal_horizont); alles andere (Planer, Produktion) rechnet wie bisher mit bis_tick
    global OFFENES_ENDE, KAUSAL_SPAREN
    global STEIN_FRUEH, DECKUNG_SOLL, HEER_ANTEIL
    HEER_ANTEIL = float(arg.get("heer_anteil", HEER_ANTEIL))
    DECKUNG_SOLL = int(arg.get("deckung_soll", DECKUNG_SOLL))
    global SKLAVEN_SOLL, REITER_SOLL
    SKLAVEN_SOLL = int(arg["sklaven_soll"]) if "sklaven_soll" in arg else None
    REITER_SOLL = int(arg["reiter_soll"]) if "reiter_soll" in arg else None
    global VORSTOSS, VORSTOSS_BIS, AUSWEICHEN, BESTELLUNG, RAID_REIHENFOLGE, OHNE_ANGRIFF
    BESTELLUNG = Bestellung(arg.get("bestellung", "alle"))
    RAID_REIHENFOLGE = RB.reihenfolge_lesen(arg.get("raid_reihenfolge", ",".join(RB.REIHENFOLGE)))
    OHNE_ANGRIFF = arg.get("ohne_angriff", "nein") == "ja"
    if OHNE_ANGRIFF and (STUFEN or BESTELLUNG.darf("angriff")):
        raise SystemExit("ohne_angriff=ja braucht streitkolben=0 und eine Bestellung ohne angriff")
    schreib("BESTELLUNG: %s" % BESTELLUNG)
    VORSTOSS = arg.get("vorstoss", "nein") == "ja"
    AUSWEICHEN = arg.get("ausweichen", "nein") == "ja"
    VORSTOSS_BIS = int(arg.get("vorstoss_bis", VORSTOSS_BIS))
    STEIN_FRUEH = int(arg.get("steinbrueche_frueh", STEIN_FRUEH))
    KAUSAL_SPAREN = arg.get("kausal_sparen", "ja") == "ja"
    OFFENES_ENDE = arg.get("ziel_tick") == "offen"
    ZIEL_TICK = int(arg.get("bis_tick", 900000)) if OFFENES_ENDE else int(arg.get("ziel_tick", 9400))
    global KAUSAL_HORIZONT
    KAUSAL_HORIZONT = int(arg.get("kausal_horizont", KAUSAL_HORIZONT))
    HOLZ_SPAM = int(arg.get("holz_spam", 0))
    STEIN_MAX = arg.get("stein_max", "nein") == "ja"
    JOCH_NACH_STEIN = arg.get("joch_nach_stein", "nein") == "ja"
    STEIN_PARALLEL = arg.get("stein_parallel", "nein") == "ja"
    HUETTEN_VORAUS = arg.get("huetten_voraus", "nein") == "ja"
    UMZUG = arg.get("umzug", "nachb")
    EXPERIMENT = arg.get("experiment", "nein") == "ja"
    if arg.get("holzfaeller_vorab"):
        HF_VORAB = int(arg["holzfaeller_vorab"])
    if arg.get("holzfaeller_max"):
        HF_MAX = int(arg["holzfaeller_max"])
    JE_ARBEITER = arg.get("je_arbeiter", "nein") == "ja"
    STEIN_ZUERST = arg.get("steinbruch_zuerst", "nein") == "ja"
    if arg.get("v14", "nein") == "ja":
        V14 = V14_PLAN
        plan["lager"], plan["lager_mitte"] = list(V14_PLAN["lager"]), [V14_PLAN["lager"][0] + 2, V14_PLAN["lager"][1] + 2]
    # Nahrungswahl (Daniel 23:05 "ja beides": die KI rechnet selbst, was auf der Karte knapp ist; 22:53 Brot je Boden/Lager-
    # Naehe): Plantagen, Kornspeicher und Brotkette aus nahrungswahl.py. Mit v14=ja bleibt der feste Plan (eroeffnung=fest)
    EROEFFNUNG = arg.get("eroeffnung", "fest" if arg.get("v14", "nein") == "ja" else "selbst")
    if EROEFFNUNG == "selbst":
        import selfaware.macro.nahrungswahl as nahrungswahl
        w_n = nahrungswahl.waehle(kurz, plan, bev_ziel=BEV_ZIEL or 90,
                                  ration=RATIONEN if RATIONEN in nahrungswahl.VERBRAUCH else "doppelt",
                                  horizont=int(arg.get("bis_tick", 16000)))
        # 19.10. 21:08: IMMER uebernehmen, auch ohne Aepfel - sonst blieben die Aepfel eines alten Plans neben Jaegern/Brot stehen
        plan["aepfel"], plan["kornspeicher"] = w_n["aepfel"], w_n["kornspeicher"]
        plan["brot"] = w_n["brot"]
        plan["jaeger"] = w_n["jaeger"]          # Daniel 23:20 "hybrid, z.B. Rehe": Jaeger an den gezaehlten Herden
        b_n = w_n["begruendung"]
        schreib("NAHRUNGSWAHL %s: %s | %s" % (kurz, b_n.get("entscheidung", b_n.get("fehler")),
                json.dumps({k: v for k, v in b_n.items() if k != "optionen"}, ensure_ascii=False)))
    try:
        if arg.get("start"):
            print("Tick", lade_stand(arg["start"], mit_bild=False))
            befehl({"eigenerPlatz": SP}, 0.8)
        elif arg.get("nur_phase2", "nein") != "ja":
            phase1(plan, int(arg.get("tempo", 40)), mit_posten=int(arg.get("assassinen", 0)) != 0)   # Daniel 22:52: jede Partie ab Tick 0
    except (Exception, SystemExit) as e:
        # 18.10. (1018a: Spieler 1 stuerzte in der Eroeffnung bei Tick ~300 ab): im 1v1 nach dem gemeinsamen Start in Phase 2
        # weiterspielen - der Planer dort baut nach, was die Eroeffnung nicht mehr schaffte. Vor dem Start bleibt es ein Abbruch
        # 19.10. 20:39 (Lobby-Test: "ZEIT UM beim Warten auf: Soeldnerposten" beendete SamurAI - SystemExit, kein Exception):
        # in der Uebernahme auch dann weiter in Phase 2
        if not ((PARTNER or UEBERNEHMEN) and START_FERTIG) or (isinstance(e, SystemExit) and not UEBERNEHMEN):
            raise
        import traceback
        traceback.print_exc()
        schreib("FEHLER in Phase 1 bei Tick %s: %r - 1v1: weiter mit Phase 2" % (tick(), e))
    try:
        phase2(plan, int(arg.get("minuten", 10)), int(arg.get("tempo", 40)), arg.get("waechter", "nein") == "ja",
               int(arg["bis_tick"]) if arg.get("bis_tick") else None, int(arg.get("assassinen", 0)), arg.get("trainingsstand"),
               int(arg.get("trainingsstand_ab", 40)), int(arg["gold_ziel"]) if arg.get("gold_ziel") else None,
               STUFEN[0] if STUFEN else 0, arg.get("weg", "kauf"))
    except BaseException as e:
        # JEDER Abbruch haelt das Spiel an (06.10. 23:04, Daniel "Abbrechen funktioniert nicht": E3 stuerzte bei Tick 353 mit
        # einem AttributeError ab - gefangen wurde nur RuntimeError, das Spiel lief ohne Lenker bis 5.420 weiter)
        import traceback
        import selfaware.game.ucp.befehl as befehlskanal
        befehlskanal.STRENG = False
        # 18.10. (1v1): der Partner spielt weiter - anhalten nur, wenn er schon aufgehoert hat
        halt = (not PARTNER or ENDE.anhalten_erlaubt()) and not (UEBERNEHMEN or MENSCH_GEGNER)
        if PARTNER:
            ENDE.melde("absturz", repr(e)[:300])
        if halt:
            try:
                befehl({"pause": True}, 0.8)
            except Exception:
                pass
        traceback.print_exc()
        print("ABBRUCH - Spiel angehalten -" if halt else "ABBRUCH - Spiel laeuft fuer den anderen Lenker weiter -", repr(e),
              flush=True)
        sys.exit(1)

if __name__ == "__main__":
    import selfaware.game.ucp.befehl as befehlskanal
    befehlskanal.belege()
    try:
        main()
    except BaseException as e_haupt:
        # 18.10. (1v1): jeder Abbruch ausserhalb von Phase 2 (Start, Eroeffnung) hinterlegt eine Ende-Meldung - der andere Lenker
        # wartet sonst bis zu 15 Minuten an der Startschranke. Die erste Meldung gilt (Phase 2 hat ihre schon geschrieben)
        if PARTNER and not (isinstance(e_haupt, SystemExit) and e_haupt.code in (0, None)):
            ENDE.melde("absturz", repr(e_haupt)[:300])
        raise
    finally:
        befehlskanal.freigeben()
