# -*- coding: utf-8 -*-
"""Spielstand speichern ohne Klick (M7.01) - mit Beweis: die neue .sav-Datei.

Weg (gemessen/abgelesen 30.09.2026): {"optionen": 3} oeffnet im laufenden Spiel
den Speichern-Dialog; der Knopf {"laden": 3} speichert nur, wenn im aktiven
Textfeld ein Name mit Laenge > 0 steht. Die Textablage des Spiels:
  DAT_UserTextHandlerState = 0x01652740   (+0x0 textArrayIndex)
  textContentLengthArray   = 0x016527D0   (int[16])
  textCursorIndexArray     = 0x01652810   (int[16])
  textArray                = 0x01652890   (char[16][250])
Namensregel (Daniel): <Meilenstein> <Was getestet wird> <Karte> T<Tick>, <= 32 Zeichen.
Gibt es den Namen schon, fragt das Spiel "Datei ueberschreiben?" - {"dialogJa": true}
beantwortet das (gemessen). Jede gespeicherte Fassung wird mit Uhrzeit nach
data/research/spielstaende/ kopiert.

Aufruf:  uv run python -m selfaware.game.ucp.speichern "M7-01 Speichertest Grumpy T1100"
Als Baustein:  from speichern import speichere; pfad = speichere("M7-03 ...")
"""

from selfaware import workspace as _workspace
import os, shutil, struct, sys, time


TEXT_INDEX, LAENGEN, CURSOR, TEXTE = 0x01652740, 0x016527D0, 0x01652810, 0x01652890
ORDNER = os.path.expandvars(r"%USERPROFILE%\Documents\Stronghold Crusader\Saves")
SAMMLUNG = os.path.join(_workspace.DATA, 'spielstaende')

GENERIC_READ = 0x80000000  # source: Windows API, winnt.h (the right to read a file)
FILE_SHARE_READ = 1  # source: Windows API, winnt.h (other programs may read the file meanwhile)
OPEN_EXISTING = 3  # source: Windows API, fileapi.h (CreateFileW: open only a file that exists)


def free(path):
    """True when no program has the file open for writing any more, so the game has finished writing it. Windows:
    opening it for reading, with only other readers allowed, succeeds only then; a program that merely reads the fresh
    file (a virus scanner) does not count. Elsewhere (tests without the game): the file can be read."""
    if sys.platform != "win32":
        with open(path, "rb"):
            return True
    import ctypes
    from ctypes import wintypes

    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateFileW.restype = wintypes.HANDLE
    k32.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
                                wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    k32.CloseHandle.argtypes = [wintypes.HANDLE]
    handle = k32.CreateFileW(path, GENERIC_READ, FILE_SHARE_READ, None, OPEN_EXISTING, 0, None)
    if handle in (None, wintypes.HANDLE(-1).value):
        return False
    k32.CloseHandle(handle)
    return True


def speichere(name):
    """Speichert unter diesem Namen; gibt den Pfad der Kopie in data/research/spielstaende/ zurueck.

    Seit 23.12.2026 ohne eigene Zeiten (Daniel: "Ja, alle bereinigen"): Name, Laengen und der Knopf Speichern gehen in EINEM
    Aufruf an das Spiel (vorher ein Aufruf je Wort des Namens). Waehrend es schreibt, zeigt das Spiel sein Fortschritts-Fenster
    (shc.MODAL_BUSY); danach ist der Beweis die Datei selbst - neu geschrieben, und kein Programm schreibt mehr daran (free).
    Beantwortet wird nur die Frage des Spiels nach dem Ueberschreiben (shc.MODAL_QUESTION), kein anderer Dialog."""
    from selfaware.game.ucp import shc

    roh = name.encode("latin-1") + b"\0"
    if len(roh) > 33:
        raise RuntimeError("Name zu lang (%d Zeichen, hoechstens 32)" % (len(roh) - 1))
    ziel = os.path.join(ORDNER, name + ".sav")
    vorher = os.path.getmtime(ziel) if os.path.exists(ziel) else None

    # Dialog oeffnen; aktives Textfeld und Dialog stehen im selben Aufruf (gemessen 23.12.2026)
    a = shc.lesen_nach([{"optionen": 3}, {"peek": TEXT_INDEX, "worte": 1}, {"peek": shc.MODAL, "worte": 1}])
    idx, dialog = a.get(TEXT_INDEX, [99])[0], a.get(shc.MODAL, [None])[0]
    print("aktives Textfeld:", idx)
    if idx > 15 or dialog != shc.MODAL_SAVE:
        raise RuntimeError("Speichern-Dialog nicht offen (Dialog %s, aktives Textfeld %s)" % (dialog, idx))
    basis = TEXTE + idx * 250
    roh += b"\0" * (-len(roh) % 4)
    commands = [{"poke": basis + i, "wert": struct.unpack("<i", roh[i:i + 4])[0]} for i in range(0, len(roh), 4)]
    commands += [{"poke": LAENGEN + idx * 4, "wert": len(name)}, {"poke": CURSOR + idx * 4, "wert": len(name)},
                 {"laden": 3}, {"peek": shc.MODAL, "worte": 1}]       # Name, Laengen, Knopf Speichern - EIN Aufruf
    busy = shc.lesen_nach(commands).get(shc.MODAL, [None])[0]
    if busy == shc.MODAL_SAVE:
        raise RuntimeError("Knopf Speichern ohne Wirkung: der Speichern-Dialog steht noch")
    if busy == shc.MODAL_QUESTION and vorher is not None:             # Name gibt es: Spiel fragt "Ueberschreiben?"
        busy = shc.lesen_nach([{"dialogJa": True}, {"peek": shc.MODAL, "worte": 1}]).get(shc.MODAL, [None])[0]
    if busy not in (shc.MODAL_BUSY, 0):                               # weder Fortschritts-Fenster noch fertig
        raise RuntimeError("unerwarteter Dialog %s nach dem Knopf Speichern" % busy)
    while busy == shc.MODAL_BUSY:                                     # das Spiel schreibt, solange sein Fenster steht
        busy = shc.ask([(shc.MODAL, 1)])[shc.MODAL][0]
    if busy:
        raise RuntimeError("nach dem Speichern steht Dialog %s" % busy)
    if not os.path.exists(ziel) or os.path.getmtime(ziel) == vorher:
        raise RuntimeError("keine neue Datei %s nach dem Speichern" % os.path.basename(ziel))
    if not free(ziel):
        raise RuntimeError("an %s schreibt noch ein Programm - nicht fertig geschrieben" % os.path.basename(ziel))
    kopie = os.path.join(SAMMLUNG, "%s_%s.sav" % (name, time.strftime("%Y%m%d-%H%M%S")))
    os.makedirs(SAMMLUNG, exist_ok=True)
    shutil.copy2(ziel, kopie)                                         # jede Fassung aufheben, auch beim Ueberschreiben
    # nur Dateinamen ausgeben: Mitschriften landen im oeffentlichen Repo (keine persoenlichen Pfade)
    print("GESCHAFFT: %s (%d Byte), Kopie data/research/spielstaende/%s" % (
        os.path.basename(ziel), os.path.getsize(ziel), os.path.basename(kopie)))
    return kopie

if __name__ == "__main__":
    try:
        speichere(sys.argv[1])
    except RuntimeError as e:
        print("NICHT GESCHAFFT:", e); sys.exit(1)
