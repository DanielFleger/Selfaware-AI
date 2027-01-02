# -*- coding: utf-8 -*-
"""Welche Spielinstanz liegt in welchem Ordner - aus EINER Liste: VillageStudio/lib/instanzen.json.

B-192 (Daniel 15.11.2026 14:18/14:24/14:54): Instanzen heissen nach ihrer Rolle statt nach einer Nummer - "steam" (Steams Ordner,
bleibt unveraendert) und "team-liga" (SamurAI spielen und testen); die frueheren Instanzen 3, 4 und 5 liegen im Archiv auf D:.
SHC_INSTANZ nimmt den Namen oder die Nummer; ohne Angabe gilt "vorgabe" aus der Liste (team-liga, B-197 - frueher Steams Ordner).
Die Nummer bleibt der interne Schluessel fuer Zustandsdateien (.letzte_id2, .lauf2). VillageStudio/werkzeug/instanz.py und
instanz.ps1 lesen dieselbe Liste.
"""

import json
import os
import zlib

from selfaware import workspace as _workspace

LISTE = os.path.join(_workspace.VILLAGE_STUDIO, "lib", "instanzen.json")

# Deterministic league / hillclimb workspace aliases resolved relative to UCP_ROOT
# (`os.path.dirname(_workspace.ROOT)`) when not explicitly overridden in instanzen.json.
HILLCLIMB_INSTANCES = {
    "hillclimb-vanilla": (101, "Hillclimb-Vanilla"),
    "hillclimb-ascension": (102, "Hillclimb-Ascension"),
}


def _ucp_root():
    return os.path.dirname(os.path.abspath(_workspace.ROOT))


def _path_instance_number(resolved_dir):
    norm = os.path.normcase(os.path.normpath(os.path.abspath(resolved_dir)))
    return 1000 + (zlib.crc32(norm.encode("utf-8")) % 8999)


def _dir_entry(path_str, *, name=None, nummer=None):
    resolved = os.path.normpath(os.path.abspath(path_str))
    eff_name = (name or os.path.basename(resolved) or "custom").strip()
    eff_num = int(nummer) if nummer is not None else _path_instance_number(resolved)
    return {
        "nummer": eff_num,
        "name": eff_name,
        "ordner": resolved,
        "pfad": resolved,
    }


def registry_path():
    """Return the active instance registry path (`SHC_INSTANZEN_DATEI` when set, else `LISTE`)."""
    override = os.environ.get("SHC_INSTANZEN_DATEI", "").strip()
    if override:
        return override
    return LISTE


def _optional_list():
    try:
        return liste()
    except RuntimeError:
        return None


def liste():
    reg_path = registry_path()
    try:
        with open(reg_path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError) as fehler:
        raise RuntimeError("Instanzen-Liste nicht lesbar: %s (%s)" % (reg_path, fehler)) from fehler


def eintrag(wahl=None):
    """Listeneintrag zu Name, Nummer, Hillclimb-Alias oder explizitem Spielordner-Pfad.

    Ohne Angabe gilt `SHC_INSTANZ`, sonst 'vorgabe' aus VillageStudio/lib/instanzen.json.
    Archivierte Instanzen (3, 4, 5) und unbekannte Namen brechen weiterhin laut ab.
    """
    env_inst = os.environ.get("SHC_INSTANZ", "").strip()
    env_dir = os.environ.get("SHC_SPIELORDNER", "").strip()

    if wahl is not None:
        roh = str(wahl).strip()
        explicit_dir_override = ""
    else:
        roh = env_inst
        explicit_dir_override = env_dir

    # 1. Explicit existing directory passed directly as `wahl` or `SHC_INSTANZ`
    if roh and os.path.isdir(roh):
        return _dir_entry(roh)

    # 2. Registry lookup (VillageStudio/lib/instanzen.json) when available
    L = _optional_list()
    if not roh:
        if L is not None:
            roh = L["vorgabe"]
        elif explicit_dir_override and os.path.isdir(explicit_dir_override):
            return _dir_entry(explicit_dir_override)
        else:
            # Surface canonical registry error when neither registry nor explicit dir is present
            liste()

    low = roh.lower()
    if L is not None:
        for e in L["instanzen"]:
            if low == str(e["name"]).lower() or roh == str(e["nummer"]):
                return e
        for a in L.get("archiv", []):
            if roh == str(a["nummer"]):
                raise RuntimeError(
                    "Instanz %s liegt seit %s im Archiv: %s - aktiv sind %s"
                    % (roh, a["seit"], a["ordner"], ", ".join(x["name"] for x in L["instanzen"]))
                )

    # 3. Built-in deterministic Hillclimb workspace aliases (`hillclimb-vanilla`, `hillclimb-ascension`)
    if low in HILLCLIMB_INSTANCES:
        hc_num, hc_folder = HILLCLIMB_INSTANCES[low]
        hc_default = os.path.normpath(os.path.join(_ucp_root(), hc_folder))
        return {
            "nummer": hc_num,
            "name": low,
            "ordner": hc_folder,
            "pfad": hc_default,
        }

    # 4. Also accept explicit directory path matching `Hillclimb-Vanilla` / `Hillclimb-Ascension`
    #    relative to UCP_ROOT if caller passed `Hillclimb-Vanilla` directly.
    rel_ucp = os.path.normpath(os.path.join(_ucp_root(), roh))
    if low in ("hillclimb-vanilla", "hillclimb-ascension") or (
        roh in ("Hillclimb-Vanilla", "Hillclimb-Ascension") and os.path.isdir(rel_ucp)
    ):
        return _dir_entry(rel_ucp, name=low)

    if L is None:
        # Re-raise canonical registry unreadable error for non-directory unknown names
        liste()

    raise RuntimeError(
        "Instanz %r gibt es nicht - aktiv sind %s (%s)"
        % (
            roh,
            ", ".join("%s (%d)" % (x["name"], x["nummer"]) for x in L["instanzen"]),
            registry_path(),
        )
    )


def spielordner(wahl=None):
    if wahl is None:
        explicit = os.environ.get("SHC_SPIELORDNER", "").strip()
        if explicit and os.path.isdir(explicit):
            return os.path.normpath(os.path.abspath(explicit))
    e = wahl if isinstance(wahl, dict) else eintrag(wahl)
    if e.get("pfad"):
        return os.path.normpath(e["pfad"])
    ordner = e["ordner"]
    if os.path.isabs(ordner):
        return os.path.normpath(ordner)
    return os.path.join(liste()["stamm"], ordner)


def resolve_root(wahl=None):
    """Single canonical absolute root path for any instance name, Hillclimb alias, or directory."""
    if wahl is None:
        explicit = os.environ.get("SHC_SPIELORDNER", "").strip()
        if explicit and os.path.isdir(explicit):
            return os.path.normpath(os.path.abspath(explicit))
    return os.path.normpath(os.path.abspath(spielordner(wahl)))
