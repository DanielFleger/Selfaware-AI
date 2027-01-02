# -*- coding: utf-8 -*-
"""Spielmechanik - EIN Werkzeug fuer alles, was ein Versuch braucht (Daniel 15.11.2026 21:11: "spielmechanik (schnellster
start/speichern laden/aufstellung, Testing/Creativemode Sandkasten etc.)").

Uebernommen aus dem alten Zweig (archiv/alt-main-20261104, werkzeug/shc.py, B-150; Daniel 21.10.2026 18:42 "idiotensicher und
instant ... ich kann nicht jedes Mal von vorne anfangen") und auf den heutigen Stand gebracht:
  - start: tools/windows/spiel_starten.ps1 (rechter Bildschirm) und SOFORT ins Hauptmenue (Daniel 15.11. 20:42 "warum klickst du
    am anfang nicht zum menue?").
  - aufstellen: ueber die Lobby wie ein Mensch (Menue-Knoepfe, Mausposition), nie per Skript-Gefecht (Daniel 15.11., startsperre.py):
    Karte per Name, KIs, Teams am Runden Tisch, Schilder tauschen. Gemessen 15.11. 20:42-20:47 (Partie 36).
  - starten: nur mit Daniels Freigabe (data/research/partie_freigabe.json, prueft startsperre.py), haelt bei Takt 1.
  - In Lobby-Partien ist der Mensch KEIN Spieler: bespielbar heisst hier Ansicht 14 und gameOver 0 (der alte Weg verlangte
    zusaetzlich "wir auf Platz 1 als Mensch" - das gilt nur fuer Skript-Gefechte).
Jede Ausgabe beginnt mit "OK:" oder "FEHLER:"; Rueckgabewert 0 bzw. 1.

Aufruf:  uv run selfaware run shc <befehl> [schluessel=wert ...]     (Instanz ueber SHC_INSTANZ, Vorgabe team-liga)
  zustand                      was laeuft gerade (Ansicht, Takt, Pause, Spielende)
  pruefe                       alles auf einen Blick, ohne zu warten: laeuft das Spiel, hat es richtig geladen, haengt es,
                               Bruecke, Charakter, Auge, Starter, Befehlsdatei - je eine Zeile OK / FEHLER / --
  start                        Spiel starten (falls es nicht laeuft) und sofort ins Hauptmenue
  menue                        laufende oder beendete Partie -> Hauptmenue, angehalten
  beenden                      Spiel schliessen und die Befehlsdatei leeren; kommt zurueck, wenn der Prozess weg ist
  karten [teil=...]            Kartenliste der Lobby (englische Namen, z. B. Kykladen = Cyclades)
  aufstellen karte=Cyclades kis=8,16,16 [teams=0,1,1] [plaetze=oben_rechts,unten,unten] [art=1] [gold=3]
                               (teams und plaetze: je Spieler, der Mensch zuerst; ein Eintrag mehr als KIs = alle
                               Spieler, z. B. kis=16,16,2 teams=1,1,2,2 plaetze=s1,s7,s8,s2: der Mensch und die erste KI
                               links, die beiden anderen rechts)
                               art = Spielart 1 Normal, 2 (mittel), 3 Deathmatch; gold = Regler 1 (menschlicher Vorteil)
                               bis 5 (Computervorteil), 3 ausgeglichen. Gemessen 15.11. 21:38: 20 verschiedene in je 2,8-3,6 s
                               Lobby aufstellen: KIs in dieser Reihenfolge = Spieler 1, 2, 3 ...; teams gleiche Zahl = verbuendet
                               (0 = allein); plaetze je Spieler ein Wort (oben, unten, links, rechts, oben_rechts, ...) oder s1..s8
  starten                      Start-Knopf mit Daniels Freigabe, haelt bei Takt 1
  speichern name=...           laufende Partie speichern (hoechstens 32 Zeichen)
  laden name=...               Spielstand laden - IMMER ueber das Hauptmenue, haelt beim ersten Takt
  editor [groesse=4]           Sandbox: leere Karte im Landschaftseditor, Zeit laeuft, keine KI
  setze spieler= typ= x= y= [anzahl=1]     Einheiten setzen (nur Test: Spiel veraendern, FAIRNESS R2)
  spielende [n=5]              letzte Meldungen des Spielende-Melders
  partie karte=... kis=... [teams= plaetze= art= gold=] [aufstellung=lobby_wie_partie34]
                               aufstellen + mit Daniels Freigabe starten, haelt bei Takt 1 (ohne Freigabe: Lobby bleibt)
  losspielen [pruef_takt=410]  nach Daniels Ja: Lenker je SamurAI-Platz, bis Takt 410, Starttruppen zaehlen, weiter oder halt
Als Baustein: from selfaware.game.ucp import shc; shc.zustand()
"""

import os
import re
import subprocess
import sys
import time

from selfaware import workspace

ANSICHT, GAMEOVER, PAUSE, TICK = 0x01FE7D1C, 0x0117D500, 0x01FEA054, 0x0117CADC
IN_PARTIE, HAUPTMENUE, ENDBILD = 14, 41, 30
# Lobby (gemessen 15.11.2026 20:42-20:47, Partie 36; VillageStudio/doku/Partie-starten.md Schritt 2a/2b/3)
KARTEN_INDEX, KARTEN_NAME, NAME_LAENGE = (
    0x01126E28,
    0x11BFCF8,
    0x3E9,
)  # Eintrag n -> Namensnummer k; Name bei NAME + k*LAENGE
KARTEN_ZEILEN = 8  # sichtbare Zeilen der Kartentabelle (Rollstand n-7)
BELEGUNG, SCHILDER, RAND = (
    0x01A275D0,
    0x1FE9A5C,
    0xF98358,
)  # Schild -> Listenzeile (0xF6 leer); x,y je Schild; Rand
SPIELART, VORTEIL = (
    0x01A245A4,
    0x01A24A4C,
)  # GameSynchronyState 0x0191D768 +0x106E3C / +0x1072E4: 1 Normal .. 3 Deathmatch; Regler 1..5
TEAMS = 0x01A275B5  # Team-Byte je Spieler (Index = Spielernummer)
MAUS_X, MAUS_Y = 0xF2C9C0, 0xF2C9C4
TREFFER_DX, TREFFER_DY = 583, 19  # Trefferpunkt = Schild + Rand + (583, 19)
LEER = 0xF6
WOERTER = {"oben": (0, -1), "unten": (0, 1), "links": (-1, 0), "rechts": (1, 0)}


# Screen change: the game's own field for a change under way (GameCore 0x01FE7D10, logik.lua at "menue"). Measured in vanilla
# on 23.12.2026 (DD-Berichte/SAI/belege/2026-12-23_shc-befehle/messung_bildschirmwechsel.txt): at rest it reads -1; in the
# answer to the change command it reads 0 and the screen is still the old one; one answer later it reads -1 again and the
# screen is the new one.
SCREEN_CHANGE = (
    0x01FE7D14  # source: logik.lua "GameCore liegt bei 0x01FE7D10 ... +0x04 menuSwitchDelay"
)
NO_CHANGE = (
    0xFFFFFFFF  # source: measured 23.12.2026, the field reads -1 at rest (read without sign)
)


# The lobby and the editor by the game's own screen numbers, and the lobby's own marks for the map choice. Measured in
# vanilla on 23.12.2026: DD-Berichte/SAI/belege/2026-12-23_shc-befehle/messung_zeichen_menues.txt
LOBBY = 20  # source: measured 23.12.2026 (messung_zeichen_menues.txt), also 15.11.2026 21:29
LOBBY_FADES = 0x00B960DC  # source: OpenSHC DAT_00b960dc - InitSkirmishLobbyData sets it to -3, MenuView_LobbyMenu_DoEveryFrame to 0 when the lobby has faded in
EDITOR = 12  # source: the command {"menue": 12} names it; measured 23.12.2026 (same file)
MAP_SCROLL = (
    0x01A24A64  # source: game code 0x004410D0, measured 23.12.2026: scroll offset of the map list
)
MAP_ROW = (
    0x01A24A6C  # source: game code 0x004410D0, measured 23.12.2026: chosen row of the map list
)
MAP_READ = (
    0x00B960B0  # source: game code 0x004410D0, measured 23.12.2026: entry whose map the lobby read
)


# The game's own field for the dialog on screen. While it saves or loads, the game shows its progress box; when the
# file is written or the saved game stands, the field is back at "no dialog". Measured in vanilla on 23.12.2026:
# DD-Berichte/SAI/belege/2026-12-23_shc-befehle/messung_zeichen_speichern_laden.txt
MODAL = 0x01126604  # source: game code 0x004916C0 (currentModalDialog), measured 23.12.2026
MODAL_BUSY = 14  # source: measured 23.12.2026 (same file): the progress box while saving or loading


# The dialogs by the game's own numbers, and the number of maps in the list on screen.
MODAL_LOAD = 9  # source: measured 23.12.2026 (messung_zeichen_speichern_laden.txt): the load dialog
MODAL_SAVE = 10  # source: measured 23.12.2026 (same file): the save dialog
MODAL_QUESTION = 11  # source: measured 23.12.2026 (same file): the game asks "overwrite?"
MAP_COUNT = (
    0x01A24A68  # source: game code 0x00442C30 (a table click is dropped if scroll + row >= this)
)


class Fehler(RuntimeError):
    pass


def _kanal():
    from selfaware.game.ucp import befehl as B

    return B


_LAST_LOBBY_MAP = None


def senden(liste, warte=None, bis=None):
    """Befehlsliste (mit ids) in EINEM Aufruf schicken - im Menue kommen Knoepfe nur als Liste an (Partie-starten.md, gemessen
    15.11.). Gibt die neuen Modul-Logzeilen zurueck. Ohne Angabe gilt die eine Obergrenze des Kanals (befehl.sende); gibt ein
    Aufrufer selbst eine an (alte Messskripte), wird sie durchgereicht."""
    B = _kanal()
    without = [c for c in liste if "id" not in c]
    # one number for each command and one for the list, fetched together: fetching costs two files and a lock
    *numbers, packet = B.new_ids(len(without) + 1)
    for c, number in zip(without, numbers, strict=True):
        c["id"] = number
    if warte is None:
        return B.sende({"befehle": liste}, bis=bis, nummer=packet)
    return B.sende({"befehle": liste}, warte, bis=bis, nummer=packet)


def lesen(stellen, warte=None):
    """Mehrere Speicherstellen in EINEM Befehl lesen: stellen = [(adresse, worte)] -> {adresse: [int, ...]} (vorzeichenlos)."""
    z = senden(
        [{"peek": a, "worte": n} for a, n in stellen], warte, bis="PEEK 0x%08X" % stellen[-1][0]
    )
    aus = {}
    for zeile in z:
        m = re.search(r"PEEK 0x([0-9A-F]{8}): ([0-9A-F ]+)", zeile)
        if m:
            aus[int(m.group(1), 16)] = [int(w, 16) & 0xFFFFFFFF for w in m.group(2).split()]
    fehlt = [hex(a) for a, _ in stellen if a not in aus]
    if fehlt:
        raise Fehler("keine Antwort auf peek %s" % ", ".join(fehlt))
    return aus


def bytes_von(worte, n):
    return [b for w in worte for b in w.to_bytes(4, "little")][:n]


def text_von(worte):
    return b"".join(w.to_bytes(4, "little") for w in worte).split(b"\0")[0].decode("latin-1")


# ---------------------------------------------------------------- reine Rechnungen (ohne Spiel pruefbar)


def karten_eintrag(namen, teil):
    """Eintrag einer Karte nach einem Namensteil (ohne Gross/klein). Gibt (n, rollstand, zeile). Mehrdeutig oder fehlend -> Fehler."""
    t = teil.lower()
    treffer = [i for i, nm in enumerate(namen) if t == nm.lower()] or [
        i for i, nm in enumerate(namen) if t in nm.lower()
    ]
    if not treffer:
        raise Fehler(
            "Karte '%s' steht nicht in der Lobby-Liste (%d Karten; Namen sind englisch, z. B. Kykladen = Cyclades)"
            % (teil, len(namen))
        )
    if len(treffer) > 1:
        raise Fehler("Karte '%s' ist mehrdeutig: %s" % (teil, ", ".join(namen[i] for i in treffer)))
    n = treffer[0]
    roll = max(0, n - (KARTEN_ZEILEN - 1))
    return n, roll, n - roll


