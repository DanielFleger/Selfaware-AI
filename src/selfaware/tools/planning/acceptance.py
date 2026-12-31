"""Prüft eine Abnahme gegen die in main registrierten Etappen, ohne GitHub zu ändern."""

import json
import math
import re
import subprocess
from pathlib import Path

REQUIREMENTS_DIR = "docs/backlog/abnahme"  # source: docs/ABNAHME.md, Soll je Issue
STATUSES = {"bestanden", "verfehlt", "offen"}  # source: docs/ABNAHME.md, Prüfurteile
PASSED = "bestanden"  # source: docs/ABNAHME.md, einziges Urteil für einen Abschluss


def _unique_fields(pairs):
    fields = {}
    for key, value in pairs:
        if key in fields:
            raise ValueError(f"{key}: doppelter JSON-Schlüssel")
        fields[key] = value
    return fields


def _mapping(value, name):
    if not isinstance(value, dict) or not value:
        raise ValueError(f"{name}: nichtleeres Objekt erwartet")
    return value


def _nonempty_text(value):
    return isinstance(value, str) and bool(value.strip())


def _finite_number(value):
    return type(value) is int or (type(value) is float and math.isfinite(value))


def requirements(git, number):
    """Liest die beschlossene Fassung als unveränderlichen Git-Blob."""
    path = f"{REQUIREMENTS_DIR}/{number}.json"
    try:
        blob = git("rev-parse", "--verify", f"refs/heads/main:{path}")
    except subprocess.CalledProcessError:
        raise SystemExit(f"Abnahme #{number} offen: kein Soll in main unter {path}.") from None
    try:
        document = json.loads(git("cat-file", "blob", blob), object_pairs_hook=_unique_fields)
        return blob, _mapping(document.get("etappen"), "Soll-Etappen")
    except (AttributeError, ValueError, subprocess.CalledProcessError) as errors:
        raise SystemExit(f"Abnahme #{number} offen: ungültiges Soll ({errors}).") from None


def check(git, number, commit, report_path):
    """Gibt den geprüften vollständigen Commit und den Soll-Blob zurück oder sperrt."""
    blob, stages = requirements(git, number)
    if not report_path or not re.fullmatch(r"[a-fA-F0-9]{7,64}", commit):
        raise SystemExit(f"Abnahme #{number} offen: --commit und --abnahme sind erforderlich.")
    try:
        full_commit = git("rev-parse", "--verify", "--end-of-options", commit + "^{commit}")
        data = _mapping(
            json.loads(
                Path(report_path).read_text(encoding="utf-8-sig"), object_pairs_hook=_unique_fields
            ),
            "Abnahme",
        )
        if (data.get("issue"), data.get("soll_blob"), data.get("commit")) != (
            number,
            blob,
            full_commit,
        ):
            raise ValueError("Issue, Soll-Blob oder geprüfter Commit stimmen nicht überein")
        results = _mapping(data.get("etappen"), "Geprüfte Etappen")
        errors = _check_stages(stages, results)
    except (OSError, ValueError, subprocess.CalledProcessError) as errors:
        raise SystemExit(f"Abnahme #{number} offen: {errors}.") from None
    if errors:
        raise SystemExit(f"Abnahme #{number} offen.\n" + "\n".join(errors))
    return full_commit, blob


def _check_stages(stages, results):
    errors = [f"{name}: unbekannte Etappe" for name in sorted(results.keys() - stages.keys())]
    for name, checks in stages.items():
        checks = _mapping(checks, f"Soll-Etappe {name}")
        stage_results = _mapping(results[name], name) if name in results else {}
        errors += [
            f"{name}/{point}: unbekannter Prüfpunkt"
            for point in sorted(stage_results.keys() - checks.keys())
        ]
        for point, requirement in checks.items():
            key = f"{name}/{point}"
            requirement = _mapping(requirement, key)
            if not _nonempty_text(requirement.get("ziel")):
                raise ValueError(f"{key}: kein prüfbares Ziel im Soll")
            report = _mapping(stage_results[point], key) if point in stage_results else {}
            status = report.get("status")
            if status != PASSED:
                verdict = (
                    status
                    if isinstance(status, str) and status in STATUSES
                    else "Urteil fehlt oder ist ungültig"
                )
                errors.append(f"{key}: {verdict}")
                continue
            if not _nonempty_text(report.get("befund")) or not _nonempty_text(report.get("beleg")):
                errors.append(f"{key}: Befund oder Beleg fehlt")
            if "minimum" in requirement:
                minimum, value = requirement["minimum"], report.get("messwert")
                if not _finite_number(minimum):
                    raise ValueError(f"{key}: ungültiges Minimum im Soll")
                if not _finite_number(value) or value < minimum:
                    errors.append(f"{key}: Messwert muss mindestens {minimum:g} sein")
    return errors
