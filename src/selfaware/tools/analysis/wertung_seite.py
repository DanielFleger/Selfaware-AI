# -*- coding: utf-8 -*-
"""Seite zum Wertungsmesser (Daniel 16.11.2026 17:45 "eine oberflaeche mit reglern die einheiten belohnen/bestrafen ... audit pro einheit
als auch ein analysetool in einem ... komplett nachvollziehbar ... parameter abaendern/hinzufuegen/loeschen oder archivieren"; 17:54
"wichtig ist dass die analyse wirklich pro einheit pro spiel ist ... wo man am ende pro einheit genau sieht welche punkte sie wofuer
bekommen hat und man dann sortieren kann welche einheiten am effektivsten war"; 18:05 nur Prototyp fuer den Desktop).

Liefert lokal (nur 127.0.0.1) eine Seite und diese Wege:
  GET  /                      die Seite (wertung_seite.html)
  GET  /api/partien           alle Lageprotokolle, neueste zuerst
  GET  /api/partie?datei=...  Wertung einer Partie (telemetry/wertung.messen, je Datei zwischengespeichert)
  GET  /api/regler            Regler, Messgroessen, Verlauf
  GET  /api/spiele            Kurzfassung jedes schon gerechneten Spiels und der Stand der Hintergrundrechnung
  POST /api/regler            neue Regler (mit Grund) - alter und neuer Stand gehen in den Verlauf
  POST /api/regler/zurueck    letzte Aenderung zuruecknehmen (als neue Aenderung, der Verlauf behaelt beides)
  POST /api/handeln           Schalter "Regler wirken aufs Handeln" an/aus ({"an": bool}) - baukasten/regler.py, Daniel 16.11.2026 19:30
  POST /api/stell             Regler "Schlaues Risiko" ({"risikofreude": -10..10}) - wirkt direkt aufs Handeln, Daniel 16.11.2026 19:54-19:57
  GET  /bild/hintergrund      Hintergrundbild der UCP3-Oberflaeche, wenn es auf diesem Rechner liegt
Neue Spiele rechnet der Server selbst nach, sobald ihr Lenker beendet ist (alle nachsehen= Sekunden, Vorgabe NACHSEHEN_S).
Aufruf: python -m selfaware.tools.analysis.wertung_seite [port=8771] [nachsehen=30]"""

import calendar
import glob
import json
import os
import re
import sys
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from selfaware import workspace
from selfaware.baukasten import regler as RG
from selfaware.telemetry import wertung as W

HIER = os.path.dirname(os.path.abspath(__file__))
SEITE = os.path.join(HIER, "wertung_seite.html")
ZWISCHEN = os.path.join(workspace.DATA, "wertung", "zwischen")
UCP_BILD = os.path.join(
    os.environ.get("LOCALAPPDATA", ""), "UCP3-GUI", "backgrounds", "bg_richard.webp"
)
# alle Aufzeichnungen seit 06.10., auch ohne _sp und mit Vorsilbe (lage_ablauf_fein_...) - nie mit Pfadteilen
NAME_OK = re.compile(r"^lage_[A-Za-z0-9_]*?\d{8}_\d{6}_i\w+\.jsonl\.gz$")
# a record of the new SamurAI (ai/record/record.py, new_path): match_<UTC time>_<instance>_<id>.jsonl.gz - never a path,
# and not the file of snapshots next to it
RECORD_OK = re.compile(r"^match_(\d{8}T\d{6}Z)_[a-z0-9-]+_[0-9a-f]+\.jsonl\.gz$")
MATCHES = "matches"  # the folder of those records below workspace.DATA (ai/run.py MATCHES)
UNKNOWN = "unbekannt"  # the balance of a match whose file does not tell it
SPERRE = threading.Lock()
BILDER = os.path.join(
    workspace.DATA, "wertung", "bilder"
)  # Einheitenbilder aus den Spieldateien (nicht in git: Spielgrafik)
AUFSTELLUNGEN = os.path.join(workspace.DATA, "wertung", "aufstellungen.json")
# Plaetze der KI-Auswahl in der Reihenfolge des Spiels (UCP3 ucp-config.yml, Abschnitt ai)
PLAETZE = [
    "rat",
    "snake",
    "pig",
    "wolf",
    "saladin",
    "caliph",
    "sultan",
    "richard",
    "frederick",
    "phillip",
    "wazir",
    "emir",
    "nizar",
    "sheriff",
    "marshal",
    "abbot",
]
LAUFEND = os.path.join(
    workspace.DATA, "partie_laufend.json"
)  # schreibt shc.losspielen: Startzeit + Lenker-PIDs der Partie
# Vorgabe: so oft sieht der Server nach neuen fertigen Spielen, die Seite nach neuen Zeilen - Aufruf nachsehen=<Sekunden> aendert es
NACHSEHEN_S = 30
STAND = {"fertig": 0, "gesamt": 0, "laeuft": False, "fehler": [], "nachsehen_s": NACHSEHEN_S}
KAPUTT = {}  # Name -> Dateizeit eines Protokolls, das sich nicht rechnen liess (erst nach einer Aenderung wieder versuchen)