def schilder_nach_woertern(schilder, woerter):
    """schilder = {schild: (x, y)} (benutzte Schilder der Karte), woerter = je Spieler ein Wort ("oben_rechts", "unten", "s3").
    Gibt je Spieler das Schild - der Reihe nach das noch freie Schild, das am weitesten in Wortrichtung liegt."""
    frei = dict(schilder)
    aus = []
    for w in woerter:
        w = w.strip().lower()
        if re.fullmatch(r"s\d", w):
            s = int(w[1:])
            if s not in frei:
                raise Fehler(
                    "Schild %s gibt es nicht oder ist schon vergeben (frei: %s)" % (w, sorted(frei))
                )
        else:
            teile = [p for p in re.split(r"[_\s-]+", w) if p]
            if not teile or any(p not in WOERTER for p in teile):
                raise Fehler(
                    "Platz '%s' unbekannt - erlaubt: %s oder s1..s8" % (w, ", ".join(WOERTER))
                )
            rx = sum(WOERTER[p][0] for p in teile)
            ry = sum(WOERTER[p][1] for p in teile)
            s = max(frei, key=lambda k: (rx * frei[k][0] + ry * frei[k][1], -k))
        aus.append(s)
        del frei[s]
    return aus


def tauschzuege(belegung, ziel):
    """belegung = {schild: zeile} (aktuelle Lobby), ziel = {zeile: schild}. Ein Zug (von, nach) zieht das Schild der Zeile auf das
    Zielschild; steht dort jemand, tauschen beide (gemessen 15.11. 20:46: Kriegsfuerst auf das besetzte Schild 2 -> SamurAI kam auf
    Schild 4; auf ein leeres Schild = verschieben). Gibt die Zuege und die Belegung danach."""
    b = dict(belegung)
    zuege = []
    for zeile, nach in ziel.items():
        von = next((s for s, z in b.items() if z == zeile), None)
        if von is None:
            raise Fehler("Zeile %d steht auf keinem Schild (Belegung %s)" % (zeile, b))
        if von == nach:
            continue
        anderer = b.get(nach)
        b[nach] = zeile
        if anderer is None:
            del b[von]
        else:
            b[von] = anderer
        zuege.append((von, nach))
    return zuege, b


def trefferpunkt(xy, rand):
    return xy[0] + rand[0] + TREFFER_DX, xy[1] + rand[1] + TREFFER_DY


def team_klicks(teams):
    """teams je Spieler (Liste, Spieler 1 zuerst; gleiche Zahl > 0 = verbuendet). Runder Tisch: Sitz i waehlen, Sitz j dazusetzen
    (Ghidra MenuItemActionHandler_Roundtable_Main 0x004AEA50; gemessen 15.11.: Sitze 2 und 3 -> Team-Bytes 00 01 01).
    Sitz = Spielernummer ist nur fuer diesen einen Fall gemessen - aufstellen liest die Team-Bytes danach nach."""
    klicks = []
    for t in sorted({t for t in teams if t > 0}):
        mit = [i + 1 for i, x in enumerate(teams) if x == t]
        if len(mit) >= 2:
            klicks += [mit[0], mit[1]]  # beide ohne Team -> sie bekommen eine neue Teamnummer
        for j in mit[2:]:
            # der Neue zuerst, dann ein Mitglied, das schon ein Team hat (andersherum zog der Klick Spieler mit[0] in ein
            # NEUES Team - gemessen 15.11. 21:36, Lauf 7 und 17 von lobby20: soll 1,2,2,2, Team-Bytes 0,0,1,1)
            klicks += [j, mit[0]]
    return klicks


# ---------------------------------------------------------------- Spiel


def state_of(w):
    """The dict of zustand() from one answer of the game (words read at ANSICHT, GAMEOVER, PAUSE, TICK and, if read, MODAL).
    "dialog" is the dialog on screen (0 = none): while one is open the game counts no ticks although its pause field may
    read 0 (game code 0x0046BD20, isGameHaltingMenuOpen)."""
    a, g, p, t = w[ANSICHT][0], w[GAMEOVER][0], w[PAUSE][0], w[TICK][0]
    if a == IN_PARTIE:
        text = (
            "Partie VORBEI (gameOver 1)" if g else "Partie laeuft" + (" (angehalten)" if p else "")
        )
    else:
        text = {HAUPTMENUE: "Hauptmenue", ENDBILD: "Endbildschirm (Partie vorbei)"}.get(
            a, "Ansicht %d" % a
        )
    return {
        "antwortet": True,
        "ansicht": a,
        "text": text,
        "gameover": g,
        "pause": p,
        "tick": t,
        "dialog": w.get(MODAL, [0])[0],
    }


def zustand():
    """dict: antwortet, ansicht, text, gameover, pause, tick, dialog."""
    try:
        w = lesen([(ANSICHT, 1), (GAMEOVER, 1), (PAUSE, 1), (TICK, 1), (MODAL, 1)])
    except Exception as e:  # Kanal antwortet nicht: Spiel aus oder Modul nicht aktiv
        return {"antwortet": False, "text": "Spiel antwortet nicht (%s)" % str(e)[:80]}
    return state_of(w)


# The bridge's own lines for a failure of its code. UCP writes them as WARN, not as ERR.
# source: read on 23.12.2026 in the vanilla bridge's init.lua - its log calls for: syntax error in logik.lua, logik.lua
# failed while loading, logik.lua failed in its tick function, logik.lua not loaded, menu hook not set
BRIDGE_TROUBLE = (
    "logik.lua hat einen Syntaxfehler",
    "logik.lua lief auf einen Fehler",
    "logik.lua everyTick:",
    "logik.lua ist nicht geladen",
    "konnte NICHT gesetzt werden",
)
# The bridge logs a failure of the eye only when it loads it. An error while the eye runs is swallowed (pcall(eyeTick)
# in logik.lua, read 23.12.2026): the sign for a running eye is its file, never the log.
EYE_TROUBLE = "eye.lua: "


def instance_name():
    """The name of the instance this call works on (SHC_INSTANZ, else the list's default)."""
    from selfaware.game.ucp import instanzen

    return instanzen.eintrag()["name"]


def starter_lock_name(instance=None):
    """The name of the Windows lock SamurAI's starter (ai/run.py) holds for an instance, so that only one runs - for
    the instance this call works on, or for the one named."""
    return "SamurAI-" + (instance or instance_name())


def share_channel():
    """Take the command channel as a partner and return it. Every caller that sends beside another sender does this -
    the tool itself for each word, and SamurAI's starter. Measured 15.11. and again 23.12.2026: a sender that is no
    partner gets "KANAL BELEGT" while another process has noted itself; partners are sorted by the lock per command."""
    channel = _kanal()
    channel.PARTNER = True
    channel.belege()
    return channel


def read_text(path):
    """A file's text, or "" when it is not there."""
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return ""


def first_stamp(log):
    """The moment of a UCP log's first dated line (seconds since 1970), or None: when that start began to write."""
    m = re.search(r"^(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)\.(\d{3})", log, re.M)
    if not m:
        return None
    return time.mktime(time.strptime(m.group(1), "%Y-%m-%d %H:%M:%S")) + int(m.group(2)) / 1000


