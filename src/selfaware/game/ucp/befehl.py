# -*- coding: utf-8 -*-
"""Einen Befehl an unser Modul schicken und die Antwort aus dem Log lesen.

Die Nummern-Regel ist fest eingebaut (Meilenstein M2.03): Das Modul
ueberspringt jeden Befehl, dessen 'id' es schon kennt. Darum vergibt dieses
Werkzeug jede Nummer nur einmal - stetig steigend ueber alle Laeufe hinweg,
die letzte vergebene steht in .letzte_id beim Befehlskanal des Spiels (CHANNEL).

Aufruf:    uv run python -m selfaware.game.ucp.befehl '<json>' [wartesekunden]
Beispiel:  uv run python -m selfaware.game.ucp.befehl '{"player": 1, "tempo": 90}' 3
Als Baustein:  from befehl import sende; zeilen = sende({"zeit": True})

Spielinstanzen (05.10.2026, seit 15.11.2026 mit Namen): SHC_INSTANZ waehlt die Instanz nach Name oder Nummer aus EINER Liste,
VillageStudio/lib/instanzen.json (gelesen von game/ucp/instanzen.py) - "team-liga" (Nummer 2, SamurAI spielen und testen) mit
eigener befehl.json, eigenem ucp3.log, eigener Kanalsperre (.lauf2) und eigenem Nummernzaehler (.letzte_id2), "steam" (Nummer 1,
Steams Ordner). Ohne Angabe gilt "vorgabe" aus der Liste (team-liga, B-197). Andere Werkzeuge nehmen SPIEL und ABZUG von hier,
nie einen eigenen Pfad - sonst liest ein Lauf still die Lagebilder einer anderen Instanz.
"""

import io, json, os, re, sys, time

from selfaware.game.ucp import instanzen as _instanzen

# B-192 (15.11.2026): SHC_SPIELORDNER ersetzt den Spielordner - nur fuer Tests auf Rechnern ohne Spiel (CI auf GitHub, siehe
# tests/conftest.py); der echte Ablauf setzt es nie, dort bricht ein fehlender Ordner weiter sofort ab.
if os.environ.get("SHC_SPIELORDNER"):
    _ROH = os.environ.get("SHC_INSTANZ", "").strip()
    INSTANZ, INSTANZ_NAME, SPIEL = (int(_ROH) if _ROH.isdigit() else 2), "ersatz", os.environ["SHC_SPIELORDNER"]
else:
    _E = _instanzen.eintrag()                      # Name oder Nummer aus SHC_INSTANZ, sonst "vorgabe"; Archiv bricht ab
    INSTANZ, INSTANZ_NAME, SPIEL = int(_E["nummer"]), _E["name"], _instanzen.spielordner(_E)
if not os.path.isdir(SPIEL):
    raise RuntimeError("Instanz %s (%d) gibt es nicht: %s" % (INSTANZ_NAME, INSTANZ, SPIEL))
_ENDUNG = "" if INSTANZ == 1 else str(INSTANZ)
BEFEHL = os.path.join(SPIEL, "ucp", "villagestudio", "befehl.json")
LOG    = os.path.join(SPIEL, "ucp3.log")
# S172 (15.11.2026): das Modul, das die Befehlsdatei liest, heisst je Instanz villagestudio oder selfaware-runtime (Instanz 5, seit
# Partie 34 auch Instanz 2) - seine Antwortzeilen tragen den Modulnamen; beide zaehlen
MODUL_NAMEN = ("villagestudio", "selfaware-runtime")
# 19.10.2026 (1v1, Selfaware gegen sich selbst): SHC_SPIELER waehlt den Spieler dieses Prozesses - jeder Befehl traegt dann
# "player" = SPIELER (das Modul stellt den Platz je Befehl um, logik.lua 19.10.), Abzuege (Lagebild, Gebaeude, Karten)
# kommen in einen eigenen Ordner abzug_sp<N>. SHC_PARTNER=ja: zwei Lenker teilen sich den Kanal - statt der Sperre fuer
# den ganzen Lauf eine kurze Sperre je Befehl (Schreiben bis zur eigenen Quittung).
_SP = os.environ.get("SHC_SPIELER", "").strip() or "1"
if not _SP.isdigit() or not 1 <= int(_SP) <= 8:
    raise RuntimeError("SHC_SPIELER=%r ist keine Spielernummer (1-8)" % _SP)
