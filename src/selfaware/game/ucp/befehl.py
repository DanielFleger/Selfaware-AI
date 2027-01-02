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

import contextlib
import ctypes
import io
import json
import os
import re
import sys
import threading
import time
import types
from contextvars import ContextVar
from ctypes import wintypes

from selfaware.game.ucp import instanzen as _instanzen
from selfaware.game.ucp.shared_file import Growing, open_shared

_VERIFIED_MAP: ContextVar[str | None] = ContextVar("befehl_verified_map", default=None)


@contextlib.contextmanager
def verified_map(name):
    """Scope an explicitly verified lobby map name for startsperre during shc.starten()."""
    token = _VERIFIED_MAP.set(name)
    try:
        yield
    finally:
        _VERIFIED_MAP.reset(token)


# B-192 (15.11.2026): SHC_SPIELORDNER ersetzt den Spielordner - nur fuer Tests auf Rechnern ohne Spiel (CI auf GitHub, siehe
# tests/conftest.py); der echte Ablauf setzt es nie, dort bricht ein fehlender Ordner weiter sofort ab.
if os.environ.get("SHC_SPIELORDNER"):
    _ROH = os.environ.get("SHC_INSTANZ", "").strip()
    INSTANZ, INSTANZ_NAME, SPIEL = (
        (int(_ROH) if _ROH.isdigit() else 2),
        "ersatz",
        os.environ["SHC_SPIELORDNER"],
    )
else:
    _E = _instanzen.eintrag()  # Name oder Nummer aus SHC_INSTANZ, sonst "vorgabe"; Archiv bricht ab
    INSTANZ, INSTANZ_NAME, SPIEL = int(_E["nummer"]), _E["name"], _instanzen.spielordner(_E)
if not os.path.isdir(SPIEL):
    raise RuntimeError("Instanz %s (%d) gibt es nicht: %s" % (INSTANZ_NAME, INSTANZ, SPIEL))
_ENDUNG = "" if INSTANZ == 1 else str(INSTANZ)
BEFEHL = os.path.join(SPIEL, "ucp", "villagestudio", "befehl.json")
LOG = os.path.join(SPIEL, "ucp3.log")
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
# Where the notes of this channel go - what a guard says about a command, the numbers of the units it reached: the screen (None), or
# an open file. A redirected screen would be redirected for every thread of the program (27.12.2026, #387)
OUT = None
ABZUG = os.path.join(
    SPIEL, "ucp", "villagestudio", "abzug" if SPIELER == 1 else "abzug_sp%d" % SPIELER
)
if SPIELER != 1:
    os.makedirs(ABZUG, exist_ok=True)  # das Modul legt keine Ordner an
# What belongs to the channel lies beside it, in the game's folder: the last number given, the lock around giving one, the lock
# around sending, the note of who uses the channel. Until 26.12.2026 they lay in the state folder of the checkout, so two
# programs from two checkouts did not see each other (#382)
CHANNEL = os.path.dirname(BEFEHL)
# 18.10. (1v1-Lauf 1018a): je Spieler ein eigener Merker - im gemeinsamen las ein Lenker die kleinere Nummer des anderen und
# vergab eigene Nummern doppelt (Gegenprobe ids_pruefen: 5.754 doppelte von 6.000)
MERKER = os.path.join(CHANNEL, ".letzte_id" + _ENDUNG + ("" if SPIELER == 1 else "_sp%d" % SPIELER))
NUMBER_LOCK = MERKER + ".lock"  # held while a number is given out (new_ids)
SENDE = os.path.join(CHANNEL, ".sende" + _ENDUNG)  # Sperre je Befehl (PARTNER)


_LETZTE = 0
_LOCK = threading.Lock()
_GUARDS = None
_KERNEL = None
_DYNAMIC_CHANNEL_ATTRS = frozenset(
    {
        "INSTANZ",
        "INSTANZ_NAME",
        "SPIEL",
        "BEFEHL",
        "LOG",
        "ABZUG",
        "CHANNEL",
        "MERKER",
        "NUMBER_LOCK",
        "SENDE",
        "LAUF",
    }
)


