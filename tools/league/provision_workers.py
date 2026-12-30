"""Isolated parallel UCP 3.0.8 worker provisioner using NTFS directory junctions.

Provisions `N` isolated worker directories from a single read-only Stronghold
Crusader + UCP 3.0.8 installation:
- Links read-only asset folders (`gm`, `gfx`, `fx`, `binks`, `maps`, `aiv`, `aic`)
  via NTFS directory junctions (`mklink /J` on Windows; symlink fallback off Windows)
  so zero gigabytes of assets are duplicated.
- Creates a private `ucp/` tree (junctioning read-only `modules/` and `plugins/`,
  keeping writable `logs/`, `cache/`, `selfaware/` isolated per worker).
- Seeds a complete private `ucp-config.yml` from full UCP 3.0.8 defaults (never a
  minimal stub), locking `startResources.noAdvantage` symmetric gold and
  `ausgleich == 3` (`noAdvantage`) and `freeze_learning: true`.
- Produces launch argv with `--ucp-allow-multiple-instances` and
  `--ucp-game-data-path <worker_userdata>` (NEVER launches live game processes!).
"""

from __future__ import annotations

import copy
import os
import shutil
import stat
import subprocess
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from tools.league.verify_install import FAIR_AUSGLEICH_VALUE
from tools.ucp_series.yaml_codec import dump_yaml, parse_yaml

READONLY_ASSET_DIRS: tuple[str, ...] = ("gm", "gfx", "fx", "binks", "maps", "aiv", "aic")
READONLY_UCP_SUBDIRS: tuple[str, ...] = ("modules", "plugins")
READONLY_UCP_FILES: tuple[str, ...] = ("code.zip",)
PRIVATE_UCP_SUBDIRS: tuple[str, ...] = ("logs", "cache", "selfaware")


@dataclass(frozen=True)
class WorkerLayout:
    worker_id: str
    worker_dir: Path
    ucp_dir: Path
    userdata_dir: Path
    config_path: Path
    junctions: tuple[tuple[Path, Path], ...]
    launch_args: tuple[str, ...]
    linked_files: tuple[tuple[Path, Path], ...] = ()


def complete_ucp3_defaults(
    *,
    balance_mode: str = "vanilla",
    start_gold: int = 3000,
    freeze_learning: bool = True,
) -> dict[str, Any]:
    """Build a complete UCP 3.0.8 `ucp-config.yml` structure with fair symmetric defaults."""
    gold_brackets = {
        bracket: {
            "human": {"contents": {"value": int(start_gold)}},
            "computer": {"contents": {"value": int(start_gold)}},
        }
        for bracket in (
            "majorHumanAdvantage",
            "minorHumanAdvantage",
            "noAdvantage",
            "minorComputerAdvantage",
            "majorComputerAdvantage",
        )
    }
    load_order: list[dict[str, str]] = [
        {"extension": "luajit", "version": "1.0.0"},
        {"extension": "cffi", "version": "1.0.1"},
        {"extension": "ui", "version": "1.0.1"},
        {"extension": "map-extensions", "version": "1.2.3"},
        {"extension": "textResourceModifier", "version": "0.3.2"},
        {"extension": "files", "version": "1.5.1"},
        {"extension": "gmResourceModifier", "version": "0.3.2"},
        {"extension": "timeprovider", "version": "0.1.0"},
        {"extension": "winProcHandler", "version": "1.0.0"},
        {"extension": "graphicsApiReplacer", "version": "1.3.1"},
        {"extension": "startResources", "version": "1.0.3"},
        {"extension": "aicloader", "version": "1.1.11"},
        {"extension": "ucp2-legacy", "version": "2.15.5"},
        {"extension": "aivloader", "version": "1.1.1"},
        {"extension": "aiSwapper", "version": "1.5.0"},
        {"extension": "selfaware-engine", "version": "1.0.0"},
        {"extension": "Selfaware-AI-Core", "version": "1.0.0"},
    ]
    modules: dict[str, Any] = {
        "luajit": {
            "config": {
                "debugging": {
                    "lowLevelExceptions": {"enabled": {"contents": {"value": False}}},
                    "jit": {"disabled": {"contents": {"value": False}}},
                    "trace": {"enabled": {"contents": {"value": False}}},
                }
            }
        },
        "cffi": {
            "config": {
                "debugging": {
                    "logGC": {"contents": {"value": False}},
                    "tryExceptGC": {"contents": {"value": True}},
                }
            }
        },
        "timeprovider": {
            "config": {
                "limiterType": {"contents": {"value": "maxActionsPerLoop"}},
                "maxNumberOfActionsPerLoop": {"contents": {"value": 16}},
                "minFramesPerSecond": {"contents": {"value": 20}},
            }
        },
        "graphicsApiReplacer": {
            "config": {
                "window": {
                    "type": {"contents": {"value": "window"}},
                    "width": {"contents": {"value": 1280}},
                    "height": {"contents": {"value": 720}},
                    "continueOutOfFocus": {"contents": {"value": "continue"}},
                    "minimizeOnLostFocus": {"contents": {"value": False}},
                },
                "graphic": {
                    "api": {"contents": {"value": "DirectX"}},
                    "vsync": {"contents": {"value": False}},
                },
                "control": {"clipCursor": {"contents": {"value": False}}},
            }
        },
        "startResources": {
            "config": {
                "startGold": {
                    "normal": copy.deepcopy(gold_brackets),
                    "crusader": copy.deepcopy(gold_brackets),
                    "deathmatch": copy.deepcopy(gold_brackets),
                }
            }
        },
        "aivloader": {
            "config": {"fair_castle_choice": {"contents": {"value": True}}},
        },
        "selfaware-engine": {
            "config": {
                "fairness": {"profile": {"contents": {"value": "fair_vs_shc_ai"}}},
                "telemetry": {"enabled": {"contents": {"value": True}}},
            }
        },
    }
    plugins: dict[str, Any] = {"Selfaware-AI-Core": {"config": {}}}

    if balance_mode.lower() == "ascension":
        modules["rebalancer"] = {
            "config": {
                "balance_config_file_selector": {
                    "contents": {
                        "value": "ucp/plugins/Ascension-AI-Balance-*/resources/balance/ascension_ai.json"
                    }
                }
            }
        }
        plugins["Ascension-AI-Balance"] = {"config": {}}
        load_order.extend(
            [
                {"extension": "rebalancer", "version": "1.1.9"},
                {"extension": "Ascension-AI-Balance", "version": "1.2.0"},
            ]
        )

    section_body = {
        "league": {
            "ausgleich": FAIR_AUSGLEICH_VALUE,
            "freeze_learning": bool(freeze_learning),
            "balance_mode": balance_mode.lower(),
        },
        "modules": modules,
        "plugins": plugins,
        "load-order": load_order,
    }
    return {
        "meta": {"version": "1.0.0"},
        "active": True,
        "config-sparse": copy.deepcopy(section_body),
        "config-full": copy.deepcopy(section_body),
    }