def health():
    """Daniel 23.12.2026: "ob die ki richtig läd, ob das spiel richtig läd ob es an ist ob es hängt" - one look at
    everything. One line per question: OK, FEHLER, or -- for what does not apply right now (the game is off, no match
    runs). Any FEHLER makes the whole answer an error. Every line says what was looked at.

    It changes nothing in the game. Its questions to the bridge go through the command channel like every command: they
    stand in the command file afterwards (which is therefore read first).
    It waits for nothing - with one exception it cannot avoid: a bridge that the log calls active and that stays silent
    costs the channel's own cap for one question. The bridge is asked once (twice in a match or the editor, for the
    eye), and not at all when the game's window is not in order or the log shows a failure of the bridge.

    Where the answers come from: the process list and the windows of the game (Windows itself says whether a window
    reacts), UCP's two logs, Windows' own crash reports for a game that is off, the files next to the bridge, and the
    starter's lock."""
    import json

    check = _start_check()
    name = instance_name()
    folder = game_folder()
    base = os.path.normcase(os.path.normpath(folder))
    bridge = os.path.join(folder, "ucp", "villagestudio")
    rows = []

    def row(verdict, question, finding):
        rows.append("%-6s %-16s %s" % (verdict, question, finding))

    pid = game_process_id(check)
    started = check.process_started(pid) if pid else None
    command = read_text(_kanal().BEFEHL).strip()  # before any question of this look overwrites it
    logs = {log_name: read_text(os.path.join(folder, log_name)) for log_name in check.LOGS}
    stamp = first_stamp(logs.get("ucp3.log", ""))
    # a log that began before the running process did is the previous start's: this game has not written its own yet
    old_log = bool(pid and started and stamp and stamp < started)
    if old_log:
        logs = {}
    log = logs.get("ucp3.log", "")
    errors = {}  # a line stands in both logs: counted once, by what it says
    for log_name, text in logs.items():
        for line in text.splitlines():
            if check.is_error(line):
                errors.setdefault(
                    line.split("|", 1)[-1].strip(), "%s: %s" % (log_name, line.strip()[-160:])
                )
    errors = list(errors.values())
    lines = log.splitlines()
    warnings = [x.strip()[-160:] for x in lines if "WARN|" in x]
    bridge_trouble = [x.strip()[-160:] for x in lines if any(t in x for t in BRIDGE_TROUBLE)]
    eye_trouble = [x.strip()[-160:] for x in lines if EYE_TROUBLE in x and "WARN|" in x]
    extensions = re.findall(r"enabling extension: (\S+) version: (\S+)", log)
    names = [extension for extension, _ in extensions]
    last = "" if pid else " (Protokoll des letzten Starts)"
    not_yet = "dieses Spiel hat sein Protokoll noch nicht geschrieben (im Ordner liegt noch das des vorigen Starts)"

    # is it on
    reacts = False
    if not pid:
        row("--", "Ist es an", "nein, das Spiel laeuft nicht (starten: shc start)")
    else:
        own, other = check.game_windows(pid)
        if other:
            row(
                "FEHLER",
                "Ist es an",
                "Prozess %d laeuft, und ein weiteres Fenster ist offen: %s (ein Fehlerfenster von Windows nennt nur den Programmnamen, nicht die Installation)"
                % (pid, "; ".join(other)),
            )
        elif not own:
            row("FEHLER", "Ist es an", "Prozess %d laeuft, zeigt aber noch kein Fenster" % pid)
        elif any(hung for _, hung in own):
            row(
                "FEHLER",
                "Ist es an",
                "Prozess %d laeuft, aber Windows meldet: sein Fenster reagiert nicht" % pid,
            )
        else:
            reacts = True
            row("OK", "Ist es an", "ja, Prozess %d, sein Fenster reagiert" % pid)

    # did it load right
    crashes = check.crashes_since(base, stamp) if stamp and not pid else []
    warned = ""
    if warnings:
        warned = "; %d Warnzeilen (WARN), die letzte: %s" % (len(warnings), warnings[-1])
    if old_log:
        row("--", "Richtig geladen", not_yet)
    elif crashes:
        row(
            "FEHLER",
            "Richtig geladen",
            "der letzte Start endete mit einem Absturz: %s (Windows-Bericht vom %s)"
            % (crashes[0][1], time.strftime("%d.%m.%Y %H:%M:%S", time.localtime(crashes[0][0]))),
        )
    elif errors:
        row(
            "FEHLER",
            "Richtig geladen",
            "%d Fehlerzeilen%s, die letzte: %s" % (len(errors), last, errors[-1]),
        )
    elif not log:
        row("--", "Richtig geladen", "kein ucp3.log im Spielordner")
    else:
        row(
            "OK" if pid else "--",
            "Richtig geladen",
            "keine Fehlerzeile (ERR, FATL) in %s%s; %d Erweiterungen eingeschaltet%s%s"
            % (
                " und ".join(check.LOGS),
                last,
                len(extensions),
                "" if pid else "; kein Absturzbericht von Windows seit diesem Start",
                warned,
            ),
        )

    # the bridge: its own lines in the log, and one question to it
    z = None
    enabled = "villagestudio" in names
    active = "villagestudio aktiv" in log
    source = read_text(os.path.join(bridge, "logik.lua"))
    facts = "logik.lua fehlt neben der Bruecke"
    if source:
        facts = "logik.lua %d Zeilen vom %s, Burgenbau-Knoepfe: %s" % (
            source.count("\n") + 1,
            time.strftime(
                "%d.%m.%Y %H:%M",
                time.localtime(os.path.getmtime(os.path.join(bridge, "logik.lua"))),
            ),
            "ja" if "SingleplayerMapChoice_MapTable" in source else "nein",
        )
    if old_log:
        row("--", "Bruecke", "%s; nicht gefragt; %s" % (not_yet, facts))
    elif bridge_trouble:
        row(
            "FEHLER",
            "Bruecke",
            "sie meldet selbst einen Fehler%s: %s; %s" % (last, bridge_trouble[-1], facts),
        )
    elif not pid and enabled and not active:
        row(
            "FEHLER",
            "Bruecke",
            "beim letzten Start eingeschaltet, aber nie aktiv gemeldet ('villagestudio aktiv' fehlt); %s"
            % facts,
        )
    elif not pid:
        row("--", "Bruecke", "Spiel ist aus; %s" % facts)
    elif active and not reacts:
        row(
            "--",
            "Bruecke",
            "laut Protokoll aktiv; nicht gefragt, weil das Fenster nicht in Ordnung ist; %s"
            % facts,
        )
    elif active:
        z = zustand()
        if z.get("antwortet"):
            row(
                "OK",
                "Bruecke",
                "antwortet: %s (Bildschirm %d, Takt %d, Pause %d, Dialog %d); %s"
                % (z["text"], z["ansicht"], z["tick"], z["pause"], z.get("dialog", 0), facts),
            )
        else:
            row(
                "FEHLER",
                "Bruecke",
                "laut Protokoll aktiv, antwortet aber nicht: %s; %s" % (z["text"], facts),
            )
    elif not reacts:
        row(
            "--",
            "Bruecke",
            "noch nicht aktiv gemeldet, und das Fenster ist nicht in Ordnung (laedt das Spiel noch?); %s"
            % facts,
        )
    elif enabled:
        row(
            "FEHLER",
            "Bruecke",
            "eingeschaltet, aber nicht aktiv gemeldet ('villagestudio aktiv' fehlt im Protokoll); %s"
            % facts,
        )
    else:
        row(
            "FEHLER",
            "Bruecke",
            "nicht eingeschaltet: im Protokoll fehlt die Erweiterung villagestudio; %s" % facts,
        )
    answers = bool(z and z.get("antwortet"))

    # does it hang: the two signs together - what Windows says about the window, and whether the bridge answered
    if not pid:
        row("--", "Haengt es", "Spiel ist aus")
    elif reacts and answers:
        row(
            "OK",
            "Haengt es",
            "nein: das Fenster reagiert und die Bruecke hat geantwortet (ob die Spielzeit laeuft, zeigen Pause und Dialog in der Zeile Bruecke)",
        )
    elif reacts and z is not None:
        row("FEHLER", "Haengt es", "unklar: das Fenster reagiert, aber die Bruecke antwortet nicht")
    elif reacts:
        row(
            "--",
            "Haengt es",
            "das Fenster reagiert; die Bruecke wurde nicht gefragt (siehe Zeile Bruecke)",
        )
    else:
        row("FEHLER", "Haengt es", "ja oder noch am Laden: siehe 'Ist es an'")

    # SamurAI's character
    trouble = [x.strip()[-160:] for x in lines if "has no portrait" in x or "Problems with" in x]
    if old_log:
        row("--", "Charakter", not_yet)
    elif "aiSwapper" not in names or "Selfaware-AI" not in names:
        row(
            "--",
            "Charakter",
            "kein Charakter-Modul eingeschaltet (aiSwapper und Selfaware-AI stehen nicht beide im Protokoll)",
        )
    elif trouble:
        row(
            "FEHLER",
            "Charakter",
            "%d Meldungen zu Bild oder Texten, die letzte: %s" % (len(trouble), trouble[-1]),
        )
    elif "[aiSwapper]: Applied AI Options." not in log:
        row(
            "FEHLER" if pid else "--",
            "Charakter",
            "Module eingeschaltet, aber 'Applied AI Options' steht nicht im Protokoll",
        )
    else:
        row(
            "OK" if pid else "--",
            "Charakter",
            "geladen%s: aiSwapper hat die KI-Optionen gesetzt, keine Meldung zu Bild oder Texten"
            % last,
        )

    # the eye
    eye_file = os.path.join(bridge, "eye.json")
    in_game = answers and z["ansicht"] in (IN_PARTIE, EDITOR)
    if not os.path.exists(os.path.join(bridge, "eye.lua")):
        row("--", "Auge", "nicht eingebaut (keine eye.lua neben der Bruecke)")
    elif eye_trouble:
        row(
            "FEHLER",
            "Auge",
            "die Bruecke konnte das Auge nicht laden%s: %s" % (last, eye_trouble[-1]),
        )
    elif not in_game:
        loaded = "Spiel ist aus"
        if pid:
            loaded = "in diesem Spielstart %s geladen" % (
                "schon" if "eye.lua loaded" in log else "noch nicht"
            )
        row(
            "--",
            "Auge",
            "eingebaut; geprueft wird es nur in einer Partie oder im Editor (%s)" % loaded,
        )
    else:
        eye = None
        for _ in (
            "first look",
            "once more",
        ):  # the eye writes at every tick: one read can fall into that, then the view's two numbers differ
            try:
                eye = json.loads(read_text(eye_file))
            except ValueError:
                continue
            if eye.get("write") == eye.get("written"):
                break
            eye = None
        written = os.path.getmtime(eye_file) if os.path.exists(eye_file) else None
        # The eye writes at every tick before the bridge answers. So its file, read between two answers of the bridge,
        # must show the game's screen and a tick between the two answers - and it must be newer than this game's start.
        after = zustand()
        if not after.get("antwortet"):
            row(
                "FEHLER",
                "Auge",
                "die zweite Frage an die Bruecke blieb ohne Antwort: %s" % after["text"],
            )
        elif after["ansicht"] != z["ansicht"]:
            row(
                "--",
                "Auge",
                "nicht pruefbar: der Bildschirm wechselte zwischen den zwei Fragen (%d, dann %d) - noch einmal rufen"
                % (z["ansicht"], after["ansicht"]),
            )
        elif not eye:
            row("FEHLER", "Auge", "eye.json fehlt oder ist nicht lesbar (zweimal gelesen)")
        elif started and written and written < started:
            row(
                "FEHLER",
                "Auge",
                "eye.json ist aelter als dieser Spielstart: das Auge hat in diesem Spiel noch nicht geschrieben",
            )
        elif eye.get("view") == z["ansicht"] and z["tick"] <= eye.get("tick", -1) <= after["tick"]:
            row(
                "OK",
                "Auge",
                "schreibt mit: Takt %d, Bildschirm %d (Spiel davor Takt %d, danach Takt %d)"
                % (eye["tick"], eye["view"], z["tick"], after["tick"]),
            )
        else:
            row(
                "FEHLER",
                "Auge",
                "steht: eye.json Takt %s, Bildschirm %s - das Spiel war davor bei Takt %d, danach bei Takt %d, Bildschirm %d"
                % (eye.get("tick"), eye.get("view"), z["tick"], after["tick"], after["ansicht"]),
            )

    # SamurAI's starter
    if check.lock_held(starter_lock_name()):
        row(
            "OK",
            "Starter",
            "SamurAIs Starter laeuft (ai/run.py haelt die Sperre %s)" % starter_lock_name(),
        )
    else:
        row(
            "--",
            "Starter",
            "SamurAIs Starter laeuft nicht (Verknuepfung 'SamurAI (Vanilla)' oder ai/run.py)",
        )

    # the command file, as it stood before this look asked anything
    try:
        packet = json.loads(command) if command else {}
    except ValueError:
        packet = None
    words = []
    if isinstance(packet, dict):
        parts = [packet] + [c for c in (packet.get("befehle") or []) if isinstance(c, dict)]
        words = sorted({k for c in parts for k in c if k not in ("id", "befehle", "player")})
    if packet is None:
        row("FEHLER", "Befehlsdatei", "nicht lesbar: %s" % command[:80])
    elif not words:
        row("OK", "Befehlsdatei", "leer")
    elif "beenden" in words and pid:
        row(
            "FEHLER",
            "Befehlsdatei",
            "darin steht 'beenden': dieses Spiel schliesst sich gerade oder beim naechsten Lesen der Datei",
        )
    elif "beenden" in words:
        row(
            "FEHLER",
            "Befehlsdatei",
            "darin liegt noch 'beenden': ein von Hand gestartetes Spiel schliesst sich sofort wieder (shc beenden leert sie)",
        )
    elif pid:
        row("OK", "Befehlsdatei", "zuletzt gesendet (vor diesem Blick): %s" % ", ".join(words))
    else:
        row(
            "--",
            "Befehlsdatei",
            "nicht leer (%s): ein von Hand gestartetes Spiel fuehrt das beim Start aus; shc start leert sie vorher"
            % ", ".join(words),
        )

    wrong = sum(1 for r in rows if r.startswith("FEHLER"))
    table = "\n" + "\n".join("  " + r for r in rows)
    head = "Instanz %s%s: " % (name, "" if pid else ", Spiel ist aus")
    if wrong:
        raise Fehler("%s%d von %d Punkten nicht in Ordnung%s" % (head, wrong, len(rows), table))
    return "%skein Fehler in %d Punkten%s" % (head, len(rows), table)


def partie_sicher(z=None):
    z = z or zustand()
    if not (z.get("antwortet") and z["ansicht"] == IN_PARTIE and z["gameover"] == 0):
        raise Fehler("keine bespielbare Partie: %s" % z)
    return z


def _instanz_nummer():
    from selfaware.game.ucp import instanzen

    return instanzen.eintrag()["nummer"]