def _current_env_key():
    return (
        os.environ.get("SHC_SPIELORDNER", "").strip(),
        os.environ.get("SHC_INSTANZ", "").strip(),
        os.environ.get("SHC_SPIELER", "").strip() or "1",
        os.environ.get("SHC_PARTNER", "").strip().lower(),
        getattr(_instanzen, "LISTE", ""),
    )


def _resolve_channel_binding():
    env_dir = os.environ.get("SHC_SPIELORDNER", "").strip()
    env_inst = os.environ.get("SHC_INSTANZ", "").strip()
    if env_dir:
        inst_num = int(env_inst) if env_inst.isdigit() else 2
        inst_name = "ersatz"
        game_dir = env_dir
    else:
        entry = _instanzen.eintrag()
        inst_num = int(entry["nummer"])
        inst_name = entry["name"]
        game_dir = _instanzen.spielordner(entry)
    if not os.path.isdir(game_dir):
        raise RuntimeError("Instanz %s (%d) gibt es nicht: %s" % (inst_name, inst_num, game_dir))
    player_raw = os.environ.get("SHC_SPIELER", "").strip() or "1"
    if not player_raw.isdigit() or not 1 <= int(player_raw) <= 8:
        raise RuntimeError("SHC_SPIELER=%r ist keine Spielernummer (1-8)" % player_raw)
    player_num = int(player_raw)
    partner_flag = os.environ.get("SHC_PARTNER", "").strip().lower() in ("ja", "1", "true")
    return inst_num, inst_name, game_dir, player_num, partner_flag


_BOUND_ENV_KEY = _current_env_key()
_BOUND_ROOT_KEY = (
    os.path.normcase(os.path.normpath(os.path.abspath(SPIEL))),
    INSTANZ,
    SPIELER,
)


def refresh_channel_root(force=False):
    """Rebind module channel paths whenever SHC_SPIELORDNER / SHC_INSTANZ / registry root changes."""
    global INSTANZ, INSTANZ_NAME, SPIEL, _ENDUNG, BEFEHL, LOG, SPIELER, PARTNER
    global ABZUG, CHANNEL, MERKER, NUMBER_LOCK, SENDE, LAUF
    global _LETZTE, _FETCHED, _NOTE, _LOG, _BOUND_ENV_KEY, _BOUND_ROOT_KEY

    env_key = _current_env_key()
    if not force and env_key == _BOUND_ENV_KEY:
        return False

    inst_num, inst_name, game_dir, player_num, partner_flag = _resolve_channel_binding()
    root_key = (
        os.path.normcase(os.path.normpath(os.path.abspath(game_dir))),
        inst_num,
        player_num,
    )
    prev_partner_env = _BOUND_ENV_KEY[3] if _BOUND_ENV_KEY is not None else ""
    _BOUND_ENV_KEY = env_key
    if env_key[3] != prev_partner_env:
        PARTNER = partner_flag
    if not force and root_key == _BOUND_ROOT_KEY:
        return False

    with _LOCK:
        INSTANZ, INSTANZ_NAME, SPIEL = inst_num, inst_name, game_dir
        _ENDUNG = "" if INSTANZ == 1 else str(INSTANZ)
        BEFEHL = os.path.join(SPIEL, "ucp", "villagestudio", "befehl.json")
        LOG = os.path.join(SPIEL, "ucp3.log")
        SPIELER = player_num
        ABZUG = os.path.join(
            SPIEL, "ucp", "villagestudio", "abzug" if SPIELER == 1 else "abzug_sp%d" % SPIELER
        )
        if SPIELER != 1:
            os.makedirs(ABZUG, exist_ok=True)
        CHANNEL = os.path.dirname(BEFEHL)
        MERKER = os.path.join(
            CHANNEL, ".letzte_id" + _ENDUNG + ("" if SPIELER == 1 else "_sp%d" % SPIELER)
        )
        NUMBER_LOCK = MERKER + ".lock"
        SENDE = os.path.join(CHANNEL, ".sende" + _ENDUNG)
        LAUF = os.path.join(CHANNEL, ".lauf" + _ENDUNG)
        _LETZTE = 0
        _IN_STOCK.clear()
        _FETCHED = 0
        _NOTE = (None, "")
        try:
            _LOG.close()
        except Exception:
            pass
        _LOG = Growing()
        _BOUND_ROOT_KEY = root_key
    return True