SPIELER = int(_SP)
PARTNER = os.environ.get("SHC_PARTNER", "").strip().lower() in ("ja", "1", "true")
# B-182 Kettenpruefung je Befehl (micro/chain_audit.py): Funktionen, die jeden Befehl sehen, der wirklich hinausgeht (nach der
# Lord-Sperre). Ein Fehler eines Beobachters haelt nie einen Befehl auf
BEOBACHTER = []
ABZUG  = os.path.join(SPIEL, "ucp", "villagestudio", "abzug" if SPIELER == 1 else "abzug_sp%d" % SPIELER)
if SPIELER != 1:
    os.makedirs(ABZUG, exist_ok=True)      # das Modul legt keine Ordner an
# What belongs to the channel lies beside it, in the game's folder: the last number given, the lock around giving one, the lock
# around sending, the note of who uses the channel. Until 26.12.2026 they lay in the state folder of the checkout, so two
# programs from two checkouts did not see each other (#382)
CHANNEL = os.path.dirname(BEFEHL)
# 18.10. (1v1-Lauf 1018a): je Spieler ein eigener Merker - im gemeinsamen las ein Lenker die kleinere Nummer des anderen und
# vergab eigene Nummern doppelt (Gegenprobe ids_pruefen: 5.754 doppelte von 6.000)
MERKER = os.path.join(CHANNEL, '.letzte_id' + _ENDUNG + ('' if SPIELER == 1 else '_sp%d' % SPIELER))
NUMBER_LOCK = MERKER + '.lock'                       # held while a number is given out (new_ids)
SENDE  = os.path.join(CHANNEL, '.sende' + _ENDUNG)   # Sperre je Befehl (PARTNER)


_LETZTE = 0


def neue_id():
    """Befehlsnummer. 18.10. (1v1-Lauf 1018a): beide Lenker zaehlten im selben Merker ohne Sperre hoch - gleiche Nummern,
    das Modul hielt den zweiten Befehl fuer "schon erledigt" und antwortete nicht (Spieler 1: Spieltakt None, Absturz).
    Jetzt hat jeder Spieler eigene Nummern (Rest SPIELER beim Teilen durch 8, eigener Merker) - steigend und nie dieselbe.
    26.12.2026 (#382): two programs that send for the SAME player (SamurAI's program and the driver of a probe match) read
    the same last number at the same moment and gave the next one out twice. The module took the driver's "go on" for done
    and the match stood for 4 min 46 s. Now the number is read and written under a lock: whoever comes second sees the
    number of the first."""
    return new_ids(1)[0]


def new_ids(count):
    """So many numbers at once, for a list of commands: the lock and the file are needed once, not once for each (a number
    alone costs about 5 ms, measured 26.12.2026)."""
    global _LETZTE
    if count < 1:
        return []
    os.makedirs(os.path.dirname(MERKER), exist_ok=True)
    _sperren(NUMBER_LOCK)
    try:
        try:
            with io.open(MERKER) as f:
                letzte = int(f.read().strip())
        except (OSError, ValueError):
            letzte = 0
        nummer = max(int(time.time()) * 8, letzte + 1, _LETZTE + 1)
        nummer += (SPIELER - nummer) % 8
        numbers = [nummer + 8 * n for n in range(count)]
        _LETZTE = numbers[-1]
        with io.open(MERKER, "w") as f:
            f.write(str(numbers[-1]))
    finally:
        _entsperren(NUMBER_LOCK)
    return numbers


