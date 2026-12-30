# -*- coding: utf-8 -*-
"""Startsperre fuer jedes Gefecht, das per Befehl aufgebaut wird (S169).

Daniel 15.11.2026 11:31: "warum du das Spiel aus dem Hauptmenue direkt startest, anstatt wie besprochen mich erst fragst, wer gegen
wen, auf welcher Map, welche Position und Teams"; 11:33: "bitte starte das Spiel nicht ueber ein Skript, sondern ueber das Spiel -
eigenes Gefecht, Karte auswaehlen, Position auswaehlen (mich davor fragen ...)"; 11:44: "Dann mach daraus einfach keine Disziplin,
sondern erstelle eine Wissensdatenbank, wo drinsteht, wie man ein Spiel startet, dort sollte ganz oben stehen, dass man mich erst
fragen sollte". Die Wissensdatenbank: VillageStudio/doku/Partie-starten.md.

Diese Sperre sitzt in befehl.sende - durch diese Stelle geht jeder Befehl an das Spiel. Ein Start - "eigenesGefecht" (der Skriptweg,
der das Gefecht ohne Menue aufbaut) oder der Startknopf der Lobby (S171, {"knopf": START_KNOPF}) - geht nur durch, wenn in FREIGABE Daniels Aufstellung mit seinem Wortlaut steht und
der Weg zur Freigabe passt ("weg": "menue" fuer den Startknopf, "befehl" nur, wenn Daniel den Befehlsweg ausdruecklich erlaubt). Jede Freigabe gilt fuer genau einen Start; danach steht sie auf
"verbraucht". Ohne Freigabe: Befehl verworfen, Meldung mit dem Verweis auf die Wissensdatenbank.

Freigabe (data/research/partie_freigabe.json), von der Sitzung nach Daniels Antwort geschrieben:
  {"zeit": "15.11.2026 11:50", "daniel": "<sein Wortlaut>", "weg": "menue" | "befehl",
   "aufstellung": {"karte": ..., "gold_spieler": ..., "gold_ki": ..., "spieler": [...], "teams": ..., "positionen": ...},
   "verbraucht": false}"""

import json
import os
import threading
import time

from selfaware import workspace as _workspace

FREIGABE = os.path.join(_workspace.DATA, "partie_freigabe.json")
WISSEN = "VillageStudio/doku/Partie-starten.md"
PERMIT_LOCK = threading.Lock()
LOCK_RETRY_S = 0.005
LOCK_TIMEOUT_S = 5.0


START_KNOPF = (
    "LobbyMenu_LobbyscreenStartButtonClick",
    4,
)  # S171: Startknopf der Lobby (Ghidra: case 4 "start game")


def _weg(c):
    """'befehl' (eigenesGefecht), 'menue' (Startknopf der Lobby) oder None (kein Start)."""
    if not isinstance(c, dict):
        return None
    if c.get("eigenesGefecht"):
        return "befehl"
    if c.get("knopf") == START_KNOPF[0] and str(c.get("nr")) == str(START_KNOPF[1]):
        return "menue"
    return None


def _hat_gefecht(paket):
    if not isinstance(paket, dict):
        return None
    return _weg(paket) or next((w for w in map(_weg, paket.get("befehle") or []) if w), None)


def _extract_map(packet):
    """Extract an explicit map name from a start packet when present."""
    if not isinstance(packet, dict):
        return ""
    for key in ("map", "karte"):
        val = packet.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    for item in packet.get("befehle") or ():
        if isinstance(item, dict):
            for key in ("map", "karte"):
                val = item.get(key)
                if isinstance(val, str) and val.strip():
                    return val.strip()
    return ""


def _write_atomic(path, data):
    tmp = "%s.tmp.%d.%d" % (path, os.getpid(), threading.get_ident())
    with open(tmp, "w", encoding="utf-8") as handle:
        json.dump(data, handle, ensure_ascii=False, indent=1)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(tmp, path)