class _ChannelModule(types.ModuleType):
    def __getattribute__(self, name):
        if name in _DYNAMIC_CHANNEL_ATTRS:
            sync = super().__getattribute__("refresh_channel_root")
            sync()
        return super().__getattribute__(name)


PROCESS_QUERY_LIMITED_INFORMATION = 0x1000  # source: WinNT.h PROCESS_QUERY_LIMITED_INFORMATION
STILL_ACTIVE = 259  # source: minwinbase.h STILL_ACTIVE
ERROR_ACCESS_DENIED = 5  # source: winerror.h ERROR_ACCESS_DENIED
RETRY_PAUSE = 0.005  # source: _sperren / _marker retry step
STALE_LOCK_S = (
    35.0  # source: > PATIENCE (30 s); never evict a live owner inside its full wait budget
)
PARTNER_WAIT = 20.0  # source: 19.10. 1v1-Probe 2: partner wait floor
DEFAULT_WAIT = 3.0  # source: default sende() timeout
CHANNEL_CLAIM_S = 15  # source: _kanal_frei stale claim age
REPLACE_TRIES = 20  # source: atomic os.replace retry ceiling under transient Windows sharing locks


def _guards():
    """Load the four channel guard/telemetry modules once, lazily to avoid circular imports."""
    global _GUARDS
    if _GUARDS is None:
        from selfaware.execution import kampfschutz, lordschutz, startsperre
        from selfaware.telemetry import befehlsbuch

        _GUARDS = (lordschutz, kampfschutz, startsperre, befehlsbuch)
    return _GUARDS


def _kernel():
    """kernel32 with process-query signatures declared once."""
    global _KERNEL
    if _KERNEL is None:
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.OpenProcess.restype = wintypes.HANDLE
        k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        k32.GetExitCodeProcess.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
        k32.GetExitCodeProcess.restype = wintypes.BOOL
        k32.CloseHandle.argtypes = [wintypes.HANDLE]
        k32.CloseHandle.restype = wintypes.BOOL
        _KERNEL = k32
    return _KERNEL


def _pid_alive(pid):
    """True if process `pid` is still running (or cannot be proven dead), False only when confirmed gone."""
    if pid <= 0:
        return False
    if pid == os.getpid():
        return True
    if sys.platform != "win32":
        try:
            os.kill(pid, 0)
            return True
        except ProcessLookupError:
            return False
        except OSError:
            return True
    k32 = _kernel()
    handle = k32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not handle:
        return ctypes.get_last_error() == ERROR_ACCESS_DENIED
    try:
        code = wintypes.DWORD()
        if not k32.GetExitCodeProcess(handle, ctypes.byref(code)):
            return True
        return code.value == STILL_ACTIVE
    finally:
        k32.CloseHandle(handle)


def _write_command(data):
    """Write `BEFEHL` atomically via PID-scoped `.tmp` + retried `os.replace` (never truncating live `BEFEHL`)."""
    raw = json.dumps(data).encode("utf-8")
    tmp = "%s.%d.tmp" % (BEFEHL, os.getpid())
    try:
        with io.open(tmp, "wb") as f:
            f.write(raw)
        last_err = None
        for _ in range(REPLACE_TRIES):
            try:
                os.replace(tmp, BEFEHL)
                return
            except PermissionError as err:
                last_err = err
                time.sleep(RETRY_PAUSE)
        raise last_err if last_err is not None else OSError("failed to replace %s" % BEFEHL)
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise


def neue_id():
    """Befehlsnummer. 18.10. (1v1-Lauf 1018a): beide Lenker zaehlten im selben Merker ohne Sperre hoch - gleiche Nummern,
    das Modul hielt den zweiten Befehl fuer "schon erledigt" und antwortete nicht (Spieler 1: Spieltakt None, Absturz).
    Jetzt hat jeder Spieler eigene Nummern (Rest SPIELER beim Teilen durch 8, eigener Merker) - steigend und nie dieselbe.
    26.12.2026 (#382): two programs that send for the SAME player (SamurAI's program and the driver of a probe match) read
    the same last number at the same moment and gave the next one out twice. The module took the driver's "go on" for done
    and the match stood for 4 min 46 s. Now the number is read and written under a lock: whoever comes second sees the
    number of the first."""
    return new_ids(1)[0]