def _spielordner():
    try:
        from selfaware.game.ucp import instanzen

        return instanzen.spielordner("team-liga")
    except Exception:
        return None


def ki_tabelle():
    """Platz (1-16) -> {name, ordner} aus der ucp-config.yml der Team-Liga-Instanz: welcher Charakter des Team-Liga-Plugins auf welchem
    KI-Platz sitzt; der Name kommt aus meta.json des Charakters, das Bild ist portrait_small.png daneben."""
    sp = _spielordner()
    aus = {}
    if not sp:
        return aus
    try:
        t = open(os.path.join(sp, "ucp-config.yml"), "rb").read().decode("utf-8", errors="replace")
    except OSError:
        return aus
    i = t.find("\n        ai:")
    for m in re.finditer(
        r"\n          (\w+):\n            binks:\n(?:.*\n){0,4}?\s+root: ([^\n]+)",
        t[i:] if i >= 0 else "",
    ):
        if m.group(1) not in PLAETZE:
            continue
        ordner = os.path.basename(m.group(2).strip().rstrip("/"))
        meta = os.path.join(
            sp, "ucp", "plugins", _plugin(sp), "resources", "ai", ordner, "meta.json"
        )
        try:
            name = json.load(open(meta, encoding="utf-8"))["name"]
        except (OSError, ValueError, KeyError):
            name = ordner
        aus[PLAETZE.index(m.group(1)) + 1] = {"name": name, "ordner": ordner}
    return aus


def _plugin(sp):
    kand = sorted(glob.glob(os.path.join(sp, "ucp", "plugins", "Mod-KI-Team-Liga*")))
    return os.path.basename(kand[-1]) if kand else "Mod-KI-Team-Liga"


def spieler_anzeige(name, erg):
    """Je Spieler mit Lord: Nummer, Name, Bild, wann sein Lord fiel, ob wir es sind. Namen nur aus aufstellungen.json (belegt) -
    sonst 'Spieler N' (Daniel 18:16: wer gegen wen, wer gestorben, wer gewonnen). Eine Aufzeichnung der neuen SamurAI
    sagt selbst, welcher Platz ihrer ist (record_players)."""
    if RECORD_OK.match(name):
        return record_players(name, erg)
    try:
        auf = (
            json.load(open(AUFSTELLUNGEN, encoding="utf-8"))
            .get("partien", {})
            .get(name, {})
            .get("plaetze", {})
        )
    except (OSError, ValueError):
        auf = {}
    ki = ki_tabelle() if auf else {}
    aus = []
    for sp in erg.get("spieler_liste") or []:
        a = auf.get(str(sp["nr"])) or {}
        k = ki.get(a.get("platz")) or {}
        aus.append(
            dict(
                sp,
                name=a.get("name") or k.get("name") or "Spieler %d" % sp["nr"],
                platz=a.get("platz"),
                bild=_bild(k, a.get("name") or k.get("name")),
                belegt=bool(a),
            )
        )
    return aus


def _bild(k, name):
    """Portrait: Team-Liga-Charakter des Platzes, sonst eigene KI aus assets/ai/<Name>/portrait_small.png (Daniel 16.11.2026 18:37
    "unser samurai profilbild fehlt noch")."""
    if k.get("ordner"):
        return "/bild/ki/" + k["ordner"]
    if name and os.path.exists(os.path.join(workspace.AI_ASSETS, name, "portrait_small.png")):
        return "/bild/eigen/" + name
    return None