def link_readonly_file(link_path: Path, target_path: Path, *, dry_run: bool = False) -> None:
    """Link a read-only file (`ucp/code.zip`) without duplicating bytes (hardlink -> copy fallback)."""
    if dry_run:
        return
    if link_path.exists() or link_path.is_symlink():
        link_path.unlink()
    link_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.link(target_path, link_path)
    except OSError:
        shutil.copy2(target_path, link_path)


def create_directory_junction(link_path: Path, target_path: Path, *, dry_run: bool = False) -> None:
    """Create a directory junction (`mklink /J` on Windows, symlink elsewhere)."""
    if dry_run:
        return
    if link_path.exists() or link_path.is_symlink():
        remove_junction_safe(link_path)
    link_path.parent.mkdir(parents=True, exist_ok=True)
    if sys.platform == "win32":
        proc = subprocess.run(
            ["cmd", "/c", "mklink", "/J", str(link_path), str(target_path)],
            capture_output=True,
            text=True,
        )
        if proc.returncode != 0:
            raise OSError(
                f"Failed creating NTFS junction {link_path} -> {target_path}: "
                f"{proc.stderr.strip() or proc.stdout.strip()}"
            )
    else:
        os.symlink(target_path, link_path, target_is_directory=True)


def _is_junction_or_symlink(path: Path) -> bool:
    if path.is_symlink():
        return True
    if sys.platform == "win32":
        try:
            st = os.lstat(path)
            reparse_flag = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x0400)
            return bool(getattr(st, "st_file_attributes", 0) & reparse_flag)
        except OSError:
            return False
    return False


def remove_junction_safe(path: Path) -> None:
    """Remove a directory junction or symlink WITHOUT deleting contents of its target."""
    if not path.exists() and not _is_junction_or_symlink(path):
        return
    if _is_junction_or_symlink(path):
        os.rmdir(path)
    elif path.is_dir():
        shutil.rmtree(path)
    else:
        path.unlink()


def build_launch_args(
    exe_path: Path,
    userdata_dir: Path,
    config_path: Path | None = None,
    *,
    extra_args: Sequence[str] = (),
) -> tuple[str, ...]:
    """Build UCP 3.0.8 multi-instance launch arguments (does NOT spawn any process)."""
    args: list[str] = [
        str(exe_path),
        "--ucp-allow-multiple-instances",
        "--ucp-game-data-path",
        str(userdata_dir),
    ]
    if config_path is not None:
        args.extend(["--ucp-config-file", str(config_path)])
    args.extend(extra_args)
    return tuple(args)