STRENG = False   # True (z. B. im Lenker): Modulfehler in der Antwort brechen sofort laut ab (Daniel 23:48)
# Lua-Fehler meldet das Modul als "logik: <ort>:<zeile>: <text>" (pcall), eine Befehlsliste mit
# "logik: <gut> von <alle> Befehlen ausgefuehrt" - weniger gut als alle heisst: mindestens einer ist gescheitert.
# Anlass 04.10.2026: eine globale Variable liess jeden Angriffsbefehl scheitern, vier Partien lang unbemerkt.
LUA_FEHLER = re.compile(r"logik: .*:\d+: ")
BILANZ = re.compile(r"logik: (\d+) von (\d+) Befehlen ausgefuehrt")

def pruefe(zeilen):
    for z in zeilen:
        b = BILANZ.search(z)
        if LUA_FEHLER.search(z) or (b and int(b.group(1)) < int(b.group(2))):
            raise RuntimeError("MODULFEHLER (Antwort des Moduls): " + z[:240])
    return zeilen

LAUF = os.path.join(CHANNEL, '.lauf' + _ENDUNG)   # Kanal belegt: "<pid>" - der Lenker frischt sie je Runde auf; je Instanz eine

def belege():
    """Der Lenker meldet sich als Besitzer des Kanals (je Runde aufrufen). 05.10.: eine Nebenabfrage aus einem zweiten
    Prozess lief mitten in Partie 9f in den Kanal - zwei Schreiber auf befehl.json verlieren Befehle. 19.10.: mit PARTNER
    "<pid> partner" - ein zweiter Lenker mit PARTNER darf dann mitsenden (Sperre je Befehl, _sperren)."""
    os.makedirs(os.path.dirname(LAUF), exist_ok=True)
    io.open(LAUF, "w").write(str(os.getpid()) + (" partner" if PARTNER else ""))

def freigeben():
    """Gibt die eigene Meldung wieder frei - auch die als Partner ("<pid> partner"). 23.12.2026: die blieb liegen, und
    wer danach ohne Partner-Modus sendete, bekam KANAL BELEGT (gemessen: jeder shc-Aufruf sperrte so SamurAIs Starter
    und eine Abfrage aus einem zweiten Prozess aus)."""
    try:
        if io.open(LAUF).read().split()[:1] == [str(os.getpid())]:
            os.remove(LAUF)
    except OSError:
        pass

def _kanal_frei():
    try:
        pid = io.open(LAUF).read().strip()
        alter = time.time() - os.path.getmtime(LAUF)
    except OSError:
        return
    if not pid.split():
        return                                 # 18.10. (1v1-Lauf 1018c): der andere Lenker schreibt die Meldung gerade neu (leer) - IndexError
    if PARTNER and pid.endswith(" partner"):
        return                                 # 19.10.: zwei Lenker im 1v1 - die Sperre je Befehl regelt den Zugriff
    if pid.split()[0] != str(os.getpid()) and alter < 15:
        raise RuntimeError("KANAL BELEGT: ein Lauf (Prozess %s) benutzt den Befehlskanal von Instanz %d gerade (vor %.0f s gemeldet)" % (pid, INSTANZ, alter))

def _sperren(lock=None):
    """19.10. (PARTNER): exklusive Sperrdatei je Befehl - verwaist (aelter als 8 s) wird sie entfernt. Ohne Angabe SENDE."""
    lock = lock or SENDE
    os.makedirs(os.path.dirname(lock), exist_ok=True)
    ende = time.time() + 30
    while True:
        try:
            fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(fd, str(os.getpid()).encode())
            os.close(fd)
            return
        except (FileExistsError, PermissionError):
            # 19.10. (1v1-Probe 2): unter Windows meldet O_EXCL "Zugriff verweigert", solange der andere Prozess die Datei
            # gerade loescht - das heisst dasselbe wie "belegt"
            try:
                if time.time() - os.path.getmtime(lock) > 8:
                    os.remove(lock)
            except OSError:
                pass
            if time.time() > ende:
                raise RuntimeError("SENDESPERRE: %s seit 30 s belegt" % lock)
            time.sleep(0.005)


def _entsperren(lock=None):
    try:
        os.remove(lock or SENDE)
    except OSError:
        pass