def known(name):
    """True for the file name of a match the page can show: an older Lageprotokoll or a record of the new SamurAI."""
    return bool(NAME_OK.match(name or "") or RECORD_OK.match(name or ""))


def source(name):
    """Where the file of a match lies."""
    if RECORD_OK.match(name):
        return os.path.join(workspace.DATA, MATCHES, name)
    return os.path.join(workspace.DATA, name)


def changed(name):
    """When a match's file was last written. For a record also the files of its snapshots: they are what the rating
    reads, and they grow while the record itself stands."""
    path = source(name)
    written = os.path.getmtime(path)
    if RECORD_OK.match(name):
        for _part, file in W.record_module().snapshot_files(path):
            try:
                written = max(written, os.path.getmtime(file))
            except OSError:
                pass
    return written


def starter_runs(instance):
    """True while the new SamurAI's starter runs for this game instance: it holds a lock of Windows for as long as it
    runs (ai/run.py only_one). She runs on Windows only."""
    if sys.platform != "win32":
        return False
    from selfaware.game.ucp import shc

    return bool(shc._start_check().lock_held(shc.starter_lock_name(instance)))


def still_in(name):
    """True when a record's last line does not tell that she left the match. She writes "match_left" when the game
    leaves the match screen (menu, load, end of the match) and "game_closed" when the game ends."""
    lines = W.record_module().read(source(name))
    return bool(lines) and lines[-1].get("name") not in ("match_left", "game_closed")


def running_records(names):
    """The records among these names that are still being written. The new SamurAI does not write partie_laufend.json
    as the earlier controller did. While her starter runs for a game instance, the record of that instance that was
    written last is the match she is in - unless its last line says she left it: a match she has left for the main menu
    is a finished game at once, also while her window stays open. (A match she left for a menu of the match itself
    shows as finished until she is back in it.) A running record is neither stored as reckoned nor listed among the
    finished games. "Written last" is reckoned over all records of the instance, also when only one name is asked
    about."""
    by_instance = {}
    for match in _liste():
        if RECORD_OK.match(match["datei"]):
            by_instance.setdefault(balance(match["datei"]), []).append(match["datei"])
    running = set()
    for instance, records in by_instance.items():
        if instance != UNKNOWN and starter_runs(instance):
            latest = max(records, key=changed)
            if still_in(latest):
                running.add(latest)
    return running & set(names)


def balance(name):
    """The balance a match was played in, as the name of its game instance - numbers of two balances are never mixed
    (Daniel 24.12.2026: "fixe dass es auch bei anderen balances funtkioniert nicht nur team liga"). A record names its
    instance in its header. An older Lageprotokoll carries the instance's number in its name (_i2); the list of
    instances names it. A file that does not tell is "unbekannt" - it is shown all the same."""
    if RECORD_OK.match(name):
        head = W.record_module().header(source(name)) or {}
        instance = (head.get("game") or {}).get("instance")
        return instance if isinstance(instance, str) and instance else UNKNOWN
    number = re.search(r"_i(\d+)", name)
    if not number:
        return UNKNOWN
    try:
        from selfaware.game.ucp import instanzen

        listed = instanzen.liste()
    except Exception:
        return UNKNOWN
    for entry in listed.get("instanzen", []):
        if str(entry.get("nummer")) == number.group(1) and entry.get("name"):
            return entry["name"]
    if any(str(entry.get("nummer")) == number.group(1) for entry in listed.get("archiv", [])):
        return "Instanz %s (Archiv)" % number.group(1)
    return UNKNOWN


def record_players(name, erg):
    """Who played in a record of the new SamurAI: her own place is the one the record names (the rating's "wir"). The
    other players' names a record does not carry yet, so a plain name stands there instead of none."""
    aus = []
    for sp in erg.get("spieler_liste") or []:
        hers = bool(sp.get("wir")) and not erg.get("spieler_angenommen")
        who = "SamurAI" if hers else "Spieler %d" % sp["nr"]
        aus.append(
            dict(sp, name=who, platz=None, bild=_bild({}, who) if hers else None, belegt=hers)
        )
    return aus


