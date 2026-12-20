"""Paths shared by the relocated research bot; importing this module writes nothing.

The installed offline framework does not need a checkout. Existing live/research
modules do: their measured data and assets remain versioned beside the source.
"""

from __future__ import annotations

import os
from pathlib import Path

from selfaware.module_registry import MODULES


def workspace_root() -> Path:
    configured = os.environ.get("SELFAWARE_WORKSPACE")
    if configured:
        root = Path(configured).expanduser().resolve()
        if (
            not (root / "pyproject.toml").is_file()
            or not (root / "docs/relocations.json").is_file()
        ):
            raise FileNotFoundError(f"SELFAWARE_WORKSPACE is not a project checkout: {root}")
        return root
    for root in (*Path(__file__).resolve().parents, Path.cwd(), *Path.cwd().parents):
        if (root / "pyproject.toml").is_file() and (root / "docs/relocations.json").is_file():
            return root
    raise FileNotFoundError(
        "Current-bot tools require a checkout; set SELFAWARE_WORKSPACE to its root"
    )


ROOT = os.fspath(workspace_root())
DATA = os.path.join(ROOT, "data", "research")
STATE = os.path.abspath(os.environ.get("SELFAWARE_STATE_DIR", os.path.join(ROOT, "var", "legacy")))
VILLAGE_STUDIO = os.path.abspath(
    os.environ.get("SELFAWARE_VILLAGE_STUDIO_PATH", os.path.join(ROOT, "..", "VillageStudio"))
)
AI_ASSETS = os.path.join(ROOT, "assets", "ai")
# B-192 Schritt 6 (Daniel 15.11.2026): grosse Aufzeichnungen liegen neben dem Repo, nicht in git. Im Repo steht nur ihr
# Verzeichnis data/research/datenordner.json (selfaware.tools.checks.datenordner); darin dieselben Unterpfade wie im Repo.
DATEN = os.path.abspath(
    os.environ.get("SELFAWARE_DATEN_PATH", os.path.join(ROOT, "..", "Selfaware-AI-daten"))
)
AUGE_LAEUFE = os.path.join(DATEN, "data", "research", "auge_plan", "laeufe")
# The SHC lexicon (game knowledge read from the game code) lives in its own repo next to this one since 20.12.2026
# (Daniel: "die Selfaware zieht nur davon ihr wissen"); SHC_LEXICON_PATH points elsewhere.
LEXICON = os.path.abspath(
    os.environ.get("SHC_LEXICON_PATH", os.path.join(ROOT, "..", "shc-lexicon"))
)


def lexicon_file(*parts: str) -> str:
    """Path of a file in the SHC lexicon; stops loudly when it is not there instead of reading nothing."""
    path = os.path.join(LEXICON, *parts)
    if not os.path.exists(path):
        raise FileNotFoundError(
            f"SHC lexicon file missing: {path} (set SHC_LEXICON_PATH to the shc-lexicon checkout)"
        )
    return path


# Ghidra-Export der Codex-Pipeline (types.json, symbols.json, functions/). Daniel 22.11.2026 20:40 "Ja, umstellen": vorher stand der Ort
# fest in auge_feldkarte.py (Documents/ChatGPT/Village Studio/work/..., gibt es nicht mehr) - 211 Tests liefen still nicht. Gemessen
# 22.11. 20:38: der Export liegt unter Desktop/Work/engine-knowledge. SELFAWARE_GHIDRA_EXPORT setzt einen anderen Ort (B-167).
GHIDRA_EXPORT = os.path.abspath(
    os.environ.get(
        "SELFAWARE_GHIDRA_EXPORT",
        os.path.join(
            os.path.expanduser("~"), "Desktop", "Work", "engine-knowledge", "exports", "reference"
        ),
    )
)


def module_file(name: str) -> str:
    """Locate a registered former flat script, including source-comparison tools."""
    module = MODULES[name.removesuffix(".py")]
    return os.path.join(ROOT, "src", *module.split(".")) + ".py"


def module_command(name: str, *arguments: str) -> list[str]:
    """Use the active interpreter and package imports in every child process."""
    import sys

    return [sys.executable, "-u", "-m", MODULES[name.removesuffix(".py")], *arguments]