# source: own choice SAI 26.12.2026 - so many numbers at most a program that sends for long fetches at once
BLOCK = 256
_IN_STOCK = []  # the numbers this program has fetched and not given out yet
_FETCHED = 0  # how many it has fetched


def new_ids(count):
    """So many numbers at once, for a list of commands. The lock and the file are not needed for each of them (about 5 ms,
    measured 26.12.2026): a program fetches as many again as it has fetched before, up to BLOCK, so that one that sends
    once takes one. The game's module only asks that no number comes twice (logik.lua, erledigt); two programs that send
    beside each other have blocks of their own."""
    global _FETCHED
    refresh_channel_root()
    with _LOCK:
        if count > len(_IN_STOCK):
            more = max(count - len(_IN_STOCK), min(_FETCHED, BLOCK))
            _IN_STOCK.extend(_fetch(more))
            _FETCHED += more
        numbers = _IN_STOCK[:count]
        del _IN_STOCK[:count]
        return numbers


# source: _sperren, 19.10.2026 - seconds a lock or the file of the last number is waited for
PATIENCE = 30


def _marker():
    """The file of the last number, open to be read and written. Somebody may hold it for a moment, a virus scanner say: then it
    is tried again, as with a lock. Taking it for empty would give numbers out twice, for they run ahead of the clock."""
    ende = time.time() + PATIENCE
    while True:
        try:
            # read and written through one handle: every file opened costs about 3 ms
            return io.open(MERKER, "r+" if os.path.exists(MERKER) else "w+")
        except PermissionError:
            if time.time() > ende:
                raise
            time.sleep(RETRY_PAUSE)


def _fetch(count):
    """The next `count` numbers of this player, noted as given for every other program."""
    global _LETZTE
    os.makedirs(os.path.dirname(MERKER), exist_ok=True)
    _sperren(NUMBER_LOCK)
    try:
        with _marker() as f:
            try:
                letzte = int(f.read().strip())
            except ValueError:
                letzte = 0
            nummer = max(int(time.time()) * 8, letzte + 1, _LETZTE + 1)
            nummer += (SPIELER - nummer) % 8
            numbers = [nummer + 8 * n for n in range(count)]
            _LETZTE = numbers[-1]
            f.seek(0)
            f.write(str(numbers[-1]))
            f.truncate()
    finally:
        _entsperren(NUMBER_LOCK)
    return numbers


STRENG = False  # True (z. B. im Lenker): Modulfehler in der Antwort brechen sofort laut ab (Daniel 23:48)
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


LAUF = os.path.join(
    CHANNEL, ".lauf" + _ENDUNG
)  # Kanal belegt: "<pid>" - der Lenker frischt sie je Runde auf; je Instanz eine


def belege():
    """Der Lenker meldet sich als Besitzer des Kanals (je Runde aufrufen). 05.10.: eine Nebenabfrage aus einem zweiten
    Prozess lief mitten in Partie 9f in den Kanal - zwei Schreiber auf befehl.json verlieren Befehle. 19.10.: mit PARTNER
    "<pid> partner" - ein zweiter Lenker mit PARTNER darf dann mitsenden (Sperre je Befehl, _sperren)."""
    refresh_channel_root()
    os.makedirs(os.path.dirname(LAUF), exist_ok=True)
    with io.open(LAUF, "w", encoding="utf-8") as f:
        f.write(str(os.getpid()) + (" partner" if PARTNER else ""))


def freigeben():
    """Gibt die eigene Meldung wieder frei - auch die als Partner ("<pid> partner"). 23.12.2026: die blieb liegen, und
    wer danach ohne Partner-Modus sendete, bekam KANAL BELEGT (gemessen: jeder shc-Aufruf sperrte so SamurAIs Starter
    und eine Abfrage aus einem zweiten Prozess aus)."""
    refresh_channel_root()
    try:
        with io.open(LAUF, encoding="utf-8") as f:
            owner = f.read().split()[:1]
        if owner == [str(os.getpid())]:
            os.remove(LAUF)
    except OSError:
        pass