def _liste():
    """Alle Lageprotokolle und alle Aufzeichnungen der neuen SamurAI, neueste zuerst - nur Name und Zeit aus dem
    Dateinamen, ohne eine Zwischenrechnung zu lesen."""
    aus = []
    for p in glob.glob(os.path.join(workspace.DATA, MATCHES, "match_*.jsonl.gz")):
        n = os.path.basename(p)
        m = RECORD_OK.match(n)
        if not m:
            continue
        # a record's name carries world time; the older files carry this computer's time - shown and sorted as that
        try:
            begun = time.localtime(calendar.timegm(time.strptime(m.group(1), "%Y%m%dT%H%M%SZ")))
        except (ValueError, OverflowError, OSError):
            continue  # a name with a time that is none: no record of hers, and no reason for the whole list to fail
        stamp = time.strftime("%Y%m%d_%H%M%S", begun)
        aus.append(
            {
                "datei": n,
                "zeit": time.strftime("%d.%m.%Y %H:%M", begun),
                "stempel": stamp,
                "sortier": stamp + n,
            }
        )
    for p in glob.glob(os.path.join(workspace.DATA, "lage_*.jsonl.gz")):
        n = os.path.basename(p)
        if not NAME_OK.match(n):
            continue
        m = re.search(r"(\d{4})(\d\d)(\d\d)_(\d\d)(\d\d)(\d\d)", n)
        zeit = (
            "%s.%s.%s %s:%s" % (m.group(3), m.group(2), m.group(1), m.group(4), m.group(5))
            if m
            else ""
        )
        stamp = (
            m.group(0) if m else ""
        )  # when the match began, by this computer's clock: for the page's order
        aus.append({"datei": n, "zeit": zeit, "stempel": stamp, "sortier": stamp + n})
    return sorted(aus, key=lambda x: x["sortier"], reverse=True)


def partien():
    aus = []
    for x in _liste():
        z = _zwischen_lesen(x["datei"])
        aus.append(
            dict(
                x,
                groesse_kb=os.path.getsize(source(x["datei"])) // 1024,
                balance=balance(x["datei"]),
                kill_takt=z.get("kill_takt") if z else None,
                einheiten=len(z["einheiten"]) if z else None,
            )
        )
    return aus


def _lenker_lebt(pid):
    """Lebt die cmd-Huelle des Lenkers noch? Sie endet mit dem Lenker (shc._starte_lenker: cmd /c, danach nur eine echo-Zeile)."""
    from selfaware.game.ucp import shc

    try:
        return shc._lebt(int(pid))
    except (ValueError, TypeError, OSError):
        return False


def laufende_dateien(namen=None):
    """Aufzeichnungen des Spiels, das gerade laeuft oder pausiert ist (Daniel 17.11.2026 20:54 "nur nachdem das spiel fertig ist"):
    die Lageprotokolle des frueheren Lenkers (_laufende_lagen) und die Aufzeichnung, in die die neue SamurAI gerade schreibt
    (running_records)."""
    namen = [x["datei"] for x in _liste()] if namen is None else namen
    return _laufende_lagen(namen) | running_records(namen)