def _als_spieler(befehl):
    """19.10.: jeder Befehl (und jeder Eintrag einer Befehlsliste) mit "player" wirkt fuer SPIELER."""
    if SPIELER == 1:
        return befehl
    b = dict(befehl)
    if "player" in b:
        b["player"] = SPIELER
    if isinstance(b.get("befehle"), list):
        b["befehle"] = [dict(c, player=SPIELER) if isinstance(c, dict) and "player" in c else c for c in b["befehle"]]
    return b


def sende(befehl, warte=3.0, bis=None):
    """Schickt den Befehl (dict) und gibt die neuen Modul-Logzeilen zurueck.
    bis = Text, auf den gewartet wird (alle 20 ms nachsehen, hoechstens <warte> s) - statt fest zu warten
    (04.10.2026: feste Wartezeit machte eine Lenker-Runde 1,1 s lang)."""
    _kanal_frei()
    # Lord-Sperre fuer jeden Befehlsweg (lordschutz.py; Daniels Regeln 11.10. 16:11 und 16:41)
    import selfaware.execution.lordschutz as lordschutz
    befehl, meld = lordschutz.filtern(befehl)
    for m in meld:
        print(m, flush=True)
    if befehl is None:
        return meld
    # B-182 (Daniel 13.11.: "Ja, abstellen", S118): kein zweiter gleicher Angriff an eine Einheit, die schon gegen das Ziel kaempft
    import selfaware.execution.kampfschutz as kampfschutz
    befehl, meld_k = kampfschutz.filtern(befehl)
    for m in meld_k:
        print(m, flush=True)
    if befehl is None:
        return meld + meld_k
    # S169 (Daniel 15.11.2026 11:44 "mach daraus keine Disziplin"): ein Gefecht per Befehl nur mit Daniels abgelegter Aufstellung
    import selfaware.execution.startsperre as startsperre
    befehl, meld_s = startsperre.filtern(befehl)
    for m in meld_s:
        print(m, flush=True)
    if befehl is None:
        return meld + meld_k + meld_s
    for beobachter in BEOBACHTER:
        try:
            beobachter(befehl)
        except Exception:
            pass
    befehl = _als_spieler(dict(befehl))
    befehl["id"] = neue_id()
    if PARTNER:
        _sperren()
        # 19.10.: mit Partner immer auf die EIGENE Quittung warten - sonst schreibt der andere Lenker befehl.json, bevor das
        # Modul diesen Befehl gelesen hat (die Quittung ist die letzte Zeile eines Befehls, nach allen Antwortzeilen)
        bis = "QUITTUNG %s" % befehl["id"]
    try:
        vorher = os.path.getsize(LOG)
        io.open(BEFEHL, "wb").write(json.dumps(befehl).encode("utf-8"))
        if bis is None:
            # Daniel 05.10. 23:01: "loesch das feste Zeit-Warten - Sekunden sind Killer". Die Logik quittiert jeden Befehl mit
            # "QUITTUNG <id>" (gleicher Tick); warte ist nur noch die Notbremse, falls keine Quittung kommt (z. B. Hauptmenue).
            bis = "QUITTUNG %s" % befehl["id"]
        # 19.10. (1v1-Probe 2: "keine Antwort auf peek" - der andere Lenker hielt das Modul mit einer Karte mehrere Sekunden)
        ende = time.time() + (max(warte, 20.0) if PARTNER else warte)
        while time.time() < ende:
            time.sleep(0.02)
            if os.path.getsize(LOG) > vorher:
                with io.open(LOG, encoding="utf-8", errors="replace") as f:
                    f.seek(vorher)
                    if bis in f.read():
                        break
        with io.open(LOG, encoding="utf-8", errors="replace") as f:
            f.seek(vorher)
            neu = f.read()
    finally:
        if PARTNER:
            _entsperren()
    zeilen = [z.split("| ", 1)[-1].strip() for z in neu.splitlines()
              if any(m in z for m in MODUL_NAMEN) and "ZUSTAND" not in z]
    eintraege = einheiten_eintraege(befehl, zeilen)
    for z in _als_zeilen(eintraege):
        print(z, flush=True)
    # Daniel 17.11.2026 17:52 (Befehlsbuch, docs/plans/Plan_Befehlsbuch.md): jeder Befehl an Einheiten auch maschinenlesbar, mit Quelle
    from selfaware.telemetry import befehlsbuch
    befehlsbuch.channel(eintraege)
    return pruefe(zeilen) if STRENG else zeilen