_NOTE = (None, "")  # (time and size of LAUF when it was read last, what it said)


def _kanal_frei():
    global _NOTE
    refresh_channel_root()
    try:
        now = os.stat(LAUF)
        mark = now.st_mtime_ns, now.st_size
        if _NOTE[0] != mark:  # read again only when it was written anew
            with io.open(LAUF, encoding="utf-8") as f:
                _NOTE = mark, f.read().strip()
    except OSError:
        return
    pid, alter = _NOTE[1], time.time() - now.st_mtime
    if not pid.split():
        return  # 18.10. (1v1-Lauf 1018c): der andere Lenker schreibt die Meldung gerade neu (leer) - IndexError
    if PARTNER and pid.endswith(" partner"):
        return  # 19.10.: zwei Lenker im 1v1 - die Sperre je Befehl regelt den Zugriff
    if pid.split()[0] != str(os.getpid()) and alter < CHANNEL_CLAIM_S:
        raise RuntimeError(
            "KANAL BELEGT: ein Lauf (Prozess %s) benutzt den Befehlskanal von Instanz %d gerade (vor %.0f s gemeldet)"
            % (pid, INSTANZ, alter)
        )


def _sperren(lock=None):
    """19.10. (PARTNER): exklusive Sperrdatei je Befehl - verwaist (Besitzer tot oder aelter als STALE_LOCK_S) wird sie entfernt. Ohne Angabe SENDE."""
    lock = lock or SENDE
    os.makedirs(os.path.dirname(lock), exist_ok=True)
    ende = time.time() + PATIENCE
    while True:
        try:
            fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            try:
                try:
                    os.write(fd, str(os.getpid()).encode("ascii"))
                finally:
                    os.close(fd)
            except OSError:
                _entsperren(lock)
                raise
            return
        except (FileExistsError, PermissionError) as err:
            # 19.10. (1v1-Probe 2): unter Windows meldet O_EXCL "Zugriff verweigert", solange der andere Prozess die Datei
            # gerade loescht - das heisst dasselbe wie "belegt"
            try:
                evict = False
                raw = ""
                try:
                    with open_shared(lock) as f:
                        raw = f.read().decode("ascii", errors="ignore").strip()
                except OSError:
                    pass
                if raw.isdigit() and not _pid_alive(int(raw)):
                    evict = True
                elif time.time() - os.path.getmtime(lock) > STALE_LOCK_S:
                    evict = True
                if evict:
                    os.remove(lock)
            except OSError:
                pass
            if time.time() > ende:
                raise RuntimeError("SENDESPERRE: %s seit %d s belegt" % (lock, PATIENCE)) from err
            time.sleep(RETRY_PAUSE)


UNLOCK_TRIES = 20


def _entsperren(lock=None):
    target = lock or SENDE
    me = str(os.getpid())
    for _ in range(UNLOCK_TRIES):
        try:
            try:
                with open_shared(target) as f:
                    owner = f.read().decode("ascii", errors="ignore").strip()
                if owner.isdigit() and owner != me:
                    return  # never delete another live process's lock
            except FileNotFoundError:
                return
            except OSError:
                pass
            os.remove(target)
            return
        except FileNotFoundError:
            return
        except PermissionError:
            time.sleep(RETRY_PAUSE)
        except OSError:
            return


def _als_spieler(befehl):
    """19.10.: jeder Befehl (und jeder Eintrag einer Befehlsliste) mit "player" wirkt fuer SPIELER."""
    if SPIELER == 1:
        return befehl
    b = dict(befehl)
    if "player" in b:
        b["player"] = SPIELER
    if isinstance(b.get("befehle"), list):
        b["befehle"] = [
            dict(c, player=SPIELER) if isinstance(c, dict) and "player" in c else c
            for c in b["befehle"]
        ]
    return b