def _laufende_lagen(namen):
    """Lageprotokolle des frueheren Lenkers: solange ein Lenker aus partie_laufend.json (lenker_pids) lebt, gehoert jede
    Aufzeichnung dazu, die ab dessen 'zeit' angelegt wurde (bei zwei SamurAI-Plaetzen sind es zwei). Lebt keiner mehr, ist das
    Spiel fertig: leere Menge."""
    try:
        with open(LAUFEND, encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        return set()
    if not any(_lenker_lebt(p) for p in d.get("lenker_pids") or []):
        return set()
    namen = [n for n in namen if not RECORD_OK.match(n)]
    ab = re.sub(r"\D", "", str(d.get("zeit") or ""))  # "2026-11-17 20:43:47" -> "20261117204347"
    if len(ab) != 14:  # Zeit nicht lesbar: wenigstens die juengste Aufzeichnung gilt als laufend
        return set(sorted(namen, key=_stempel)[-1:])
    return {n for n in namen if _stempel(n) >= ab}


def _stempel(name):
    m = re.search(r"(\d{8})_(\d{6})", name)
    return m.group(1) + m.group(2) if m else ""


def _zwischen_pfad(name):
    return os.path.join(ZWISCHEN, name.replace(".jsonl.gz", "") + ".v%d.json" % W.VERSION)


def _zwischen_lesen(name):
    p = _zwischen_pfad(name)
    try:
        if os.path.getmtime(p) >= changed(name):
            with open(p, encoding="utf-8") as f:
                return json.load(f)
    except (OSError, ValueError):
        pass
    return None


def partie(name):
    z = _partie(name)
    z["balance"] = balance(name)
    return z


def _partie(name):
    if not known(name) or not os.path.exists(source(name)):
        raise ValueError("unbekannte Partie: %r" % name)
    z = _zwischen_lesen(name)
    if z is not None:
        z["spieler_anzeige"] = spieler_anzeige(name, z)
    if z is None and name in laufende_dateien([name]):
        # das Spiel laeuft noch oder ist pausiert: ansehen ja, aber nichts ablegen - sonst stuende es halb gerechnet in "Spiele"
        z = W.messen(source(name))
        z["laufend"] = True
        z["spieler_anzeige"] = spieler_anzeige(name, z)
        return z
    if z is None:
        with SPERRE:
            z = _zwischen_lesen(name)
            if z is None:
                z = W.messen(source(name))
                os.makedirs(ZWISCHEN, exist_ok=True)
                with open(_zwischen_pfad(name), "w", encoding="utf-8") as f:
                    json.dump(z, f, ensure_ascii=False)
                with open(_kurz_pfad(name), "w", encoding="utf-8") as f:
                    json.dump(W.kurzfassung(z), f, ensure_ascii=False)
            z["spieler_anzeige"] = spieler_anzeige(name, z)
    return z


def _kurz_pfad(name):
    return os.path.join(ZWISCHEN, name.replace(".jsonl.gz", "") + ".v%d.kurz.json" % W.VERSION)


def kurz(name):
    """Kurzfassung eines Spiels (wertung.kurzfassung), None solange es noch nicht gerechnet ist."""
    p = _kurz_pfad(name)
    try:
        if os.path.getmtime(p) >= changed(name):
            with open(p, encoding="utf-8") as f:
                return json.load(f)
    except (OSError, ValueError):
        pass
    if _zwischen_lesen(name) is not None:  # voll gerechnet, Kurzfassung fehlt noch
        z = W.kurzfassung(_zwischen_lesen(name))
        with open(p, "w", encoding="utf-8") as f:
            json.dump(z, f, ensure_ascii=False)
        return z
    return None


def spiele():
    liste = _liste()
    laufend = laufende_dateien([x["datei"] for x in liste])
    aus = []
    for x in liste:
        if (
            x["datei"] in laufend
        ):  # ein laufendes oder pausiertes Spiel steht nie halb gerechnet in der Liste
            continue
        k = kurz(x["datei"])
        if k is not None:
            aus.append(
                dict(
                    k,
                    datei=x["datei"],
                    zeit=x["zeit"],
                    stempel=x["stempel"],
                    balance=balance(x["datei"]),
                    spieler_anzeige=spieler_anzeige(x["datei"], k),
                )
            )
    return {"stand": dict(STAND, laufend=sorted(laufend)), "spiele": aus}


def historie(n=400):
    """Die Code-Aenderungen (git log des Repos) - die Seite stellt sie zwischen die Spiele: was sich vor einem Spiel geaendert hat
    (Daniel 18:18 "die historie wie es dazu gekommen ist")."""
    import subprocess

    try:
        r = subprocess.run(
            [
                "git",
                "-C",
                workspace.ROOT,
                "log",
                "-%d" % n,
                "--format=%h%x09%ad%x09%s",
                "--date=format:%Y%m%d_%H%M%S",
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=20,
        )
        return [
            dict(zip(("hash", "zeit", "text"), z.split("\t", 2), strict=False))
            for z in r.stdout.splitlines()
            if z.count("\t") >= 2
        ]
    except Exception as ex:
        return [{"hash": "", "zeit": "", "text": "git log nicht lesbar: %s" % ex}]


def einheit_bilder():
    """Einheitenbilder einmal aus den Spieldateien umwandeln (tools/analysis/einheit_bilder.js mit dem TGX-Leser des AI-Toolkits)."""
    import subprocess

    if glob.glob(os.path.join(BILDER, "einheit_*.png")):
        return
    sp = _spielordner()
    toolkit = os.path.join(os.path.dirname(workspace.ROOT), "AI-Toolkit")
    if sp and os.path.isdir(toolkit):
        subprocess.run(
            [
                "node",
                os.path.join(HIER, "einheit_bilder.js"),
                toolkit,
                os.path.join(sp, "gfx"),
                BILDER,
            ],
            capture_output=True,
            timeout=120,
        )


def _aktuell(name):
    """Zwischenrechnung liegt vor und ist nicht aelter als ihr Protokoll? (nur Zeiten vergleichen, nichts lesen)"""
    try:
        return os.path.getmtime(_zwischen_pfad(name)) >= changed(name)
    except OSError:
        return False


def alle_rechnen():
    """Im Hintergrund: jedes fertige Spiel ohne aktuelle Zwischenrechnung werten (neueste zuerst) - danach liest die Seite nur noch die
    Kurzfassungen. Das laufende oder pausierte Spiel wartet, bis sein Lenker endet (laufende_dateien). Gibt die Zahl der gerechneten."""
    liste = [x["datei"] for x in _liste()]
    laufend = laufende_dateien(liste)
    offen = [
        n for n in liste if n not in laufend and not _aktuell(n) and KAPUTT.get(n) != changed(n)
    ]
    if not offen:
        return 0
    STAND.update(gesamt=len(offen), fertig=0, laeuft=True)
    try:
        for n in offen:
            try:
                partie(n)
                KAPUTT.pop(n, None)
            except Exception as ex:  # ein kaputtes Protokoll haelt die anderen nicht auf - es steht in der Liste der Fehler
                # erst wieder versuchen, wenn sich die Datei aendert - sonst kaeme derselbe Fehler alle 30 s neu dazu
                KAPUTT[n] = changed(n)
                STAND["fehler"] = [f for f in STAND["fehler"] if not f.startswith(n + ":")]
                STAND["fehler"].append("%s: %s: %s" % (n, type(ex).__name__, ex))
            STAND["fertig"] += 1
    finally:
        STAND["laeuft"] = False
    return len(offen)


def nachsehen(alle_s):
    """Nach dem ersten Durchgang alle alle_s Sekunden wieder: so erscheint ein Spiel nach seinem Ende ohne Neustart (Daniel 17.11.2026
    20:54 "automatisch einfach nach einem spiel aktualisiert aber nur nachdem das spiel fertig ist")."""
    while True:
        try:
            alle_rechnen()
        except (
            Exception
        ) as ex:  # die Wache stirbt nicht an einem Fehler - er steht sichtbar im Stand
            STAND["fehler"] = [f for f in STAND["fehler"] if not f.startswith("Nachsehen:")]
            STAND["fehler"].append("Nachsehen: %s: %s" % (type(ex).__name__, ex))
        time.sleep(alle_s)


def stell_antwort():
    """Regler "Schlaues Risiko": Stand und was er bedeutet (Lebensgewicht, Todesrisiko, bis zu dem sich Huette und Kaserne lohnen)."""
    from selfaware.micro.tasks import assassinen as AS

    st = RG.stell_lesen()
    preis = AS.Einzeln.KOSTEN
    return {
        "risikofreude": st["risikofreude"],
        "zeit": st.get("zeit"),
        "wer": st.get("wer"),
        "preis": preis,
        "lebensgewicht": RG.lebensgewicht(),
        "risiko_halb": RG.RISIKO_HALB,
        "beispiele": [
            {"name": "Huette", "wert": AS.WERT[1], "bis": RG.risiko_grenze(AS.WERT[1], preis)},
            {
                "name": "Kornspeicher",
                "wert": AS.WERT[19],
                "bis": RG.risiko_grenze(AS.WERT[19], preis),
            },
            {"name": "Kaserne", "wert": AS.WERT[9], "bis": RG.risiko_grenze(AS.WERT[9], preis)},
        ],
    }


def stell_or_none():
    """The box "Schlaues Risiko" belongs to the earlier SamurAI: its modules load the command channel of their game
    instance, and that breaks off where the instance's folder is missing (measured on the laptop, 24.12.2026: "Instanz
    team-liga (2) gibt es nicht" - and with it the whole page did not load). The statistics do not need it: without
    it this one box stays away."""
    try:
        return stell_antwort()
    except RuntimeError:
        return None


def regler_antwort():
    handeln = RG.handeln_lesen()
    # Regler-Verlauf und Schalter-Verlauf in einer Liste, neueste zuerst (ADR-072)
    verlauf = (
        [
            {
                "zeit": v["zeit"],
                "wer": v.get("wer"),
                "grund": v.get("grund"),
                "aenderungen": _unterschied(v.get("alt") or [], v.get("neu") or []),
            }
            for v in W.verlauf_lesen()[-100:]
        ]
        + [
            {
                "zeit": v["zeit"],
                "wer": v.get("wer"),
                "grund": v.get("grund") or "Schalter",
                "aenderungen": [
                    "Regler wirken aufs Handeln: %s -> %s"
                    % ("an" if v.get("alt") else "aus", "an" if v.get("neu") else "aus")
                ],
            }
            for v in (handeln.get("verlauf") or [])[-100:]
        ]
        + [
            {
                "zeit": v["zeit"],
                "wer": v.get("wer"),
                "grund": v.get("grund") or "Schlaues Risiko",
                "aenderungen": ["Schlaues Risiko: %+g -> %+g" % (v.get("alt", 0), v.get("neu", 0))],
            }
            for v in (RG.stell_lesen().get("verlauf") or [])[-100:]
        ]
    )
    return {
        "stell": stell_or_none(),
        "handeln": {k: handeln.get(k) for k in ("an", "zeit", "wer", "grund")},
        "regler": W.regler_lesen(),
        "messgroessen": {
            k: {"name": n, "wort": w, "einheit": e, "richtung": r, "roh": W.ROH_EINHEIT.get(k, "")}
            for k, (n, w, e, r) in W.MESSGROESSEN.items()
        },
        "verlauf": sorted(verlauf, key=lambda v: v["zeit"], reverse=True),
    }


def _unterschied(alt, neu):
    a = {r["id"]: r for r in alt}
    n = {r["id"]: r for r in neu}
    aus = []
    for k in sorted(set(a) | set(n)):
        ra, rn = a.get(k), n.get(k)
        if ra is None:
            aus.append("%s neu (Gewicht %s)" % (rn.get("name", k), rn.get("gewicht")))
        elif rn is None:
            aus.append("%s fehlt" % ra.get("name", k))
        else:
            for feld in ("gewicht", "arten", "archiviert", "name"):
                if ra.get(feld) != rn.get(feld):
                    aus.append(
                        "%s: %s %s -> %s" % (rn.get("name", k), feld, ra.get(feld), rn.get(feld))
                    )
    return aus


def regler_pruefen(liste):
    """Nur bekannte Messgroessen, Zahl als Gewicht, Arten 'alle' oder Liste von Zahlen; nie loeschen - fehlende alte Regler bleiben archiviert."""
    if not isinstance(liste, list):
        raise ValueError("Regler muessen eine Liste sein")
    ids = set()
    for r in liste:
        if r.get("messgroesse") not in W.MESSGROESSEN:
            raise ValueError("unbekannte Messgroesse: %r" % r.get("messgroesse"))
        r["gewicht"] = float(r["gewicht"])
        if r.get("arten", "alle") != "alle":
            r["arten"] = [int(x) for x in r["arten"]]
        r["archiviert"] = bool(r.get("archiviert"))
        if not r.get("id") or r["id"] in ids:
            raise ValueError("Regler ohne oder mit doppelter Kennung")
        ids.add(r["id"])
    for alt in W.regler_lesen():  # Daniel 17:45 "loeschen oder archivieren": geloescht wird nichts (P4.1) - Fehlendes kommt ins Archiv
        if alt["id"] not in ids:
            liste.append(dict(alt, archiviert=True))
    return liste


class Seite(BaseHTTPRequestHandler):
    def _json(self, daten, code=200):
        roh = json.dumps(daten, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(roh)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(roh)

    def _datei(self, pfad, art):
        if not os.path.exists(pfad):
            self._json({"fehler": "kein Bild"}, 404)
            return
        roh = open(pfad, "rb").read()
        self.send_response(200)
        self.send_header("Content-Type", art)
        self.send_header("Cache-Control", "max-age=3600")
        self.end_headers()
        self.wfile.write(roh)

    def log_message(self, fmt, *args):
        sys.stderr.write("wertung_seite: " + (fmt % args) + "\n")

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        q = urllib.parse.parse_qs(u.query)
        try:
            if u.path in ("/", "/index.html"):
                roh = open(SEITE, "rb").read()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(roh)
            elif u.path == "/api/partien":
                self._json(partien())
            elif u.path == "/api/partie":
                self._json(partie((q.get("datei") or [""])[0]))
            elif u.path == "/api/regler":
                self._json(regler_antwort())
            elif u.path == "/api/spiele":
                self._json(spiele())
            elif u.path == "/api/historie":
                self._json(historie())
            elif u.path.startswith("/bild/einheit/") and u.path[14:].isdigit():
                self._datei(os.path.join(BILDER, "einheit_%d.png" % int(u.path[14:])), "image/png")
            elif u.path.startswith("/bild/eigen/"):
                name = urllib.parse.unquote(u.path[12:])
                if name not in os.listdir(workspace.AI_ASSETS):
                    raise ValueError("unbekannte eigene KI")
                self._datei(
                    os.path.join(workspace.AI_ASSETS, name, "portrait_small.png"), "image/png"
                )
            elif u.path.startswith("/bild/ki/"):
                ordner = u.path[9:]
                if ordner not in {k["ordner"] for k in ki_tabelle().values()}:
                    raise ValueError("unbekannte KI")
                sp = _spielordner()
                self._datei(
                    os.path.join(
                        sp,
                        "ucp",
                        "plugins",
                        _plugin(sp),
                        "resources",
                        "ai",
                        ordner,
                        "portrait_small.png",
                    ),
                    "image/png",
                )
            elif u.path == "/bild/hintergrund" and os.path.exists(UCP_BILD):
                roh = open(UCP_BILD, "rb").read()
                self.send_response(200)
                self.send_header("Content-Type", "image/webp")
                self.end_headers()
                self.wfile.write(roh)
            else:
                self._json({"fehler": "nicht gefunden: %s" % u.path}, 404)
        except Exception as ex:  # Fehler sichtbar, nicht still (REGELN 5)
            self._json({"fehler": "%s: %s" % (type(ex).__name__, ex)}, 500)

    def do_POST(self):
        u = urllib.parse.urlparse(self.path)
        try:
            laenge = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(laenge) or b"{}")
            if u.path == "/api/regler":
                W.regler_schreiben(
                    regler_pruefen(body.get("regler")), "Seite", body.get("grund") or ""
                )
                self._json(regler_antwort())
            elif u.path == "/api/regler/zurueck":
                if not W.regler_zuruecknehmen("Seite"):
                    raise ValueError("nichts zum Zuruecknehmen")
                self._json(regler_antwort())
            elif u.path == "/api/stell":
                r = body.get("risikofreude")
                if not isinstance(r, (int, float)) or isinstance(r, bool):
                    raise ValueError("risikofreude muss eine Zahl von -10 bis 10 sein")
                RG.stell_setzen(r, "Seite", body.get("grund") or "")
                self._json(regler_antwort())
            elif u.path == "/api/handeln":
                if not isinstance(body.get("an"), bool):
                    raise ValueError("an muss true oder false sein")
                RG.handeln_setzen(body["an"], "Seite", body.get("grund") or "")
                self._json(regler_antwort())
            else:
                self._json({"fehler": "nicht gefunden: %s" % u.path}, 404)
        except Exception as ex:
            self._json({"fehler": "%s: %s" % (type(ex).__name__, ex)}, 400)


def main():
    port = 8771
    alle_s = NACHSEHEN_S
    for a in sys.argv[1:]:
        if a.startswith("port="):
            port = int(a.split("=", 1)[1])
        elif a.startswith("nachsehen="):
            alle_s = max(5, int(a.split("=", 1)[1]))
    STAND["nachsehen_s"] = alle_s
    srv = ThreadingHTTPServer(("127.0.0.1", port), Seite)
    threading.Thread(target=nachsehen, args=(alle_s,), daemon=True).start()
    threading.Thread(target=einheit_bilder, daemon=True).start()
    print("Wertung: http://127.0.0.1:%d/" % port, flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