NO_GAME_ACTION = {"peek", "worte", "beenden", "id"}


def put_down(commands):
    """Write a list of commands with fresh numbers and come back at once; the last number is returned. The bridge answers
    it with "QUITTUNG <number>". For callers that learn the outcome in another way than by this channel's look at the log
    (shc.close_game sleeps until the game's process is gone). Only for commands that are no game action - a state question
    or closing the game; everything else goes through sende() and its guards. The observers see it like every command."""
    other = [k for c in commands for k in c if k not in NO_GAME_ACTION]
    if other:
        raise RuntimeError("put_down takes only state questions and 'beenden', not: %s" % ", ".join(sorted(set(other))))
    packet = {"befehle": [dict(c, id=neue_id()) for c in commands], "id": neue_id()}
    for beobachter in BEOBACHTER:
        try:
            beobachter(packet)
        except Exception:
            pass
    io.open(BEFEHL, "wb").write(json.dumps(packet).encode("utf-8"))
    return packet["id"]


AUSGEFUEHRT = re.compile(r"(ANGRIFF|HALTEN) Tick (\d+): (\d+) Einheiten")


def einheiten_zeilen(befehl, zeilen):
    """Je Befehl an Einheiten eine Zeile mit ihren Nummern (Daniel 14.11.2026 00:12 "Ja, Nummern" - das Protokoll des Spielmoduls nennt
    nur die Zahl der Einheiten; Partie 5 und 12: ein Befehl an eine laufende Einheit griff nicht, S136). Die Takte der Ausfuehrung
    stehen in den Antwortzeilen des Moduls ("ANGRIFF Tick N: k Einheiten"), in derselben Reihenfolge wie die Befehle."""
    return _als_zeilen(einheiten_eintraege(befehl, zeilen))


def _als_zeilen(eintraege):
    return ["BEFEHL Tick %s %s %s an %s Einheiten: %s" % (e["t"], e["befehl"], json.dumps(e["ziel"], separators=(",", ":")), e["anzahl"],
                                                          e["einheiten"]) for e in eintraege]


def einheiten_eintraege(befehl, zeilen):
    """Dieselbe Zuordnung wie einheiten_zeilen, als dicts: {t, befehl, ziel, anzahl, einheiten} - die eine Quelle fuer die BEFEHL-Zeile
    und das Befehlsbuch (17.11.2026, telemetry/befehlsbuch.py)."""
    cmds = befehl.get("befehle") if isinstance(befehl, dict) and "befehle" in befehl else [befehl]
    takte = {"ANGRIFF": [], "HALTEN": []}
    for z in zeilen:
        m = AUSGEFUEHRT.search(z)
        if m:
            takte[m.group(1)].append((m.group(2), m.group(3)))
    aus = []
    for c in cmds or ():
        if not isinstance(c, dict):
            continue
        for art, schluessel in (("angriff", "einheiten"), ("halten", "nr")):
            inhalt = c.get(art)
            if not isinstance(inhalt, dict) or not inhalt.get(schluessel):
                continue
            ziel = {k: v for k, v in inhalt.items() if k != schluessel}
            t = takte[art.upper()].pop(0) if takte[art.upper()] else ("?", "?")
            nummern = inhalt[schluessel] if isinstance(inhalt[schluessel], list) else [inhalt[schluessel]]
            aus.append({"t": t[0], "befehl": art, "ziel": ziel, "anzahl": t[1], "einheiten": sorted(nummern)})
    return aus


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__); sys.exit(2)
    zeilen = sende(json.loads(sys.argv[1]), float(sys.argv[2]) if len(sys.argv) > 2 else 3.0)
    for z in zeilen:
        print(z)
    if not zeilen:
        print("(keine Antwort im Log)")
        sys.exit(1)