# source: own choice SAI 26.12.2026 - seconds between two looks for the answer. A look reads what the log has grown by; until then
# the log's size was asked for every 20 ms and the file opened anew twice
LOOK_AGAIN = 0.001
_LOG = Growing()  # the game's log, held open from one question to the next


def _note(text):
    print(text, file=OUT or sys.stdout, flush=True)


def sende(befehl, warte=DEFAULT_WAIT, bis=None, nummer=None, map_name=None):
    """Schickt den Befehl (dict) und gibt die neuen Modul-Logzeilen zurueck, davor was eine Sperre dazu gemeldet hat (26.12.2026: nahm
    die Lord-Sperre einen Angriff aus einer Liste, erfuhr der Aufrufer es nicht, solange noch etwas von ihr uebrig war).
    bis = Text, auf den gewartet wird (alle LOOK_AGAIN s nachsehen, hoechstens <warte> s) - statt fest zu warten
    (04.10.2026: feste Wartezeit machte eine Lenker-Runde 1,1 s lang). nummer = die Nummer dieses Befehls, wenn der Aufrufer sie
    schon geholt hat (new_ids).
    How long a question takes without the game's own work: belege/2026-12-26_raubzug/kanal_dauer.txt."""
    _kanal_frei()
    lordschutz, kampfschutz, startsperre, befehlsbuch = _guards()
    # Lord-Sperre fuer jeden Befehlsweg (lordschutz.py; Daniels Regel 11.10. 16:11)
    befehl, meld = lordschutz.filtern(befehl)
    for m in meld:
        _note(m)
    if befehl is None:
        return meld
    # B-182 (Daniel 13.11.: "Ja, abstellen", S118): kein zweiter gleicher Angriff an eine Einheit, die schon gegen das Ziel kaempft
    befehl, meld_k = kampfschutz.filtern(befehl)
    for m in meld_k:
        _note(m)
    if befehl is None:
        return meld + meld_k
    # S169 (Daniel 15.11.2026 11:44 "mach daraus keine Disziplin"): ein Gefecht per Befehl nur mit Daniels abgelegter Aufstellung
    eff_map = map_name if map_name is not None else _VERIFIED_MAP.get()
    befehl, meld_s = (
        startsperre.filtern(befehl, map_name=eff_map)
        if eff_map is not None
        else startsperre.filtern(befehl)
    )
    for m in meld_s:
        _note(m)
    if befehl is None:
        return meld + meld_k + meld_s
    for beobachter in BEOBACHTER:
        try:
            beobachter(befehl)
        except Exception:
            pass
    befehl = _als_spieler(dict(befehl))
    befehl["id"] = neue_id() if nummer is None else nummer
    receipt = "QUITTUNG %s" % befehl["id"]
    if PARTNER:
        _sperren()
        # 19.10.: mit Partner immer auf die EIGENE Quittung warten - sonst schreibt der andere Lenker befehl.json, bevor das
        # Modul diesen Befehl gelesen hat (die Quittung ist die letzte Zeile eines Befehls, nach allen Antwortzeilen)
        bis = receipt
    try:
        with _LOCK:
            log = _LOG.from_here_on(LOG)
            _write_command(befehl)
            # Daniel 05.10. 23:01: "loesch das feste Zeit-Warten - Sekunden sind Killer". Die Logik quittiert jeden Befehl mit
            # "QUITTUNG <id>" (gleicher Tick); warte ist nur noch die Notbremse, falls keine Quittung kommt (z. B. Hauptmenue).
            awaited = (bis or receipt).encode("utf-8")
            # 19.10. (1v1-Probe 2: "keine Antwort auf peek" - der andere Lenker hielt das Modul mit einer Karte mehrere Sekunden)
            ende = time.time() + (max(warte, PARTNER_WAIT) if PARTNER else warte)
            chunks = []
            tail = b""
            keep = max(len(awaited) - 1, 0)
            found = not awaited
            while not found and time.time() < ende:
                time.sleep(LOOK_AGAIN)
                chunk = log.read()
                if not chunk:
                    continue
                chunks.append(chunk)
                window = tail + chunk
                if awaited in window:
                    found = True
                else:
                    tail = window[-keep:] if keep else b""
            neu = b"".join(chunks).decode("utf-8", errors="replace")
    finally:
        if PARTNER:
            _entsperren()
    zeilen = [
        z.split("| ", 1)[-1].strip()
        for z in neu.splitlines()
        if any(m in z for m in MODUL_NAMEN) and "ZUSTAND" not in z
    ]
    eintraege = einheiten_eintraege(befehl, zeilen)
    for z in _als_zeilen(eintraege):
        _note(z)
    # Daniel 17.11.2026 17:52 (Befehlsbuch, docs/plans/Plan_Befehlsbuch.md): jeder Befehl an Einheiten auch maschinenlesbar, mit Quelle
    befehlsbuch.channel(eintraege)
    return meld + meld_k + meld_s + (pruefe(zeilen) if STRENG else zeilen)