def provision_workers(
    base_install: Path | str,
    workers_root: Path | str,
    count: int,
    *,
    ucp_defaults_config: Path | str | None = None,
    balance_mode: str = "vanilla",
    start_gold: int = 3000,
    freeze_learning: bool = True,
    exe_name: str = "Stronghold Crusader.exe",
    dry_run: bool = False,
) -> list[WorkerLayout]:
    """Provision `count` isolated UCP 3.0.8 worker folders under `workers_root`."""
    if count < 1:
        raise ValueError(f"count must be >= 1, got {count}")

    base = Path(base_install).resolve()
    root = Path(workers_root).resolve()

    if ucp_defaults_config is not None:
        raw_cfg = parse_yaml(Path(ucp_defaults_config).read_text(encoding="utf-8"))
        if not isinstance(raw_cfg, Mapping):
            raise ValueError("ucp_defaults_config must parse to a YAML mapping")
        base_cfg: dict[str, Any] = copy.deepcopy(dict(raw_cfg))
        # Preserve BOTH config-sparse AND config-full so UCP 3.0.8 main.lua boots cleanly!
        if "config-sparse" not in base_cfg and "config-full" in base_cfg:
            base_cfg["config-sparse"] = copy.deepcopy(base_cfg["config-full"])
        if "config-full" not in base_cfg and "config-sparse" in base_cfg:
            base_cfg["config-full"] = copy.deepcopy(base_cfg["config-sparse"])
        for sec_key in ("config-sparse", "config-full"):
            sec = base_cfg.setdefault(sec_key, {})
            league_sec = sec.setdefault("league", {})
            league_sec["ausgleich"] = FAIR_AUSGLEICH_VALUE
            league_sec["freeze_learning"] = bool(freeze_learning)
            league_sec["balance_mode"] = balance_mode.lower()
    else:
        base_cfg = complete_ucp3_defaults(
            balance_mode=balance_mode,
            start_gold=start_gold,
            freeze_learning=freeze_learning,
        )

    layouts: list[WorkerLayout] = []
    for idx in range(count):
        worker_id = f"worker_{idx:02d}"
        w_dir = root / worker_id
        ucp_dir = w_dir / "ucp"
        userdata_dir = w_dir / "userdata"
        cfg_path = w_dir / "ucp-config.yml"
        junctions: list[tuple[Path, Path]] = []
        linked_files: list[tuple[Path, Path]] = []

        if not dry_run:
            w_dir.mkdir(parents=True, exist_ok=True)
            ucp_dir.mkdir(parents=True, exist_ok=True)
            userdata_dir.mkdir(parents=True, exist_ok=True)
            for sub in PRIVATE_UCP_SUBDIRS:
                (ucp_dir / sub).mkdir(parents=True, exist_ok=True)

        # Junction read-only asset folders that exist in base_install
        for folder in READONLY_ASSET_DIRS:
            target = base / folder
            if target.is_dir():
                link = w_dir / folder
                create_directory_junction(link, target, dry_run=dry_run)
                junctions.append((link, target))

        # Junction read-only UCP modules & plugins folders
        for sub in READONLY_UCP_SUBDIRS:
            target = base / "ucp" / sub
            if target.is_dir():
                link = ucp_dir / sub
                create_directory_junction(link, target, dry_run=dry_run)
                junctions.append((link, target))

        # Link read-only UCP runtime archive(s) such as ucp/code.zip when present
        for fname in READONLY_UCP_FILES:
            target_file = base / "ucp" / fname
            if target_file.is_file():
                link_file = ucp_dir / fname
                link_readonly_file(link_file, target_file, dry_run=dry_run)
                linked_files.append((link_file, target_file))

        # Write private ucp-config.yml seeded from complete UCP 3.0.8 defaults (both config-sparse & config-full)
        if not dry_run:
            worker_cfg = copy.deepcopy(base_cfg)
            for sec_key in ("config-sparse", "config-full"):
                worker_cfg.setdefault(sec_key, {}).setdefault("league", {})["worker_id"] = worker_id
            cfg_path.write_text(dump_yaml(worker_cfg), encoding="utf-8", newline="\n")

        exe_path = base / exe_name
        launch_args = build_launch_args(exe_path, userdata_dir, cfg_path)
        layouts.append(
            WorkerLayout(
                worker_id=worker_id,
                worker_dir=w_dir,
                ucp_dir=ucp_dir,
                userdata_dir=userdata_dir,
                config_path=cfg_path,
                junctions=tuple(junctions),
                launch_args=launch_args,
                linked_files=tuple(linked_files),
            )
        )

    return layouts


def teardown_workers(layouts: Sequence[WorkerLayout]) -> None:
    """Safely remove worker directories, file links, and junctions without touching base assets."""
    for layout in layouts:
        for link_file, _ in layout.linked_files:
            if link_file.exists() or link_file.is_symlink():
                link_file.unlink()
        for link_path, _ in layout.junctions:
            remove_junction_safe(link_path)
        if layout.worker_dir.exists():
            shutil.rmtree(layout.worker_dir)