def _start_check():
    """tools/windows/start_check.py as a module: the watcher that sleeps until the game shows something."""
    import importlib.util

    path = os.path.join(workspace.ROOT, "tools", "windows", "start_check.py")
    spec = importlib.util.spec_from_file_location("start_check", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def game_folder():
    """The game folder of the chosen instance, as the command channel knows it."""
    return _kanal().SPIEL


def game_process_id(check=None):
    """Process number of the game started from this instance's folder, or None."""
    check = check or _start_check()
    pid, handle = check.game_process(os.path.normcase(os.path.normpath(game_folder())))
    if handle:
        check.k32.CloseHandle(handle)
    return pid


def empty_command_file():
    """A fresh game runs whatever stands in the bridge's command file. Measured 23.12.2026: a "beenden" left there closed
    the next game right after its start. So the file is emptied before a start and after closing."""
    with open(_kanal().BEFEHL, "w", encoding="ascii") as file:
        file.write("{}")


def build_launch_args(extra_args=None, allow_multiple=False, game_data_path=None):
    """Build the Stronghold Crusader launch argument string for UCP 3."""
    args = ["--ucp-no-security"]
    if allow_multiple:
        args.append("--ucp-allow-multiple-instances")
    if game_data_path:
        args.extend(["--ucp-game-data-path", str(game_data_path)])
    if extra_args:
        if isinstance(extra_args, str):
            args.append(extra_args)
        else:
            args.extend(str(item) for item in extra_args)
    return subprocess.list2cmdline(args)


def start_process(extra_args=None, allow_multiple=False, game_data_path=None):
    """Only the start of the game: empty the command file, start the exe. Waits for nothing."""
    empty_command_file()
    folder = game_folder()
    arguments = build_launch_args(
        extra_args=extra_args,
        allow_multiple=allow_multiple,
        game_data_path=game_data_path,
    )
    os.startfile(os.path.join(folder, "Stronghold Crusader.exe"), arguments=arguments, cwd=folder)


def start(extra_args=None, allow_multiple=False, game_data_path=None):
    """Start the game (if it does not run) and go straight to the main menu - in one call.

    It sets no time of its own (Daniel 21.12.2026: "es gibt einen pusher der zeigt ob das spiel laeuft oder nicht";
    23.12.2026: clean the commands of their times). The start check sleeps until Windows shows the game's own window -
    or an error window, or the end of the game, which ends this call with FEHLER and what was seen. Then the bridge is
    asked for the game's state until it answers; each question is one round trip of the command channel, which still
    has its own cap (the shared part, not cleaned yet). The asking ends with FEHLER when the game is gone or its log
    never named the bridge. A game that hangs without showing anything wakes nothing: then this call does not come back.

    Not the log's growth: Windows reports a change to a file the game holds open only when someone touches the file
    (measured 23.12.2026, nachher_shc_start.txt - the first version of this command slept until another command read
    the log)."""
    check = _start_check()
    text = "lief schon; "
    if not game_process_id(check):
        folder = os.path.normcase(os.path.normpath(game_folder()))
        watcher = check.Check(
            folder
        )  # made before the start: the logs of the last start do not count
        if extra_args or allow_multiple or game_data_path:
            start_process(
                extra_args=extra_args,
                allow_multiple=allow_multiple,
                game_data_path=game_data_path,
            )
        else:
            start_process()
        watcher.run(window=True)
        if not watcher.window:
            raise Fehler("Spiel hat nicht geladen: %s" % "; ".join(watcher.lines[-4:]))
        while not zustand()["antwortet"]:
            watcher.read_logs()
            if not watcher.active:
                raise Fehler(
                    "Fenster des Spiels ist da, aber sein Protokoll nennt die Bruecke nicht (villagestudio aktiv fehlt)"
                )
            if not game_process_id(check):
                raise Fehler("Spiel ist wieder beendet: %s" % "; ".join(watcher.lines[-4:]))
        text = "gestartet (Prozess %s), Bruecke antwortet; " % watcher.pid
    z = zustand()
    if not z["antwortet"]:
        raise Fehler("Spiel laeuft, antwortet aber nicht: %s" % z["text"])
    if z["ansicht"] != HAUPTMENUE:
        menue()
    return "Spiel %sHauptmenue: %s" % (text, zustand()["text"])


def ask(places):
    """lesen for a game that may be silent because it loads a map or a saved game: it is asked again as long as its
    process runs. No clock of its own - every try ends with the channel's own cap, and every silent try is said aloud.
    Raises when the game is gone. A game that hangs for good keeps this asking (Daniel 21.12.2026: no waiting times)."""
    while True:
        try:
            return lesen(places)
        except Fehler as e:
            pid = game_process_id()
            if not pid:
                raise Fehler("Spiel ist beendet (%s)" % e) from None
            print(
                "Spiel (Prozess %d) antwortet gerade nicht - frage wieder: %s" % (pid, e),
                flush=True,
            )


def until_screen(wanted):
    """Come back when the game shows the wanted screen - by the game's own sign, not by the clock. `wanted`: a screen number
    or a check on it. While the game says a change is under way, look again; every look is answered by the game one
    picture later. If no change is under way and the screen is not the wanted one, the change did not happen: Fehler, and
    it names every look. A game that is silent meanwhile (it loads a map) is asked again as long as it runs (ask).
    Measured 23.12.2026 for the main menu, the lobby, the castle builder's map choice, every editor step and the match
    start: the change field is set in the very answer to the command and back at rest when the new screen shows. The
    buttons for saving and loading do NOT set it - they show the game's progress box (MODAL_BUSY)."""
    fits = wanted if callable(wanted) else (lambda a: a == wanted)
    seen = []
    while True:
        w = ask(
            [(ANSICHT, 1), (GAMEOVER, 1), (PAUSE, 1), (TICK, 1), (MODAL, 1), (SCREEN_CHANGE, 1)]
        )
        seen.append(
            "%d/%s" % (w[ANSICHT][0], "-" if w[SCREEN_CHANGE][0] == NO_CHANGE else "change")
        )
        if fits(w[ANSICHT][0]):
            return state_of(w)  # the state from the same answer, no second look
        if w[SCREEN_CHANGE][0] == NO_CHANGE:
            raise Fehler(
                "Bildschirm %d, der gewuenschte kam nicht und kein Wechsel ist unterwegs (gesehen: %s)"
                % (w[ANSICHT][0], ", ".join(seen))
            )


def held(z):
    """The game stands at its first tick: paused and not past START_TICK. A game that still runs towards the tick pause is
    looked at again; it counts its ticks up, so this ends: the pause has fired or the tick is past it. A game that cannot
    count is an error at once: a dialog is open (the game halts then without setting its pause field, game code
    0x0046BD20), the match is over, another screen shows, or no answer comes. So is a later tick."""

    def runs_towards_the_pause(s):
        return (
            s.get("antwortet")
            and s["ansicht"] == IN_PARTIE
            and not s["gameover"]
            and not s.get("dialog")
            and s["pause"] != 1
            and s["tick"] <= START_TICK
        )

    while runs_towards_the_pause(z):
        z = zustand()
    if not (
        z.get("antwortet")
        and z["ansicht"] == IN_PARTIE
        and z["pause"] == 1
        and z["tick"] <= START_TICK
    ):
        raise Fehler("nicht bei Takt %d angehalten: %s" % (START_TICK, z))
    return z


def disarm_tick_pause():
    """Leave no tick pause armed. One that did not fire stops the NEXT game at its first tick (measured 23.12.2026: armed by
    a failed castle builder start, it paused the editor that was opened afterwards)."""
    senden([{"tickpause": "aus"}])


def menue():
    """Laufende oder beendete Partie (oder Startbild, Editor) -> Hauptmenue, angehalten. Angehalten, damit ein folgendes Laden
    im ersten Takt stehen bleibt (05.10.: ohne Pause setzte die Niederlage-Pruefung gameOver 1). Seit 23.12.2026 ohne eigene
    Zeiten: der Wechsel wird am Zeichen des Spiels erkannt (until_screen)."""
    global _LAST_LOBBY_MAP
    _LAST_LOBBY_MAP = None
    vorher = zustand()
    if not vorher.get("antwortet"):
        raise Fehler(vorher["text"])
    z = vorher
    if vorher["ansicht"] != HAUPTMENUE:
        # Anhalten und Wechsel in EINEM Aufruf
        senden([{"pause": True}, {"menue": HAUPTMENUE}])
        z = until_screen(HAUPTMENUE)
    if z["pause"] != 1:
        senden([{"pause": True}])
        z = zustand()
        if z["pause"] != 1:
            raise Fehler("Spiel laesst sich nicht anhalten: %s" % z)
    return "Ansicht %d -> Hauptmenue, angehalten" % vorher["ansicht"]


def close_game():
    """Close the game and leave nothing behind: the bridge's own "beenden", then sleep until the process is gone, then
    empty the command file - else the next game would run the "beenden" again and close itself (measured 23.12.2026).

    No answer is waited for: the bridge ends the game inside the command, so no receipt can come (measured 23.12.2026,
    vorher_beenden.txt: the channel sat out its whole cap). The sign that it worked is the end of the process. A game that
    does not take the command keeps running: then this call does not come back."""
    check = _start_check()
    pid, handle = check.game_process(os.path.normcase(os.path.normpath(game_folder())))
    if not pid:
        empty_command_file()
        return "Spiel lief nicht; Befehlsdatei geleert"
    try:
        check.k32.WaitForSingleObject.argtypes = [
            check.wintypes.HANDLE,
            check.wintypes.DWORD,
        ]
        with _kanal().alone():  # nobody writes over the order before the game has read it
            _kanal().put_down([{"beenden": True}])
            check.k32.WaitForSingleObject(handle, check.INFINITE)
        code = check.wintypes.DWORD()
        check.k32.GetExitCodeProcess(handle, check.ctypes.byref(code))
    finally:
        check.k32.CloseHandle(handle)
    empty_command_file()
    return "Spiel beendet (Prozess %d, Rueckgabewert %d), Befehlsdatei geleert" % (pid, code.value)


def _kartenliste_datei():
    return os.path.join(_kanal().SPIEL, "ucp", "villagestudio", "samurai_kartenliste.json")


def kartenliste(neu=False):
    """Namen der Lobby-Karten (Eintrag n). Einmal je Spielordner gemerkt - sie aendern sich nur mit neuen Karten; aufstellen prueft
    die gewaehlte Zeile im selben Aufruf nach (Namensnummer) und liest bei Abweichung neu."""
    import json

    pfad = _kartenliste_datei()
    if not neu:
        try:
            with open(pfad, encoding="utf-8") as f:
                d = json.load(f)
            return d["namen"], d["k"]
        except (OSError, ValueError, KeyError):
            pass
    k = lesen([(KARTEN_INDEX, 200)])[KARTEN_INDEX]
    n = next((i for i, v in enumerate(k) if v == 0 and i > 0), len(k))
    stellen = [(KARTEN_NAME + kk * NAME_LAENGE, 10) for kk in k[:n]]
    namen = lesen(stellen)
    erg = [text_von(namen[a]) for a, _ in stellen], k[:n]
    try:
        with open(pfad, "w", encoding="utf-8") as f:
            json.dump({"namen": erg[0], "k": erg[1]}, f, ensure_ascii=False)
    except OSError:
        pass
    return erg


def karten(teil=""):
    """Names of the skirmish maps. Only with the lobby open: the castle builder's maps and the saved games stand at the
    same place in the game's memory, and this command reads and remembers whatever list is there (measured 23.12.2026)."""
    z = zustand()
    if z.get("ansicht") != LOBBY:
        raise Fehler(
            "die Gefechtskarten stehen nur bei offener Lobby im Speicher (jetzt: %s). Erst: shc aufstellen karte=... kis=..."
            % z.get("text")
        )
    namen = kartenliste(neu=True)[0]
    zeigen = [(i, nm) for i, nm in enumerate(namen) if teil.lower() in nm.lower()]
    return "%d Karten%s: %s" % (
        len(zeigen),
        " mit '%s'" % teil if teil else "",
        "; ".join("%d %s" % x for x in zeigen),
    )


def peeks_in(lines):
    """{address: [words]} (unsigned) from the bridge's PEEK lines."""
    found = {}
    for line in lines:
        m = re.search(r"PEEK 0x([0-9A-F]{8}): ([0-9A-F ]+)", line)
        if m:
            found[int(m.group(1), 16)] = [int(w, 16) & 0xFFFFFFFF for w in m.group(2).split()]
    return found


def lesen_nach(befehle, warte=None):
    """Befehle und peeks in EINEM Aufruf; gibt die gelesenen Stellen {adresse: [worte]} (vorzeichenlos)."""
    return peeks_in(senden(befehle, warte))


def lobby():
    """Belegung, Schilder, Rand und Teams der Lobby."""
    w = lesen([(BELEGUNG, 2), (SCHILDER, 16), (RAND, 2), (TEAMS, 3)])
    bel = {i + 1: b for i, b in enumerate(bytes_von(w[BELEGUNG], 8)) if b != LEER}
    sch = {
        i + 1: (w[SCHILDER][2 * i], w[SCHILDER][2 * i + 1])
        for i in range(8)
        if w[SCHILDER][2 * i] != 0xFFFFFFFF
    }
    return {
        "belegung": bel,
        "schilder": sch,
        "rand": tuple(w[RAND]),
        "teams": bytes_von(w[TEAMS], 9),
    }


START_GOLD_MODES = {1: "normal", 2: "crusader", 3: "deathmatch"}
START_GOLD_BALANCES = {
    1: "majorHumanAdvantage",
    2: "minorHumanAdvantage",
    3: "noAdvantage",
    4: "minorComputerAdvantage",
    5: "majorComputerAdvantage",
}
START_GOLD_ANSWER = re.compile(
    r"STARTGOLD mode=(\d+) balance=(\d+): human (\d+)->(\d+), computer (\d+)->(\d+)"
)


def _as_bool(value):
    if isinstance(value, bool):
        return value
    if isinstance(value, int):
        return value != 0
    return str(value or "").strip().lower() in ("1", "true", "yes", "ja")


START_GOLD_MODE_IDX = {"normal": 0, "crusader": 1, "deathmatch": 2}
START_GOLD_BALANCE_IDX = {
    "majorHumanAdvantage": 0,
    "minorHumanAdvantage": 1,
    "noAdvantage": 2,
    "minorComputerAdvantage": 3,
    "majorComputerAdvantage": 4,
}


def _resolve_start_gold_idx(raw, name_map, limit, label):
    if isinstance(raw, bool):
        raise Fehler("start_gold %s ungueltig: %r" % (label, raw))
    if isinstance(raw, int):
        if 0 <= raw <= limit:
            return raw
        raise Fehler("start_gold %s ausserhalb 0..%d: %r" % (label, limit, raw))
    idx = name_map.get(str(raw))
    if idx is None:
        raise Fehler("start_gold %s unbekannt: %r" % (label, raw))
    return idx


def _build_start_gold_payload(start_gold, mode_num, balance_num, is_fair):
    mode_name = START_GOLD_MODES.get(mode_num)
    balance_name = START_GOLD_BALANCES.get(balance_num)
    if mode_name is None or balance_name is None:
        raise Fehler(
            "start_gold braucht gueltige Spielart (1..3) und Gold-Regler (1..5), bekommen %s/%s"
            % (mode_num, balance_num)
        )
    if isinstance(start_gold, dict):
        payload = dict(start_gold)
        payload.setdefault("mode", mode_name)
        payload.setdefault("balance", balance_name)
        expected_human = payload.get("human", payload.get("gold"))
        expected_computer = payload.get("computer", payload.get("gold"))
    else:
        try:
            amount = int(start_gold)
        except (TypeError, ValueError) as exc:
            raise Fehler("start_gold muss eine ganze Zahl sein: %r" % (start_gold,)) from exc
        payload = {
            "human": amount,
            "computer": amount,
            "mode": mode_name,
            "balance": balance_name,
        }
        expected_human = amount
        expected_computer = amount
    expected_mode_idx = _resolve_start_gold_idx(payload.get("mode"), START_GOLD_MODE_IDX, 2, "mode")
    expected_bal_idx = _resolve_start_gold_idx(
        payload.get("balance"), START_GOLD_BALANCE_IDX, 4, "balance"
    )
    for label, val in (("human", expected_human), ("computer", expected_computer)):
        if val is not None:
            if isinstance(val, bool) or not isinstance(val, int) or not (0 <= val <= 1000000):
                raise Fehler("start_gold %s ausserhalb 0..1000000: %r" % (label, val))
    if is_fair:
        if expected_mode_idx != START_GOLD_MODE_IDX[mode_name]:
            raise Fehler(
                "Fair/League verlangt start_gold mode=%r passend zur Spielart, bekommen %r"
                % (mode_name, payload.get("mode"))
            )
        if expected_bal_idx != 2:
            raise Fehler(
                "Fair/League verlangt start_gold balance='noAdvantage', bekommen %r"
                % (payload.get("balance"),)
            )
        if expected_human is None or expected_computer is None:
            raise Fehler(
                "Fair/League verlangt ausdruecklich beide Startgold-Werte (human und computer), bekommen (%r, %r)"
                % (expected_human, expected_computer)
            )
        if expected_human != expected_computer:
            raise Fehler(
                "Fair/League verlangt gleiches Startgold fuer Mensch (%d) und KI (%d)"
                % (expected_human, expected_computer)
            )
        payload["fair"] = True
    return payload, expected_human, expected_computer, expected_mode_idx, expected_bal_idx


def _lobby_slots(occupied, ai_count):
    """Return active 1-based player slots in the lobby (handles both normal and o_onlyai lobbies)."""
    if occupied:
        return sorted(row + 1 for row in occupied.values())
    return list(range(1, min(9, 2 + ai_count)))


def lobby_ready():
    """Come back when the lobby takes clicks. While it fades in the game drops what is pressed on game type, gold and players without a
    word (LOBBY_FADES, below 0 then); the fade runs by itself, so looking again comes to an end. Found on 31.12.2026: type 3 and gold 5
    pressed at once stayed at 1 and 3 - nobody had asked for anything but the lobby's own 1 and 3 before."""
    while True:
        fades = lesen([(LOBBY_FADES, 1)])[LOBBY_FADES][0]
        if fades == 0:
            return
        if fades < 1 << 31:  # above 0: it fades out, a start or a way back is under way
            raise Fehler("die Lobby wird gerade verlassen, sie nimmt keine Knoepfe an")


def aufstellen(
    karte,
    kis,
    teams="",
    plaetze="",
    art="1",
    gold="3",
    start_gold=None,
    fair=False,
    _wieder=False,
):
    """Lobby wie ein Mensch aufstellen: Hauptmenue -> Eigenes Gefecht, Karte, KIs, Teams, Schilder. Startet NICHT (das macht
    starten mit Daniels Freigabe). Prueft am Ende Karte, Belegung und Teams aus dem Speicher. Seit 23.12.2026 ohne eigene
    Zeiten: den Bildschirmwechsel und die gelesene Karte zeigt das Spiel selbst an (until_screen, MAP_READ)."""
    global _LAST_LOBBY_MAP
    _LAST_LOBBY_MAP = None
    ki = [int(x) for x in str(kis).split(",") if x.strip()]
    tm = [int(x) for x in str(teams).split(",") if x.strip()] if teams else []
    pl = [x for x in str(plaetze).split(",") if x.strip()] if plaetze else []
    if not ki:
        raise Fehler("kis=... fehlt (KI-Nummern je Spieler, z. B. kis=8,16,16)")
    # teams: one entry per player, player 1 (the human) first - as many as there are KIs (players 1 to n, the form since
    # 15.11.2026) or one more (every player; needed to put the last KI into a team: Daniel 24.12.2026, he and SamurAI
    # against SamurAI and the Snake)
    if tm and len(tm) not in (len(ki), len(ki) + 1):
        raise Fehler(
            "teams braucht %d Eintraege (Spieler 1 bis %d) oder %d (alle Spieler, der Mensch zuerst)"
            % (len(ki), len(ki), len(ki) + 1)
        )
    # plaetze: like teams - one entry per player, the human first; one more than there are KIs places every player
    # (Daniel 24.12.2026: "die teams sollen auf einer seite sein")
    if pl and len(pl) not in (len(ki), len(ki) + 1):
        raise Fehler(
            "plaetze braucht %d Eintraege (Spieler 1 bis %d) oder %d (alle Spieler, der Mensch zuerst)"
            % (len(ki), len(ki), len(ki) + 1)
        )
    try:
        mode_num = int(art)
        balance_num = int(gold)
    except (TypeError, ValueError) as exc:
        raise Fehler("art/gold muessen ganze Zahlen sein: %r/%r" % (art, gold)) from exc
    is_fair = _as_bool(fair)
    # Fairness & start_gold guards run BEFORE any lobby mutations
    if is_fair and balance_num != 3:
        raise Fehler("Fair/League verlangt gold=3 (noAdvantage), bekommen %s" % gold)
    gold_payload = None
    expected_human = None
    expected_computer = None
    expected_mode_idx = None
    expected_bal_idx = None
    if start_gold is not None and str(start_gold).strip() != "":
        (
            gold_payload,
            expected_human,
            expected_computer,
            expected_mode_idx,
            expected_bal_idx,
        ) = _build_start_gold_payload(start_gold, mode_num, balance_num, is_fair)
    t0 = time.time()
    if zustand().get("ansicht") != HAUPTMENUE:
        menue()
    senden([{"kreuzzug": 2}])
    until_screen(LOBBY)
    lobby_ready()
    namen, kliste = kartenliste()
    try:
        n, roll, zeile = karten_eintrag(namen, karte)
    except Fehler:
        # Die gemerkte Liste kann die eines anderen Bildschirms sein: Burgenbau-Karten und Spielstaende stehen an derselben
        # Stelle im Speicher (gemessen 23.12.2026). Die Lobby ist jetzt offen - ihre Liste frisch lesen und noch einmal suchen.
        namen, kliste = kartenliste(neu=True)
        n, roll, zeile = karten_eintrag(namen, karte)
    # Aufruf 1: Karte, Spielart, Gold-Regler; im selben Aufruf die gemerkte Liste pruefen und lesen, welchen Eintrag die Lobby
    # gewaehlt hat, wessen Karte sie gelesen hat und wo deren Schilder stehen
    a = lesen_nach(
        [
            {"peek": KARTEN_INDEX + 4 * n, "worte": 1},
            {"knopf": "LobbyMenu_MapSelectScrollbar", "nr": 0, "art": 3, "wert": roll},
            {"knopf": "LobbyMenu_MapSelectTable", "nr": zeile},
            {"knopf": "LobbyMenu_SkirmishTypeAndBalance", "nr": int(art)},
            {"knopf": "LobbyMenu_SkirmishTypeAndBalance", "nr": 9 + int(gold)},
            {"peek": SPIELART, "worte": 1},
            {"peek": VORTEIL, "worte": 1},
            {"peek": MAP_SCROLL, "worte": 1},
            {"peek": MAP_ROW, "worte": 1},
            {"peek": MAP_READ, "worte": 1},
            {"peek": SCHILDER, "worte": 16},
        ]
    )
    missing = [
        hex(x) for x in (SPIELART, VORTEIL, MAP_SCROLL, MAP_ROW, MAP_READ, SCHILDER) if x not in a
    ]
    if missing:
        raise Fehler("keine Antwort auf peek %s (Lobby)" % ", ".join(missing))
    if a.get(KARTEN_INDEX + 4 * n, [None])[0] != kliste[n]:
        if _wieder:
            raise Fehler(
                "Kartenliste passt nicht: Eintrag %d hat Nummer %s statt %s"
                % (n, a.get(KARTEN_INDEX + 4 * n), kliste[n])
            )
        kartenliste(
            neu=True
        )  # gemerkte Liste veraltet (neue Karten) - neu lesen und noch einmal aufstellen
        return aufstellen(
            karte, kis, teams, plaetze, art, gold, start_gold=start_gold, fair=fair, _wieder=True
        )
    if a[MAP_SCROLL][0] + a[MAP_ROW][0] != n:
        raise Fehler(
            "Karte '%s' (Eintrag %d) ist nicht gewaehlt: die Lobby steht auf Rollstand %d, Zeile %d"
            % (namen[n], n, a[MAP_SCROLL][0], a[MAP_ROW][0])
        )
    # Die Schilder gehoeren erst zur neuen Karte, wenn die Lobby deren Kopf gelesen hat; sie merkt sich den Eintrag (MAP_READ).
    # In Vanilla steht er schon im selben Aufruf (gemessen 23.12.2026). Sonst wieder hinsehen: die Wahl steht, also liest die
    # Lobby die Karte - das endet. (Am 15.11. standen im selben Aufruf noch keine Schilder: "0 Plaetze".)
    while a[MAP_READ][0] != n:
        a.update(lesen([(MAP_READ, 1), (MAP_SCROLL, 1), (MAP_ROW, 1), (SCHILDER, 16)]))
        if a[MAP_SCROLL][0] + a[MAP_ROW][0] != n:
            raise Fehler(
                "die Kartenwahl wurde inzwischen geaendert: Rollstand %d, Zeile %d statt Eintrag %d"
                % (a[MAP_SCROLL][0], a[MAP_ROW][0], n)
            )
    sch = a[SCHILDER]
    platz = sum(1 for i in range(8) if sch[2 * i] != 0xFFFFFFFF)
    if len(ki) > platz:
        raise Fehler("Karte '%s' hat %d Plaetze, verlangt sind %d KIs" % (namen[n], platz, len(ki)))
    if (a[SPIELART][0], a[VORTEIL][0]) != (int(art), int(gold)):
        raise Fehler(
            "Spielart/Gold stehen nicht: soll %s/%s, ist %s/%s"
            % (art, gold, a[SPIELART][0], a[VORTEIL][0])
        )
    if gold_payload is not None:
        gold_lines = senden([{"startGold": gold_payload}])
        confirmed = None
        for line in gold_lines:
            match = START_GOLD_ANSWER.search(line)
            if match:
                confirmed = (
                    int(match.group(1)),
                    int(match.group(2)),
                    int(match.group(4)),
                    int(match.group(6)),
                )
        if confirmed is None:
            raise Fehler(
                "startGold nicht bestaetigt (keine STARTGOLD-Antwort): %s"
                % ("; ".join(gold_lines[-3:]) or "leere Antwort")
            )
        if confirmed[0] != expected_mode_idx or confirmed[1] != expected_bal_idx:
            raise Fehler(
                "startGold Zeile stimmt nach Ruecklesen nicht: soll mode=%s/balance=%s, ist mode=%s/balance=%s"
                % (expected_mode_idx, expected_bal_idx, confirmed[0], confirmed[1])
            )
        if (expected_human is not None and confirmed[2] != expected_human) or (
            expected_computer is not None and confirmed[3] != expected_computer
        ):
            raise Fehler(
                "startGold stimmt nach Ruecklesen nicht: soll (%s, %s), ist (%s, %s)"
                % (expected_human, expected_computer, confirmed[2], confirmed[3])
            )
    # Aufruf 2: KIs und Runder Tisch
    befehle = []
    for k in ki:
        befehle += [
            {"knopf": "LobbyMenu_PlayerListAndNpcButtons", "nr": -101},
            {"knopf": "AiLordSelect_Main", "nr": k},
            {"knopf": "AiLordSelect_Main", "nr": 100},
        ]
    klicks = team_klicks(tm) if tm else []
    if klicks:
        befehle += [{"knopf": "LobbyMenu_PlayerListAndNpcButtons", "nr": -102}]
        befehle += [{"knopf": "Roundtable_Main", "nr": s} for s in klicks] + [
            {"knopf": "Roundtable_Main", "nr": 100}
        ]
    senden(befehle)
    lb = lobby()
    active_slots = _lobby_slots(lb["belegung"], len(ki))
    if tm:
        ist = [lb["teams"][slot] for slot in active_slots[: len(tm)] if slot < len(lb["teams"])]
        gleich = len(ist) == len(tm) and all(
            (tm[a] == tm[b] and tm[a] > 0) == (ist[a] == ist[b] and ist[a] > 0)
            for a in range(len(tm))
            for b in range(len(tm))
            if a != b
        )
        if not gleich:
            raise Fehler("Teams stehen nicht wie verlangt: soll %s, Team-Bytes %s" % (tm, ist))
    zuege = []
    if pl:
        soll = schilder_nach_woertern(lb["schilder"], pl)
        row_order = sorted(lb["belegung"].values()) if lb["belegung"] else list(range(len(pl)))
        target_rows = row_order[: len(soll)]
        zuege, _ = tauschzuege(lb["belegung"], dict(zip(target_rows, soll, strict=True)))
        b = []
        for von, nach in zuege:
            x1, y1 = trefferpunkt(lb["schilder"][von], lb["rand"])
            x2, y2 = trefferpunkt(lb["schilder"][nach], lb["rand"])
            b += [
                {"poke": MAUS_X, "wert": x1},
                {"poke": MAUS_Y, "wert": y1},
                {"knopf": "LobbyMenu_LobbyscreenStartButtonClick", "nr": -200},
                {"poke": MAUS_X, "wert": x2},
                {"poke": MAUS_Y, "wert": y2},
                {"knopf": "LobbyMenu_LobbyscreenStartButtonClick", "nr": -201},
            ]
        if b:
            senden(b)
        lb = lobby()
        ist = {z: s for s, z in lb["belegung"].items()}
        falsch = {
            row: (shield, ist.get(row))
            for row, shield in zip(target_rows, soll, strict=True)
            if ist.get(row) != shield
        }
        if falsch:
            raise Fehler("Schilder stehen nicht wie verlangt (Spieler: soll, ist): %s" % falsch)
    _LAST_LOBBY_MAP = namen[n]
    active_slots = _lobby_slots(lb["belegung"], len(ki))
    team_values = [lb["teams"][slot] for slot in active_slots if slot < len(lb["teams"])]
    return (
        "Lobby steht in %.1f s: Karte '%s', Spielart %s, Gold-Regler %s, KIs %s, Teams %s, Schilder %s (Zuege %s) - Start nur mit Daniels Freigabe: shc starten"
        % (
            time.time() - t0,
            namen[n],
            art,
            gold,
            ki,
            team_values,
            lb["belegung"],
            zuege,
        )
    )


def _permit_allowed(line):
    return "verbraucht" in line or ("league_batch allowed" in line and "remaining=" in line)


def starten(map_name=None):
    """Start-Knopf - die Startsperre laesst ihn nur mit Daniels Freigabe durch. Die Tick-Pause des Spiels, im selben Aufruf
    VOR dem Knopf scharf gemacht, haelt bei Takt 1. Seit 23.12.2026 ohne eigene Zeiten: gewartet wird auf den
    Spielbildschirm, und geprueft wird, dass das Spiel dort steht (held). Danach bleibt keine Tick-Pause scharf."""
    verified_map = map_name if map_name is not None else _LAST_LOBBY_MAP
    cmds = [
        {"tickpause": {"bei": START_TICK}},
        {"knopf": "LobbyMenu_LobbyscreenStartButtonClick", "nr": 4},
    ]
    if verified_map is not None:
        with _kanal().verified_map(verified_map):
            z = senden(cmds)
    else:
        z = senden(cmds)
    if any("STARTSPERRE" in x and not _permit_allowed(x) for x in z):
        raise Fehler("Startsperre: %s" % [x for x in z if "STARTSPERRE" in x][-1][-200:])
    try:
        s = held(until_screen(IN_PARTIE))
    finally:
        disarm_tick_pause()
    return "Partie gestartet, haelt bei Takt %d: %s" % (s["tick"], s["text"])


def speichern(name):
    from selfaware.game.ucp.speichern import speichere

    partie_sicher()
    if len(name) > 32:
        raise Fehler("Name hat %d Zeichen, hoechstens 32" % len(name))
    pfad = speichere(name)
    partie_sicher()
    return "gespeichert als '%s' (%s)" % (name, os.path.basename(str(pfad)))


def log_since(position):
    """The game's log from a position on (the bridge's lines after a command)."""
    with open(_kanal().LOG, encoding="utf-8", errors="replace") as f:
        f.seek(position)
        return f.read()


def laden(name):
    """Spielstand IMMER ueber das Hauptmenue laden (aus der laufenden Partie geladen setzte die Niederlage-Pruefung gameOver 1,
    gemessen 05.10.); haelt beim ersten Takt und prueft die Partie. Seit 23.12.2026 ohne eigene Zeiten: der Lade-Dialog
    fuellt seine Liste im selben Aufruf, waehrend des Ladens zeigt das Spiel sein Fortschritts-Fenster (MODAL_BUSY), und die
    Lade-Pause der Bruecke meldet sich selbst im Protokoll."""
    from selfaware.game.ucp import laden as LD

    menue()
    # Einstellungen, dann Lade-Dialog - in EINEM Aufruf; im selben Aufruf stehen die Zahl der Spielstaende und der Dialog
    # (gemessen 23.12.2026: die Zahl stimmt dort schon mit den Dateien im Ordner ueberein)
    a = lesen_nach(
        [
            {"hauptmenue": 8},
            {"optionen": 2},
            {"peek": LD.ANZAHL, "worte": 1},
            {"peek": MODAL, "worte": 1},
        ]
    )
    anzahl, dialog = a.get(LD.ANZAHL, [0])[0], a.get(MODAL, [None])[0]
    if dialog != MODAL_LOAD or not 0 < anzahl <= 500:
        raise Fehler(
            "Lade-Dialog nicht offen oder keine Spielstaende (Dialog %s, Anzahl %d)"
            % (dialog, anzahl)
        )
    k = lesen([(LD.LISTE, anzahl)])[LD.LISTE]
    stellen = [(LD.NAMEN + kk * LD.NAMENSLAENGE, 10) for kk in k]
    roh = lesen(stellen)  # alle Namen in EINEM Befehl (vorher ein Befehl je Name)
    namen = [text_von(roh[a]) for a, _ in stellen]
    if name not in namen:
        raise Fehler("'%s' steht nicht in der Liste (%d Spielstaende)" % (name, len(namen)))
    n = namen.index(name)
    roll = max(0, n - 15)
    position = os.path.getsize(_kanal().LOG)
    busy = lesen_nach(
        [
            {"ladepause": True},
            {"poke": LD.SCROLL, "wert": roll},
            {"poke": LD.MARKIERT, "wert": n - roll},
            {"laden": 2},
            {"peek": MODAL, "worte": 1},
        ]
    ).get(MODAL, [None])[0]
    if busy != MODAL_BUSY:
        senden([{"ladepause": "aus"}])
        raise Fehler("Lade-Knopf ohne Wirkung: Dialog %s statt des Fortschritts-Fensters" % busy)
    # Das Spiel laedt, solange sein Fortschritts-Fenster steht; dabei antwortet es nicht (ask fragt wieder).
    while busy == MODAL_BUSY:
        busy = ask([(MODAL, 1)])[MODAL][0]
    first = z = zustand()
    if busy or z.get("ansicht") != IN_PARTIE:
        senden([{"pause": True}, {"ladepause": "aus"}])
        raise Fehler("nach dem Laden steht keine Partie (Dialog %d): %s" % (busy, z))
    # Die Lade-Pause schreibt ihre Zeile im ersten Takt nach dem Laden. Kommt eine Antwort noch davor, wird wieder
    # hingesehen. Das endet: die Zeile steht da, oder das Spiel steht ohne sie, oder es laeuft ohne sie weiter, oder
    # es kann nicht weiterzaehlen (ein Dialog ist offen, keine Partie mehr, keine Antwort).
    while "LADEPAUSE: Laden erkannt" not in log_since(position):
        look = zustand()
        stands = (
            look.get("pause") == 1 and z.get("pause") == 1 and look.get("tick") == z.get("tick")
        )
        runs = look.get("pause") != 1 and look.get("tick", 0) > first["tick"]
        cannot_count = (
            not look.get("antwortet") or look.get("ansicht") != IN_PARTIE or look.get("dialog")
        )
        if cannot_count or stands or runs:
            senden([{"pause": True}, {"ladepause": "aus"}])
            raise Fehler("die Lade-Pause hat kein Laden erkannt - Stand unsicher: %s" % look)
        z = look
    senden([{"pause": True}, {"ladepause": "aus"}])  # Sicherheitsnetz, nichts scharf zuruecklassen
    t1 = zustand()
    z = partie_sicher()
    if z["tick"] != t1.get("tick") or z["pause"] != 1:
        raise Fehler(
            "Spiel steht nicht still (Tick %s / %d, Pause %d)"
            % (t1.get("tick"), z["tick"], z["pause"])
        )
    return "'%s' geladen, haelt bei Takt %d: %s" % (name, z["tick"], z["text"])


MAP_CHOICE = 35  # view of the castle builder map choice (measured 29.11.2026 19:45)
START_TICK = 1


def castle_builder_start(row):
    """Castle builder (main menu button 3) -> map choice row -> start (0x41), held before its first tick by the game itself.

    Daniel 29.11.2026 19:53: "Welche werte hast du genommen ... damit du das im naechsten mal nicht wieder machst ... Ich will
    das am liebsten festschreiben". The bridge's tick pause, armed in the menu, stops the game inside the game loop at tick 1
    (tickPauseTick: "Im Menue gesetzt, greift es beim naechsten Gefecht ab Tick 1"). It is armed in the same command list
    BEFORE the start button - never by looking from outside and pausing afterwards (that left the game at a later tick).
    Measured 29.11.2026 (game log): the pause can fire WHILE the start button loads the map; the game then begins at tick 0,
    already paused. So the check waits for the game screen and then asks whether the game stands there (held); reading the
    state right after the button (still the map choice, tick 0) proved nothing and reported success.
    Since 23.12.2026 without time values of its own (until_screen), the row is checked against the list on screen, a bridge
    that does not know the two buttons is named, and no tick pause stays armed. row: line in the map list (MapTable Nr,
    relative to the scroll offset)."""
    row = int(row)
    menue()
    senden([{"hauptmenue": 3}])
    until_screen(MAP_CHOICE)
    lines = senden(
        [
            {"peek": MAP_COUNT, "worte": 1},
            {"peek": MAP_SCROLL, "worte": 1},
            {"knopf": "SingleplayerMapChoice_MapTable", "nr": row},
            {"peek": MAP_ROW, "worte": 1},
        ]
    )
    refused_by_bridge(lines)
    a = peeks_in(lines)
    count, scroll, chosen = (a.get(x, [None])[0] for x in (MAP_COUNT, MAP_SCROLL, MAP_ROW))
    # the game drops a click on a row past the end of the list without a word (game code 0x00442C30)
    if None in (count, scroll, chosen) or scroll + row >= count or chosen != row:
        raise Fehler(
            "Zeile %d steht nicht in der Burgenbau-Kartenliste (%s Karten, Rollstand %s, gewaehlt ist Zeile %s)"
            % (row, count, scroll, chosen)
        )
    try:
        refused_by_bridge(
            senden(
                [
                    {"tickpause": {"bei": START_TICK}},
                    {"knopf": "SingleplayerMapChoice_ButtonsAndHands", "nr": 0x41},
                ]
            )
        )
        return held(until_screen(IN_PARTIE))
    finally:
        disarm_tick_pause()


def refused_by_bridge(lines):
    """Raise when the bridge of this installation does not know a button (its own line says so). Measured 23.12.2026:
    no installed bridge knew the castle builder's two buttons; only the vanilla one was given them."""
    unknown = [line for line in lines if "KNOPF: unbekannter Handler" in line]
    if unknown:
        raise Fehler(
            "die Bruecke dieser Installation kennt den Knopf nicht: %s" % unknown[-1][-120:]
        )


def editor(groesse="4", kartentyp="3"):
    """Sandbox im Spiel: Eigene Szenarien -> Neue Karte -> Landschaftseditor; Zeit laeuft, keine KI, keine Arbeiter.
    groesse: Knopf der Kartengroesse (1 = 160x160, 4 = 400x400).
    kartentyp: Knopf in NewMapMaptype_Buttons (Original rest_049/0x0042F2B0): 1 = MT_JUST_BUILD (nur bauen, Einzelspieler),
    2 = MT_INVASION, 3 = Mehrspieler-Karte (Vorgabe wie bisher, U2_mapType_singleOrMulti = 1).
    Seit 23.12.2026 ohne eigene Zeiten: jeder Schritt wartet auf seinen Bildschirm (until_screen), und dass die Zeit laeuft,
    zeigt der Taktzaehler des Spiels."""
    menue()
    schritte = [
        ({"hauptmenue": 9}, 44, "Eigene Szenarien"),
        ({"knopf": "CustomScenarios_Main", "nr": 2}, 18, "Kartentyp"),
        ({"knopf": "NewMapMaptype_Buttons", "nr": int(kartentyp)}, 31, "Kartengroesse"),
        ({"knopf": "NewMapMapsize_Buttons", "nr": int(groesse)}, 17, "Karteneigenschaften"),
        ({"menue": EDITOR}, EDITOR, "Landschaftseditor"),
    ]
    weg = []
    for b, soll, name in schritte:
        senden([b])
        try:
            a = until_screen(soll)["ansicht"]
        except Fehler as e:
            raise Fehler(
                "Editor-Weg haengt bei '%s' (%s): %s" % (name, ", ".join(weg), e)
            ) from None
        weg.append("%s=%s" % (name, a))
    senden([{"pause": False}])
    t0 = zustand()["tick"]
    z = zustand()
    # Die Zeit laeuft, sobald der Taktzaehler weiter ist. Angehalten, nicht mehr im Editor oder mit offenem Dialog kann
    # er nicht weiterlaufen (bei offenem Dialog zaehlt das Spiel nicht, auch wenn sein Pause-Feld 0 zeigt).
    while z["tick"] <= t0:
        if z["pause"] == 1 or z["ansicht"] != EDITOR or z.get("dialog"):
            raise Fehler(
                "im Editor laeuft die Zeit nicht (Tick %d -> %d, Pause %d, Ansicht %d, Dialog %s, %s)"
                % (t0, z["tick"], z["pause"], z["ansicht"], z.get("dialog"), ", ".join(weg))
            )
        z = zustand()
    # 24.11.2026 20:42: nach einer Partie mit ansicht_als(3) blieb "ich" auf 3 - das Modul schrieb das Lagebild nach abzug_sp3/, die
    # Sandkasten-Werkzeuge lasen das alte abzug/lagebild.txt (Takt 38175 der Partie) und warteten ewig. Im Sandkasten ist "ich" Spieler 1.
    weg.append(ansicht_als(1))
    return "Editor offen (Ansicht %d), Zeit laeuft (Tick %d -> %d); Weg: %s" % (
        z["ansicht"],
        t0,
        z["tick"],
        ", ".join(weg),
    )


def setze(spieler="1", typ="26", x="200", y="200", anzahl="1"):
    """Einheiten setzen - veraendert das Spiel, also nur im Test (FAIRNESS R2). Gemessen 17.10.: sie stehen 1 Feld weiter."""
    z = senden(
        [
            {
                "setzeEinheit": {
                    "spieler": int(spieler),
                    "typ": int(typ),
                    "x": int(x),
                    "y": int(y),
                    "anzahl": int(anzahl),
                }
            }
        ]
    )
    for zeile in z:
        m = re.search(r"Nummern ([0-9,]+)", zeile)
        if m:
            nrs = [int(n) for n in m.group(1).split(",") if int(n) > 0]
            if len(nrs) != int(anzahl):
                raise Fehler("nur %d von %s gesetzt: %s" % (len(nrs), anzahl, zeile))
            return "Spieler %s Typ %s x%s bei (%s,%s): Nummern %s" % (
                spieler,
                typ,
                anzahl,
                x,
                y,
                nrs,
            )
    raise Fehler("setzeEinheit ohne Antwort")


def spielende(n="5"):
    """B-154: letzte Zeilen des Spielende-Melders (logik.lua schreibt ucp/villagestudio/spielende.txt)."""
    try:
        with open(
            os.path.join(_kanal().SPIEL, "ucp", "villagestudio", "spielende.txt"),
            encoding="utf-8",
            errors="replace",
        ) as f:
            z = [x.rstrip("\n") for x in f.readlines()[-int(n) :]]
    except OSError:
        z = []
    return "\n".join(z) if z else "noch kein Spielende gemeldet"


def stopp():
    """Daniel 15.11.2026 22:26 "Dein stop kam viel zu spaet ... es sollte instant gehen": EIN Pause-Befehl als Allererstes, erst
    danach Lenker beenden - der wuerde ein stehendes Spiel sonst fortsetzen. Die gemessene Dauer steht in der Antwort."""
    t0 = time.time()
    senden([{"pause": True}])
    dt = time.time() - t0
    weg = lenker_stoppen()
    senden([{"pause": True}])
    return "angehalten nach %.2f s, %d Lenker beendet: %s" % (dt, weg, zustand()["text"])


def zustand_text():
    z = zustand()
    return "%s | %s" % (z["text"], z)


SAMURAI_KI = 16  # SamurAI sitzt auf dem Abt-Platz (aiSwapper abbot -> SamurAI)
STARTTRUPPEN_SOLL = {
    22: 5,
    24: 7,
}  # Typ: Anzahl je SamurAI (B-189, gemessen 15.11. 20:51: 5 Bogen + 7 Speer)


def _laufend_datei():
    return os.path.join(workspace.DATA, "partie_laufend.json")


def freigabe_offen():
    """Daniels Freigabe (data/research/partie_freigabe.json) liegt vor und ist nicht verbraucht? (startsperre.py verbraucht sie)."""
    import json

    try:
        with open(os.path.join(workspace.DATA, "partie_freigabe.json"), encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        return None
    if isinstance(d, dict) and d.get("mode") == "league_batch":
        remaining = d.get("remaining")
        if (
            d.get("authorized_by")
            and not isinstance(remaining, bool)
            and isinstance(remaining, int)
            and remaining > 0
        ):
            return d
        return None
    return d if d.get("daniel") and not d.get("verbraucht") else None


def samurai_spieler(kis):
    """Spielernummern (1-basiert, Reihenfolge der KIs = Spieler 1, 2, ...) der SamurAI-Plaetze."""
    return [
        i + 1
        for i, k in enumerate(int(x) for x in str(kis).split(",") if x.strip())
        if k == SAMURAI_KI
    ]


def lenker_umgebung(umgebung):
    """Kern 158: die set-Zeilen fuer den Lenker - alle Variablen SAMURAI_* des Aufrufers (WMI startet den Lenker mit frischer Umgebung)."""
    return ["set %s=%s" % (k, v) for k, v in sorted(umgebung.items()) if k.startswith("SAMURAI_")]


def partie(karte, kis, teams="", plaetze="", art="1", gold="3", aufstellung="lobby_wie_partie34"):
    """Ganzer Weg bis Takt 1: aufstellen, mit Daniels Freigabe starten, bei Takt 1 halten. Ohne Freigabe bleibt die Lobby stehen.
    Danach (nach Daniels Ja): shc losspielen."""
    import json

    t0 = time.time()
    alte = (
        lenker_stoppen()
    )  # Konsistenz (Daniel 21:50): jeder Start beginnt ohne Lenker einer frueheren Partie
    text = aufstellen(karte, kis, teams, plaetze, art, gold)
    sp = samurai_spieler(kis)
    if not freigabe_offen():
        return (
            "%s | KEINE offene Freigabe in data/research/partie_freigabe.json - Daniel fragen, dann: shc starten"
            % text
        )
    s = starten()
    with open(_laufend_datei(), "w", encoding="utf-8") as f:
        json.dump(
            {
                "karte": karte,
                "kis": kis,
                "teams": teams,
                "samurai": sp,
                "aufstellung": aufstellung,
                "zeit": time.strftime("%Y-%m-%d %H:%M:%S"),
            },
            f,
            ensure_ascii=False,
        )
    warnung = (
        " | ACHTUNG: %d SamurAI - der Lenker kennt noch keine Verbuendeten (Modulzuordnung Teil 6)"
        % len(sp)
        if len(sp) > 1
        else ""
    )
    # Daniel 15.11. 21:49 "das spiel auch wirklich starten ... es muss sofort samurai uebernehmen": kein Halt mehr bei Takt 1 -
    # die Freigabe gilt fuer den Start, losspielen laeuft gleich weiter (Lenker uebernehmen, dann laeuft das Spiel)
    los = losspielen()
    return "%s | %s | %s in %.1f s | SamurAI auf Spieler %s%s%s" % (
        text,
        s,
        los,
        time.time() - t0,
        sp,
        warnung,
        " | %d alte Lenker beendet" % alte if alte else "",
    )


def _lebt(pid):
    r = subprocess.run(
        ["tasklist", "/FI", "PID eq %d" % pid, "/NH"],
        capture_output=True,
        text=True,
        encoding="cp850",
        errors="replace",
    )
    return str(pid) in (r.stdout or "")


def _starte_lenker(sp, stempel, aufstellung):
    """Lenker ueber WMI starten: ein Kind dieses Prozesses endet mit dem Befehl, der es gestartet hat (gemessen 22:09, Lenker stand ab
    Takt 9092 still; Loesen aus der Umgebung verweigert Windows). Gibt die Prozessnummer der cmd-Huelle (taskkill /T trifft den Lenker mit)."""
    aus = os.path.join(workspace.DATA, "partie_%s_lenker_sp%d.txt" % (stempel, sp))
    huelle = os.path.join(workspace.DATA, "partie_%s_lenker_sp%d.cmd" % (stempel, sp))
    with open(huelle, "w", encoding="ascii") as f:
        zeilen = [
            "@echo off",
            "set SHC_INSTANZ=%s" % os.environ.get("SHC_INSTANZ", "team-liga"),
            "set SHC_SPIELER=%d" % sp,
            "set SHC_PARTNER=ja",
            "set PYTHONPATH=%s" % os.path.join(workspace.ROOT, "src"),
        ]
        # Kern 143 (Messlauf 134, 22.11.2026 22:00: die Umgebungsvariable kam beim Lenker nicht an - WMI startet ihn mit frischer Umgebung,
        # nur was hier steht, gilt): der Messlauf-Schalter des Rechenzeit-Waechters wird durchgereicht, wenn der Aufrufer ihn gesetzt hat
        # Kern 158 (23.11.2026 22:24: ganze 1v2-Partie hielt bei Takt 911, obwohl SAMURAI_HALT_NUR_MELDEN=1 gesetzt war - diese Liste kannte
        # nur die Rechenzeit-Variable): JEDE Umgebungsvariable SAMURAI_* des Aufrufers geht an den Lenker, an einer Stelle
        zeilen += lenker_umgebung(os.environ)
        zeilen += [
            '"%s" -u -m selfaware.runtime.live.erstes_spiel aufstellung=%s > "%s" 2>&1'
            % (sys.executable, aufstellung, aus),
            # Probe 13 (16.11.2026 22:20:37): der Lenker endete mitten in der Partie, die Mitschrift zeigt nur "^C" - wer ihn beendet,
            # steht so wenigstens mit dem Rueckgabewert drin (-1073741510 = Strg+C, 1 = taskkill /F)
            'echo LENKER-ENDE Rueckgabe %%ERRORLEVEL%% >> "%s"' % aus,
        ]
        f.write("".join(z + chr(13) + chr(10) for z in zeilen))
    # 16.11.2026 22:35 (Probe 13 und 13b: der Lenker endete mit "^C" bzw. schrieb keine Zeile): die Konsole des Lenkers ist unsichtbar
    # (ShowWindow 0) - ein sichtbares Konsolenfenster laesst sich schliessen oder bekommt Strg+C, beides beendet den Lenker
    befehl = (
        "$si = New-CimInstance -ClassName Win32_ProcessStartup -ClientOnly -Property @{ShowWindow=[uint16]0}; "
        "(Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{CommandLine='cmd /c \"%s\"'; "
        "CurrentDirectory='%s'; ProcessStartupInformation=$si}).ProcessId"
        % (huelle, workspace.ROOT)
    )
    r = subprocess.run(
        ["powershell", "-NoProfile", "-Command", befehl],
        capture_output=True,
        text=True,
        encoding="cp850",
        errors="replace",
    )
    try:
        return int(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        raise Fehler(
            "Lenker fuer Spieler %d nicht gestartet: %s" % (sp, (r.stderr or r.stdout)[-200:])
        ) from None


def lenker_stoppen():
    """Lenker einer frueheren Partie (PIDs in partie_laufend.json) beenden und nachsehen, dass sie weg sind. Gibt ihre Zahl."""
    import json

    try:
        with open(_laufend_datei(), encoding="utf-8") as f:
            pids = json.load(f).get("lenker_pids", [])
    except (OSError, ValueError):
        return 0
    weg = 0
    for pid in pids:
        r = subprocess.run(
            ["taskkill", "/PID", str(pid), "/T", "/F"],
            capture_output=True,
            text=True,
            encoding="cp850",
            errors="replace",
        )
        weg += r.returncode == 0
    for pid in pids:
        r = subprocess.run(
            ["tasklist", "/FI", "PID eq %d" % pid, "/NH"],
            capture_output=True,
            text=True,
            encoding="cp850",
            errors="replace",
        )
        if str(pid) in r.stdout:
            raise Fehler("Lenker %d laeuft nach dem Beenden noch" % pid)
    return weg


def einheiten_zaehlen():
    """{(besitzer, typ): anzahl} aller lebenden Einheiten (logik.lua einheitenroh). Die Liste gilt nur als vollstaendig, wenn
    nach ihrer Kopfzeile ("ROH:") die Quittung der Bruecke steht - sie ist die letzte Zeile eines Befehls. Ohne sie Fehler
    statt einer zu kleinen Zahl. (Die Bruecke quittiert das Paket, nicht den einzelnen Befehl darin: gemessen 23.12.2026.)"""
    lines = senden([{"einheitenroh": 2500, "player": 1}])
    head = next((i for i, line in enumerate(lines) if "ROH:" in line), None)
    if head is None or not any("QUITTUNG" in line for line in lines[head:]):
        raise Fehler(
            "Einheitenliste unvollstaendig: Kopfzeile oder Quittung der Bruecke fehlt (%d Zeilen)"
            % len(lines)
        )
    zaehl = {}
    for zeile in lines[head:]:
        m = re.search(r"\]\s*zustand=(-?\d+) typ=(\d+) owner=(\d+)", zeile)
        if m:
            k = (int(m.group(3)), int(m.group(2)))
            zaehl[k] = zaehl.get(k, 0) + 1
    return zaehl


# Daniel 23.11.2026 22:27 "das ist nicht speed 100 bitte fixe beides": das Spiel startet von selbst mit Tempo 200 (gemessen 24.11. 19:44:
# kein TEMPO-Befehl vor dem eigenen im ucp3.log, Takt 5,3 ms) - jede Partie setzt es nach der Uebernahme und prueft die Quittung
TEMPO_SOLL = int(os.environ.get("SAMURAI_TEMPO", "100"))


def tempo_setzen(soll=None, spieler=1):
    """Tempo setzen; die Modul-Zeile 'TEMPO: alt -> soll' steht in der Antwort (sie kommt vor der Quittung), ohne sie: Fehler.
    Nur in einer Partie oder im Editor: im Menue nimmt die Bruecke den Befehl nicht an (gemessen 23.12.2026) - dann sofort
    Fehler, statt die Obergrenze des Kanals abzusitzen."""
    soll = TEMPO_SOLL if soll is None else soll
    z = zustand()
    if z.get("ansicht") not in (IN_PARTIE, EDITOR):
        raise Fehler("Tempo geht nur in einer Partie oder im Editor (jetzt: %s)" % z.get("text"))
    zeilen = _kanal().sende({"player": spieler, "tempo": soll})
    t = " ".join(z for z in zeilen if "TEMPO" in z)
    if not re.search(r"TEMPO: \d+ -> %d\b" % soll, t):
        raise Fehler(
            "Tempo %d nicht bestaetigt (Antwort: %s)" % (soll, t[:200] or "keine TEMPO-Zeile")
        )
    return t


# Daniel 24.11.2026 19:57 "ich kann nicht auf die krone klicken ... wuerde gerne sehen wie viel geld unsere ki hat bzw. wie als wuerde ich
# sie spielen": im Lobby-Spiel ist der Mensch kein Spieler, "ich" (currentPlayerSlotID, Wissensstand 13i) steht auf 0 (gelesen 19:57).
# Die Befehle der Lenker tragen ihren Absender selbst (ABSENDER beim Laden eingebaut), darum aendert "ich" nur die Ansicht des Menschen.
ICH_ADRESSE = 0x01A275DC


def ansicht_als(spieler):
    """'ich' auf den Platz eines SamurAI stellen (Krone, Gold, Anzeigen wie beim Spielen) und zuruecklesen; Rueckweg: ansicht_als(0)."""
    senden([{"poke": ICH_ADRESSE, "wert": int(spieler)}])
    ist = lesen([(ICH_ADRESSE, 1)]).get(ICH_ADRESSE, [None])[0]
    if ist != int(spieler):
        raise Fehler("Ansicht als Spieler %s nicht gesetzt (gelesen %s)" % (spieler, ist))
    return "Ansicht als Spieler %d" % ist


def losspielen(pruef_takt="410"):
    """Nach Daniels Ja: je SamurAI-Platz einen Lenker starten (Aufstellung aus partie), bis pruef_takt laufen lassen, die Starttruppen
    je SamurAI zaehlen; stimmen sie, weiterspielen - sonst anhalten und die Lenker beenden (Daniel 15.11. 20:23: vor dem Spiel messen)."""
    import json

    with open(_laufend_datei(), encoding="utf-8") as f:
        lauf = json.load(f)
    B = _kanal()
    B.PARTNER = True  # Lenker und Werkzeug teilen sich den Kanal (je Befehl gesperrt)
    B.belege()
    stempel = time.strftime("%Y%m%d_%H%M%S")
    senden([{"tickpause": {"bei": int(pruef_takt)}}], 2.0)
    prozesse = [_starte_lenker(sp, stempel, lauf["aufstellung"]) for sp in lauf["samurai"]]
    lauf["lenker_pids"] = list(prozesse)
    with open(_laufend_datei(), "w", encoding="utf-8") as f:
        json.dump(lauf, f, ensure_ascii=False)
    # Erst laufen lassen, wenn JEDER Lenker die KI seines Platzes aus hat (Daniel 21:49 "es muss sofort samurai uebernehmen";
    # vorher lief die eingebaute KI bis Takt 438)
    uebernommen = {}
    frist = time.time() + 60
    while len(uebernommen) < len(prozesse) and time.time() < frist:
        for sp in lauf["samurai"]:
            pfad = os.path.join(workspace.DATA, "partie_%s_lenker_sp%d.txt" % (stempel, sp))
            try:
                with open(pfad, encoding="utf-8", errors="replace") as f:
                    m = re.search(
                        r"UEBERNEHMEN: KI von Spieler %d bei Tick (\d+) aus" % sp, f.read()
                    )
            except OSError:
                m = None
            if m:
                uebernommen[sp] = int(m.group(1))
        if not all(_lebt(p) for p in prozesse):
            break
        time.sleep(0.1)
    if len(uebernommen) < len(prozesse):
        lenker_stoppen()
        raise Fehler(
            "Lenker haben nicht uebernommen (gemeldet %s) - Spiel bleibt angehalten, Lenker gestoppt"
            % uebernommen
        )
    try:
        tempo_setzen(spieler=lauf["samurai"][0])
        ansicht_als(lauf["samurai"][0])
    except Fehler:
        lenker_stoppen()
        raise
    senden([{"pause": False}], 2.0)
    ende = time.time() + 180
    z = zustand()
    while not (z.get("tick", 0) >= int(pruef_takt) and z.get("pause") == 1) and time.time() < ende:
        if not all(_lebt(p) for p in prozesse):
            break
        time.sleep(0.5)
        z = zustand()
    zaehl = einheiten_zaehlen()
    ist = {sp: {t: zaehl.get((sp, t), 0) for t in STARTTRUPPEN_SOLL} for sp in lauf["samurai"]}
    falsch = {sp: v for sp, v in ist.items() if v != STARTTRUPPEN_SOLL}
    tot = [sp for sp, p in zip(lauf["samurai"], prozesse, strict=True) if not _lebt(p)]
    if falsch or tot or z.get("tick", 0) < int(pruef_takt):
        lenker_stoppen()
        raise Fehler(
            "ANGEHALTEN bei Takt %s: Starttruppen je SamurAI %s (soll %s), Lenker beendet %s - Lenker gestoppt"
            % (z.get("tick"), ist, STARTTRUPPEN_SOLL, tot)
        )
    senden([{"pause": False}], 2.0)
    return (
        "SamurAI uebernahm bei Takt %s; Partie laeuft ab Takt %d: Starttruppen stimmen %s, Lenker fuer Spieler %s (Mitschrift data/research/partie_%s_lenker_sp*.txt)"
        % (uebernommen, z["tick"], ist, lauf["samurai"], stempel)
    )


BEFEHLE = {
    "zustand": zustand_text,
    "pruefe": health,
    "start": start,
    "menue": menue,
    "beenden": close_game,
    "karten": karten,
    "aufstellen": aufstellen,
    "starten": starten,
    "speichern": speichern,
    "laden": laden,
    "editor": editor,
    "setze": setze,
    "spielende": spielende,
    "partie": partie,
    "stopp": stopp,
    "losspielen": losspielen,
}


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if not argv or argv[0] not in BEFEHLE:
        print(__doc__)
        return 1
    try:
        args = dict(x.split("=", 1) for x in argv[1:])
    except ValueError:
        print("FEHLER: Angaben als schluessel=wert, z. B. karte=Cyclades", flush=True)
        return 1
    B = share_channel()
    # Immer als Partner (je Befehl gesperrt): ein shc-Aufruf neben einem laufenden Lenker darf ihm den Kanal nicht wegnehmen -
    # gemessen 15.11. 21:50: 'shc zustand' belegte den Kanal, der Lenker brach mit KANAL BELEGT ab, SamurAI stand still
    try:
        print("OK:", BEFEHLE[argv[0]](**args), flush=True)
        return 0
    except Fehler as e:
        print("FEHLER:", e, flush=True)
        return 1
    except Exception as e:  # auch Unerwartetes laut melden, nie still
        print("FEHLER: %s: %s | Zustand jetzt: %s" % (type(e).__name__, e, zustand()), flush=True)
        return 1
    finally:
        B.freigeben()


if __name__ == "__main__":
    sys.exit(main())