NO_GAME_ACTION = {"peek", "worte", "beenden", "id"}


@contextlib.contextmanager
def alone():
    """The channel for this caller only until it is done (among PARTNERs: the lock that every command is sent under). For an order
    that gets no receipt: in team probe 53 (27.12.2026) SamurAI wrote her next building over a "beenden" before the game had read
    it, and shc beenden waited two minutes for a game that knew nothing of it."""
    if PARTNER:
        _sperren()
    try:
        yield
    finally:
        if PARTNER:
            _entsperren()


def put_down(commands):
    """Write a list of commands with fresh numbers and come back at once; the last number is returned. The bridge answers
    it with "QUITTUNG <number>". For callers that learn the outcome in another way than by this channel's look at the log
    (shc.close_game sleeps until the game's process is gone). Only for commands that are no game action - a state question
    or closing the game; everything else goes through sende() and its guards. The observers see it like every command."""
    refresh_channel_root()
    other = [k for c in commands for k in c if k not in NO_GAME_ACTION]
    if other:
        raise RuntimeError(
            "put_down takes only state questions and 'beenden', not: %s"
            % ", ".join(sorted(set(other)))
        )
    packet = {"befehle": [dict(c, id=neue_id()) for c in commands], "id": neue_id()}
    for beobachter in BEOBACHTER:
        try:
            beobachter(packet)
        except Exception:
            pass
    with _LOCK:
        _write_command(packet)
    return packet["id"]


AUSGEFUEHRT = re.compile(r"(ANGRIFF|HALTEN) Tick (\d+): (\d+) Einheiten")


def einheiten_zeilen(befehl, zeilen):
    """Je Befehl an Einheiten eine Zeile mit ihren Nummern (Daniel 14.11.2026 00:12 "Ja, Nummern" - das Protokoll des Spielmoduls nennt
    nur die Zahl der Einheiten; Partie 5 und 12: ein Befehl an eine laufende Einheit griff nicht, S136). Die Takte der Ausfuehrung
    stehen in den Antwortzeilen des Moduls ("ANGRIFF Tick N: k Einheiten"), in derselben Reihenfolge wie die Befehle."""
    return _als_zeilen(einheiten_eintraege(befehl, zeilen))


def _als_zeilen(eintraege):
    return [
        "BEFEHL Tick %s %s %s an %s Einheiten: %s"
        % (
            e["t"],
            e["befehl"],
            json.dumps(e["ziel"], separators=(",", ":")),
            e["anzahl"],
            e["einheiten"],
        )
        for e in eintraege
    ]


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
            nummern = (
                inhalt[schluessel] if isinstance(inhalt[schluessel], list) else [inhalt[schluessel]]
            )
            aus.append(
                {
                    "t": t[0],
                    "befehl": art,
                    "ziel": ziel,
                    "anzahl": t[1],
                    "einheiten": sorted(nummern),
                }
            )
    return aus


_SELF_MOD = sys.modules.get(__name__)
if _SELF_MOD is not None and _SELF_MOD.__class__ is types.ModuleType:
    _SELF_MOD.__class__ = _ChannelModule


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(2)
    zeilen = sende(
        json.loads(sys.argv[1]), float(sys.argv[2]) if len(sys.argv) > 2 else DEFAULT_WAIT
    )
    for z in zeilen:
        print(z)
    if not zeilen:
        print("(keine Antwort im Log)")
        sys.exit(1)