def _acquire_file_lock(lock_path):
    deadline = time.monotonic() + LOCK_TIMEOUT_S
    while True:
        try:
            fd = os.open(lock_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.close(fd)
            return True
        except (FileExistsError, PermissionError):
            if time.monotonic() >= deadline:
                return False
            time.sleep(LOCK_RETRY_S)


def _release_file_lock(lock_path):
    try:
        os.remove(lock_path)
    except OSError:
        pass


def lesen(pfad=None):
    try:
        with open(pfad or FREIGABE, encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, ValueError):
        return None


def _check_league_batch(permit, packet, way, path, instance=None, map_name=None):
    """Validate and atomically decrement a scoped `league_batch` permit."""
    authorized_by = str(permit.get("authorized_by") or "").strip()
    if not authorized_by:
        return None, ["STARTSPERRE: league_batch rejected - missing authorized_by (%s)" % path]
    allowed_way = permit.get("weg") or "menue"
    if allowed_way != way:
        return None, [
            "STARTSPERRE: league_batch rejected - start via %s, permit allows weg=%r"
            % (way, allowed_way)
        ]
    remaining = permit.get("remaining")
    if isinstance(remaining, bool) or not isinstance(remaining, int) or remaining <= 0:
        return None, [
            "STARTSPERRE: league_batch rejected - permit exhausted (remaining=%r)" % (remaining,)
        ]
    allowed_instances = permit.get("allowed_instances")
    if not isinstance(allowed_instances, list) or not allowed_instances:
        return None, ["STARTSPERRE: league_batch rejected - allowed_instances missing or empty"]
    active_instance = (
        str(instance).strip() if instance is not None else os.environ.get("SHC_INSTANZ", "").strip()
    )
    allowed_inst_norm = {
        str(item).strip().lower() for item in allowed_instances if str(item).strip()
    }
    if not active_instance or active_instance.lower() not in allowed_inst_norm:
        return None, [
            "STARTSPERRE: league_batch rejected - instance %r not in allowed_instances %r"
            % (active_instance, allowed_instances)
        ]
    allowed_maps = permit.get("allowed_maps")
    if not isinstance(allowed_maps, list) or not allowed_maps:
        return None, ["STARTSPERRE: league_batch rejected - allowed_maps missing or empty"]
    active_map = (
        str(map_name).strip()
        if map_name is not None
        else (_extract_map(packet) or os.environ.get("SHC_LEAGUE_MAP", "").strip())
    )
    allowed_maps_norm = {str(item).strip().lower() for item in allowed_maps if str(item).strip()}
    if not active_map or active_map.lower() not in allowed_maps_norm:
        return None, [
            "STARTSPERRE: league_batch rejected - map %r not in allowed_maps %r"
            % (active_map, allowed_maps)
        ]
    permit["remaining"] = remaining - 1
    _write_atomic(path, permit)
    return packet, [
        "STARTSPERRE: league_batch allowed via %s by %s (remaining=%d, instance=%s, map=%s)"
        % (way, authorized_by, permit["remaining"], active_instance, active_map)
    ]


def filtern(paket, pfad=None, instance=None, map_name=None):
    """Fuer befehl.sende: (Paket oder None, Meldungen). Nur Pakete mit eigenesGefecht werden geprueft."""
    weg = _hat_gefecht(paket)
    if not weg:
        return paket, []
    target = pfad or FREIGABE
    lock_path = target + ".lock"
    with PERMIT_LOCK:
        locked = _acquire_file_lock(lock_path)
        try:
            f = lesen(target)
            if isinstance(f, dict) and f.get("mode") == "league_batch":
                if not locked:
                    return None, ["STARTSPERRE: league_batch rejected - permit lock busy"]
                return _check_league_batch(
                    f, paket, weg, target, instance=instance, map_name=map_name
                )
            if not f or not f.get("daniel") or f.get("verbraucht"):
                return None, [
                    "STARTSPERRE: kein Gefecht ohne Daniels Aufstellung - erst fragen (%s), dann die Freigabe schreiben (%s)"
                    % (WISSEN, target)
                ]
            if f.get("weg") != weg:
                return None, [
                    "STARTSPERRE: Start per %s, Daniels Freigabe gilt fuer weg=%r (%s)"
                    % (weg, f.get("weg"), WISSEN)
                ]
            f["verbraucht"] = True
            _write_atomic(target, f)
            return paket, [
                "STARTSPERRE: Start per %s mit Daniels Freigabe vom %s (jetzt verbraucht)"
                % (weg, f.get("zeit"))
            ]
        finally:
            if locked:
                _release_file_lock(lock_path)
