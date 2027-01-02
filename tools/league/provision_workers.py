"""Isolated parallel UCP 3.0.8 worker provisioner using hardlinks & NTFS junctions.

Provisions `N` isolated worker directories from a single read-only Stronghold
Crusader + UCP 3.0.8 installation so UCP3's `Core::setProcessDirectory` (which
sets the working directory to the EXE's own folder) keeps every worker 100%
isolated in its own directory:
- Hardlinks (copy fallback if cross-volume) root `*.exe` & `*.dll` binaries
  (`Stronghold Crusader.exe`, `binkw32.dll`, `mss32.dll`, `d3d*.dll`, etc.)
  into each `worker_dir` (~0 extra bytes on NTFS) so `exe_path` lives inside
  `worker_dir` rather than `base_install`.
- Links read-only asset folders (`gm`, `gfx`, `fx`, `binks`, `maps`, `aiv`, `aic`)
  via NTFS directory junctions (`mklink /J` on Windows; symlink fallback off Windows)
  without ever junctioning `ucp/`.
- Creates a private `worker_dir/ucp/` tree (junctioning read-only `ucp/modules/`
  and `ucp/plugins/`, hardlinking `ucp/code.zip`, and creating private
  `ucp/villagestudio/`, `ucp/logs/`, `ucp/cache/`, `ucp/selfaware/`, plus private
  `worker_dir/ucp/ucp-config.yml`).
- Seeds a complete private `ucp-config.yml` from full UCP 3.0.8 defaults (never a
  minimal stub), locking `startResources.noAdvantage` symmetric gold and
  `ausgleich == 3` (`noAdvantage`) and `freeze_learning: true`.
- Produces launch argv pointing to `worker_dir / "Stronghold Crusader.exe"` with
  `--ucp-allow-multiple-instances` and `--ucp-game-data-path <worker_userdata>`,
  adding `--ucp-no-security` ONLY when `allow_unsigned_modules=True` is explicitly
  requested (NEVER launches live game processes!).
"""

from __future__ import annotations

import copy
import os
import shutil
import stat
import subprocess
import sys
import zipfile
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from tools.league.verify_install import (
    BUNDLED_VILLAGESTUDIO_MODULE,
    FAIR_AUSGLEICH_VALUE,
    REPO_ROOT,
)
from tools.ucp_series.yaml_codec import dump_yaml, parse_yaml

PRIVATE_ROOT_DIRS: frozenset[str] = frozenset(
    {"ucp", "userdata", "logs", "saves", "screenshots", "cache", "temp"}
)
PRIVATE_ROOT_FILE_NAMES: frozenset[str] = frozenset(
    {"ucp-config.yml", "ucp3.log", "ucp3-error-log.log"}
)
PRIVATE_ROOT_FILE_SUFFIXES: frozenset[str] = frozenset({".log", ".dmp", ".tmp", ".bak"})
PRIVATE_UCP_SUBDIRS: tuple[str, ...] = ("logs", "cache", "selfaware", "villagestudio")
PRIVATE_UCP_EXCLUDED_DIRS: frozenset[str] = frozenset(
    {".cache", "logs", "cache", "selfaware", "villagestudio", "temp"}
)
PRIVATE_UCP_EXCLUDED_FILES: frozenset[str] = frozenset(
    {
        "ucp-config.yml",
        "ucp3.log",
        "ucp3-error-log.log",
        ".ucp-aob-cache",
        ".ucp-final-config-cache",
    }
)
# Retained for backward-compatible imports
ROOT_BINARY_EXTENSIONS: frozenset[str] = frozenset({".exe", ".dll"})
READONLY_ASSET_DIRS: tuple[str, ...] = (
    "gm",
    "gfx",
    "fx",
    "binks",
    "maps",
    "mapsExtreme",
    "aiv",
    "aic",
    "help",
    "manual",
    "soundtrack",
    "support",
)
READONLY_UCP_SUBDIRS: tuple[str, ...] = ("modules", "plugins", "resources")
READONLY_UCP_FILES: tuple[str, ...] = (
    "code.zip",
    "extension-store.yml",
    "extension-store.yml.sig",
    "ucp-version.yml",
)


@dataclass(frozen=True)
class WorkerLayout:
    worker_id: str
    worker_dir: Path
    exe_path: Path
    ucp_dir: Path
    userdata_dir: Path
    config_path: Path
    junctions: tuple[tuple[Path, Path], ...]
    launch_args: tuple[str, ...]
    linked_files: tuple[tuple[Path, Path], ...] = ()
    villagestudio_dir: Path | None = None


WorkerConfig = WorkerLayout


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
    if link_path.exists() or _is_junction_or_symlink(link_path):
        remove_junction_safe(link_path)
    link_path.parent.mkdir(parents=True, exist_ok=True)
    if sys.platform == "win32":
        proc = subprocess.run(
            ["cmd", "/c", "mklink", "/J", str(link_path), str(target_path)],
            capture_output=True,
            text=True,
            errors="replace",
        )
        if proc.returncode != 0:
            raise OSError(
                f"Failed creating NTFS junction {link_path} -> {target_path}: "
                f"{proc.stderr.strip() or proc.stdout.strip()}"
            )
    else:
        os.symlink(target_path, link_path, target_is_directory=True)


FILE_ATTRIBUTE_DIRECTORY = 0x0010
FILE_ATTRIBUTE_REPARSE_POINT = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x0400)


def _win32_file_attributes(path: Path) -> int | None:
    """Read Win32 file attributes without following junctions/symlinks (None off Windows or missing)."""
    if sys.platform != "win32":
        return None
    try:
        st = os.lstat(path)
        attrs = getattr(st, "st_file_attributes", None)
        if attrs is not None:
            return int(attrs)
    except FileNotFoundError:
        return None
    except OSError:
        pass
    try:
        import ctypes
        from ctypes import wintypes

        fn = ctypes.windll.kernel32.GetFileAttributesW
        fn.argtypes = [wintypes.LPCWSTR]
        fn.restype = wintypes.DWORD
        attrs = int(fn(str(path)))
        if attrs not in (0xFFFFFFFF, -1):
            return attrs
    except Exception:
        pass
    return None


def _is_reparse_or_symlink(path: Path) -> bool:
    """Return True if `path` is a symlink, NTFS junction, or Win32 reparse point (never following it)."""
    try:
        if path.is_symlink() or os.path.islink(path):
            return True
    except OSError:
        pass
    is_junc = getattr(path, "is_junction", None)
    if callable(is_junc):
        try:
            if is_junc():
                return True
        except OSError:
            pass
    attrs = _win32_file_attributes(path)
    if attrs is not None:
        return bool(attrs & FILE_ATTRIBUTE_REPARSE_POINT)
    return False


_is_junction_or_symlink = _is_reparse_or_symlink


def _assert_no_reparse_worker_root(
    worker_path: Path | str, *, base_install: Path | str | None = None
) -> Path:
    """Validate raw unresolved `worker_path` BEFORE calling `.resolve()`.

    Immediately raises `ValueError` if `worker_path` itself is a symlink or NTFS
    junction/reparse point, or if any existing non-shared ancestor along `worker_path`
    is a symlink/junction that would redirect provisioning writes elsewhere.
    """
    raw_dir = Path(os.path.abspath(str(worker_path)))
    if _is_reparse_or_symlink(raw_dir):
        raise ValueError(f"Refusing to provision into junction/symlink worker_dir: {raw_dir}")

    shared_ancestors: set[str] = set()
    if base_install is not None:
        raw_base = Path(os.path.abspath(str(base_install)))
        shared_ancestors = {os.path.normcase(str(anc)) for anc in (raw_base, *raw_base.parents)}

    for anc in raw_dir.parents:
        if anc == anc.parent:
            break
        if os.path.normcase(str(anc)) in shared_ancestors:
            continue
        if _is_reparse_or_symlink(anc):
            raise ValueError(
                f"Refusing to provision through junction/symlink ancestor '{anc}' "
                f"for worker_dir: {raw_dir}"
            )
    return raw_dir


def _detach_reparse_point(path: Path) -> None:
    """Detach ONLY a junction/symlink/reparse point itself — NEVER descends or deletes target contents."""
    if not _is_junction_or_symlink(path):
        raise RuntimeError(f"Refusing to detach non-reparse path: {path}")
    if sys.platform == "win32":
        attrs = _win32_file_attributes(path)
        is_dir_link = bool(attrs & FILE_ATTRIBUTE_DIRECTORY) if attrs is not None else path.is_dir()
        if is_dir_link:
            os.rmdir(path)
        else:
            try:
                os.unlink(path)
            except PermissionError:
                os.rmdir(path)
    else:
        os.unlink(path)


def _is_path_within(path: Path, parent: Path) -> bool:
    p = os.path.normcase(os.path.normpath(os.path.abspath(str(path))))
    base = os.path.normcase(os.path.normpath(os.path.abspath(str(parent))))
    try:
        return os.path.commonpath([p, base]) == base
    except ValueError:
        return False


def _assert_private_worker_target(
    worker_dir: Path,
    base_install: Path,
    target_path: Path,
    *,
    allow_leaf_reparse: bool = False,
) -> None:
    """Fail-closed guard ensuring `target_path` cannot mutate through any junction/symlink into `base_install`."""
    w_root = Path(os.path.abspath(str(worker_dir)))
    b_root = Path(base_install).resolve()
    t_abs = Path(os.path.abspath(str(target_path)))

    if _is_junction_or_symlink(w_root):
        raise RuntimeError(f"Refusing to provision into junction/symlink worker_dir: {w_root}")
    w_resolved = w_root.resolve()
    if _is_path_within(w_resolved, b_root):
        raise RuntimeError(
            f"Refusing to provision worker inside base_install: worker={w_resolved}, base={b_root}"
        )
    if not _is_path_within(t_abs, w_root):
        raise RuntimeError(f"Target path escapes worker_dir: target={t_abs}, worker={w_root}")

    rel = Path(os.path.relpath(str(t_abs), str(w_root)))
    if rel != Path("."):
        cur = w_root
        for part in rel.parts[:-1]:
            cur = cur / part
            if _is_junction_or_symlink(cur):
                raise RuntimeError(
                    f"Refusing to write through junction/symlink ancestor '{cur}' for target '{t_abs}'"
                )
        if not allow_leaf_reparse and _is_junction_or_symlink(t_abs):
            raise RuntimeError(f"Refusing to write directly to junction/symlink target: {t_abs}")

    resolved_parent = t_abs.parent.resolve()
    if not _is_path_within(resolved_parent, w_resolved) or _is_path_within(resolved_parent, b_root):
        raise RuntimeError(
            f"Resolved target parent escapes private worker root: parent={resolved_parent}, "
            f"worker={w_resolved}, base={b_root}"
        )
    if not allow_leaf_reparse and t_abs.exists():
        resolved_target = t_abs.resolve()
        if not _is_path_within(resolved_target, w_resolved) or _is_path_within(
            resolved_target, b_root
        ):
            raise RuntimeError(
                f"Resolved target escapes private worker root: target={resolved_target}, "
                f"worker={w_resolved}, base={b_root}"
            )


def _ensure_private_worker_dir(worker_dir: Path, base_install: Path, dir_path: Path) -> None:
    """Ensure `dir_path` is a real private directory inside `worker_dir`, detaching any legacy junction first."""
    if _is_junction_or_symlink(dir_path):
        _detach_reparse_point(dir_path)
    _assert_private_worker_target(worker_dir, base_install, dir_path, allow_leaf_reparse=False)
    dir_path.mkdir(parents=True, exist_ok=True)
    if _is_junction_or_symlink(dir_path):
        raise RuntimeError(f"Private worker directory is still a reparse point: {dir_path}")
    _assert_private_worker_target(worker_dir, base_install, dir_path, allow_leaf_reparse=False)


def remove_junction_safe(path: Path) -> None:
    """Remove a directory junction or symlink WITHOUT deleting contents of its target."""
    if not path.exists() and not _is_junction_or_symlink(path):
        return
    if _is_junction_or_symlink(path):
        _detach_reparse_point(path)
    elif path.is_dir():
        shutil.rmtree(path)
    else:
        path.unlink()


def build_launch_args(
    exe_path: Path,
    userdata_dir: Path,
    config_path: Path | None = None,
    *,
    allow_unsigned_modules: bool = False,
    extra_args: Sequence[str] = (),
) -> tuple[str, ...]:
    """Build UCP 3.0.8 multi-instance launch arguments (does NOT spawn any process).

    Unsigned local development modules (such as `selfaware-engine`) require
    `--ucp-no-security` under UCP 3.0.8. This flag is NEVER added silently; callers
    must explicitly opt in via `allow_unsigned_modules=True`.
    """
    args: list[str] = [
        str(exe_path),
        "--ucp-allow-multiple-instances",
        "--ucp-game-data-path",
        str(userdata_dir),
    ]
    if config_path is not None:
        args.extend(["--ucp-config-file", str(config_path)])
    if allow_unsigned_modules:
        args.append("--ucp-no-security")
    args.extend(extra_args)
    return tuple(args)


def _load_or_build_base_config(
    *,
    ucp_defaults_config: Path | str | None,
    balance_mode: str,
    start_gold: int,
    freeze_learning: bool,
) -> dict[str, Any]:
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
        return base_cfg
    return complete_ucp3_defaults(
        balance_mode=balance_mode,
        start_gold=start_gold,
        freeze_learning=freeze_learning,
    )


def provision_worker(
    base_install: Path | str,
    worker_dir: Path | str,
    *,
    worker_id: str | None = None,
    ucp_defaults_config: Path | str | None = None,
    base_cfg: Mapping[str, Any] | None = None,
    balance_mode: str = "vanilla",
    start_gold: int = 3000,
    freeze_learning: bool = True,
    exe_name: str = "Stronghold Crusader.exe",
    allow_unsigned_modules: bool = False,
    dry_run: bool = False,
    repo_root: Path | str | None = None,
) -> WorkerLayout:
    """Provision ONE fully isolated UCP 3.0.8 worker directory under `worker_dir`.

    Hardlinks (copy fallback) root `*.exe` and `*.dll` files from `base_install` into
    `worker_dir` so UCP3's `Core::setProcessDirectory` anchors to `worker_dir` instead
    of `base_install`. Read-only asset folders and `ucp/modules` + `ucp/plugins` are
    NTFS-junctioned while `worker_dir/ucp/`, `worker_dir/ucp/ucp-config.yml`, and
    `worker_dir/ucp/villagestudio/` remain completely private to this worker.
    """
    raw_worker_dir = _assert_no_reparse_worker_root(worker_dir, base_install=base_install)
    base = Path(base_install).resolve()
    w_dir = raw_worker_dir.resolve()
    wid = worker_id or w_dir.name
    ucp_dir = w_dir / "ucp"
    userdata_dir = w_dir / "userdata"
    villagestudio_dir = ucp_dir / "villagestudio"
    ucp_cfg_path = ucp_dir / "ucp-config.yml"
    root_cfg_path = w_dir / "ucp-config.yml"
    junctions: list[tuple[Path, Path]] = []
    linked_files: list[tuple[Path, Path]] = []

    resolved_base_cfg = (
        copy.deepcopy(dict(base_cfg))
        if base_cfg is not None
        else _load_or_build_base_config(
            ucp_defaults_config=ucp_defaults_config,
            balance_mode=balance_mode,
            start_gold=start_gold,
            freeze_learning=freeze_learning,
        )
    )

    if not dry_run:
        if _is_reparse_or_symlink(raw_worker_dir) or _is_reparse_or_symlink(w_dir):
            raise ValueError(
                f"Refusing to provision into junction/symlink worker_dir: {raw_worker_dir}"
            )
        if _is_path_within(w_dir, base):
            raise RuntimeError(
                f"Refusing to provision worker inside base_install: worker={w_dir}, base={base}"
            )
        w_dir.mkdir(parents=True, exist_ok=True)
        _ensure_private_worker_dir(w_dir, base, ucp_dir)
        _ensure_private_worker_dir(w_dir, base, userdata_dir)
        for sub in PRIVATE_UCP_SUBDIRS:
            _ensure_private_worker_dir(w_dir, base, ucp_dir / sub)
        _ensure_private_worker_dir(w_dir, base, ucp_dir / "modules")
        _ensure_private_worker_dir(w_dir, base, ucp_dir / "modules" / BUNDLED_VILLAGESTUDIO_MODULE)

    # Hardlink (copy fallback) ALL static root files from base_install into worker_dir
    # (Stronghold Crusader.exe, DLLs, cr.tex, faces.bmp, *.ani, *.cur, configpath.txt, etc.)
    # while skipping mutable per-worker config/log/dump files.
    if base.is_dir():
        for item in sorted(base.iterdir(), key=lambda p: p.name.lower()):
            low = item.name.lower()
            if item.is_file():
                if (
                    low in PRIVATE_ROOT_FILE_NAMES
                    or low.startswith("ucp-config.")
                    or item.suffix.lower() in PRIVATE_ROOT_FILE_SUFFIXES
                ):
                    continue
                dest = w_dir / item.name
                if not dry_run:
                    _assert_private_worker_target(w_dir, base, dest, allow_leaf_reparse=True)
                link_readonly_file(dest, item, dry_run=dry_run)
                linked_files.append((dest, item))
            elif item.is_dir():
                if low in PRIVATE_ROOT_DIRS:
                    continue
                link = w_dir / item.name
                if not dry_run:
                    _assert_private_worker_target(w_dir, base, link, allow_leaf_reparse=True)
                create_directory_junction(link, item, dry_run=dry_run)
                junctions.append((link, item))

    # Inside private worker_dir/ucp/:
    # - Create a REAL private `worker_dir/ucp/modules/` directory, junctioning every OTHER
    #   module subdirectory inside `ucp/modules/` while making `ucp/modules/villagestudio-0.1.0/`
    #   a PRIVATE copy synced with canonical repo `{init,logik,eye}.lua` (Astra P0 #1).
    #   Never junction `ucp/modules` as a single shared directory and NEVER write back into base_install!
    # - Junction other static subdirs (`plugins`, `resources`) and hardlink static UCP archives
    #   while keeping caches, logs, config, and `villagestudio/` 100% private per worker!
    base_ucp = base / "ucp"
    worker_modules_dir = ucp_dir / "modules"
    vs_mod_lower = BUNDLED_VILLAGESTUDIO_MODULE.lower()
    vs_zip_lower = f"{vs_mod_lower}.zip"
    if not dry_run:
        _ensure_private_worker_dir(w_dir, base, worker_modules_dir)
    if base_ucp.is_dir():
        for item in sorted(base_ucp.iterdir(), key=lambda p: p.name.lower()):
            low = item.name.lower()
            if item.is_dir():
                if low in PRIVATE_UCP_EXCLUDED_DIRS:
                    continue
                if low == "modules":
                    for mod_item in sorted(item.iterdir(), key=lambda p: p.name.lower()):
                        m_low = mod_item.name.lower()
                        if m_low in (vs_mod_lower, vs_zip_lower):
                            continue
                        if mod_item.is_dir():
                            m_link = worker_modules_dir / mod_item.name
                            if not dry_run:
                                _assert_private_worker_target(
                                    w_dir, base, m_link, allow_leaf_reparse=True
                                )
                            create_directory_junction(m_link, mod_item, dry_run=dry_run)
                            junctions.append((m_link, mod_item))
                        elif mod_item.is_file():
                            m_file = worker_modules_dir / mod_item.name
                            if not dry_run:
                                _assert_private_worker_target(
                                    w_dir, base, m_file, allow_leaf_reparse=True
                                )
                            link_readonly_file(m_file, mod_item, dry_run=dry_run)
                            linked_files.append((m_file, mod_item))
                    continue
                link = ucp_dir / item.name
                if not dry_run:
                    _assert_private_worker_target(w_dir, base, link, allow_leaf_reparse=True)
                create_directory_junction(link, item, dry_run=dry_run)
                junctions.append((link, item))
            elif item.is_file():
                if (
                    low in PRIVATE_UCP_EXCLUDED_FILES
                    or low.startswith("ucp-config.")
                    or item.suffix.lower() in PRIVATE_ROOT_FILE_SUFFIXES
                ):
                    continue
                link_file = ucp_dir / item.name
                if not dry_run:
                    _assert_private_worker_target(w_dir, base, link_file, allow_leaf_reparse=True)
                link_readonly_file(link_file, item, dry_run=dry_run)
                linked_files.append((link_file, item))

    # Astra P0 #1 & P0 #3: Copy canonical repo `logik.lua` and `eye.lua` directly into private
    # `worker_dir/ucp/villagestudio/` AND create a private `worker_dir/ucp/modules/villagestudio-0.1.0/`
    # synced with canonical repo `init.lua`, `logik.lua`, and `eye.lua` (preserving base metadata
    # such as `definition.yml` without ever writing through a junction into base_install!).
    canon_root = REPO_ROOT if repo_root is None else Path(repo_root)
    canon_init_src = canon_root / "bridge" / "villagestudio" / "init.lua"
    canon_logik_src = canon_root / "bridge" / "villagestudio" / "logik.lua"
    canon_eye_src = canon_root / "ai" / "eye" / "eye.lua"

    worker_vs_mod = worker_modules_dir / BUNDLED_VILLAGESTUDIO_MODULE
    base_vs_mod = base_ucp / "modules" / BUNDLED_VILLAGESTUDIO_MODULE
    base_vs_zip = base_ucp / "modules" / f"{BUNDLED_VILLAGESTUDIO_MODULE}.zip"
    overridden_mod_lua = {"init.lua", "logik.lua", "eye.lua"}
    if not dry_run:
        _ensure_private_worker_dir(w_dir, base, worker_vs_mod)
        if base_vs_mod.is_dir():
            for sub in sorted(base_vs_mod.rglob("*"), key=lambda p: str(p).lower()):
                rel = sub.relative_to(base_vs_mod)
                if len(rel.parts) == 1 and rel.name.lower() in overridden_mod_lua:
                    continue
                dst = worker_vs_mod / rel
                if sub.is_dir():
                    _ensure_private_worker_dir(w_dir, base, dst)
                elif sub.is_file():
                    _ensure_private_worker_dir(w_dir, base, dst.parent)
                    if dst.exists() or _is_junction_or_symlink(dst):
                        remove_junction_safe(dst)
                    _assert_private_worker_target(w_dir, base, dst)
                    shutil.copy2(sub, dst)
        elif base_vs_zip.is_file():
            try:
                with zipfile.ZipFile(base_vs_zip, "r") as zf:
                    for info in zf.infolist():
                        if info.is_dir():
                            continue
                        norm = info.filename.replace("\\", "/").lstrip("/")
                        parts = [p for p in norm.split("/") if p and p != ".."]
                        if not parts:
                            continue
                        if parts[0].lower() == vs_mod_lower and len(parts) > 1:
                            parts = parts[1:]
                        if len(parts) == 1 and parts[0].lower() in overridden_mod_lua:
                            continue
                        dst = worker_vs_mod.joinpath(*parts)
                        _ensure_private_worker_dir(w_dir, base, dst.parent)
                        if dst.exists() or _is_junction_or_symlink(dst):
                            remove_junction_safe(dst)
                        _assert_private_worker_target(w_dir, base, dst)
                        dst.write_bytes(zf.read(info))
            except zipfile.BadZipFile:
                pass

    canonical_mod_sources: dict[str, Path] = {
        "init.lua": canon_init_src,
        "logik.lua": canon_logik_src,
        "eye.lua": canon_eye_src,
    }
    for lua_name, canon_src in canonical_mod_sources.items():
        if canon_src.is_file():
            dest_mod_lua = worker_vs_mod / lua_name
            if not dry_run:
                _ensure_private_worker_dir(w_dir, base, dest_mod_lua.parent)
                if dest_mod_lua.exists() or _is_junction_or_symlink(dest_mod_lua):
                    remove_junction_safe(dest_mod_lua)
                _assert_private_worker_target(w_dir, base, dest_mod_lua)
                shutil.copy2(canon_src, dest_mod_lua)
            linked_files.append((dest_mod_lua, canon_src))

    canonical_bridge_sources: dict[str, Path] = {
        "logik.lua": canon_logik_src,
        "eye.lua": canon_eye_src,
    }
    installed_canonical_lua: set[str] = set()
    for lua_name, canon_src in canonical_bridge_sources.items():
        if canon_src.is_file():
            dest_lua = villagestudio_dir / lua_name
            if not dry_run:
                _ensure_private_worker_dir(w_dir, base, dest_lua.parent)
                if dest_lua.exists() or _is_junction_or_symlink(dest_lua):
                    remove_junction_safe(dest_lua)
                _assert_private_worker_target(w_dir, base, dest_lua)
                shutil.copy2(canon_src, dest_lua)
            linked_files.append((dest_lua, canon_src))
            installed_canonical_lua.add(lua_name.lower())

    # Link any remaining read-only helper Lua scripts from base_install without overriding
    # canonical `logik.lua` / `eye.lua`.
    base_vs = base / "ucp" / "villagestudio"
    if base_vs.is_dir():
        for lua_file in sorted(base_vs.glob("*.lua"), key=lambda p: p.name.lower()):
            if lua_file.is_file() and lua_file.name.lower() not in installed_canonical_lua:
                dest_lua = villagestudio_dir / lua_file.name
                if not dry_run:
                    _assert_private_worker_target(w_dir, base, dest_lua, allow_leaf_reparse=True)
                link_readonly_file(dest_lua, lua_file, dry_run=dry_run)
                linked_files.append((dest_lua, lua_file))

    # Write private ucp-config.yml inside worker_dir/ucp/ (and worker_dir/ for default UCP3 lookup)
    if not dry_run:
        worker_cfg = copy.deepcopy(resolved_base_cfg)
        for sec_key in ("config-sparse", "config-full"):
            worker_cfg.setdefault(sec_key, {}).setdefault("league", {})["worker_id"] = wid
        dumped_cfg = dump_yaml(worker_cfg)
        for cfg_target in (ucp_cfg_path, root_cfg_path):
            if cfg_target.exists() or _is_junction_or_symlink(cfg_target):
                remove_junction_safe(cfg_target)
            _assert_private_worker_target(w_dir, base, cfg_target)
            cfg_target.write_text(dumped_cfg, encoding="utf-8", newline="\n")

    exe_path = w_dir / exe_name
    launch_args = build_launch_args(
        exe_path,
        userdata_dir,
        ucp_cfg_path,
        allow_unsigned_modules=allow_unsigned_modules,
    )
    return WorkerLayout(
        worker_id=wid,
        worker_dir=w_dir,
        exe_path=exe_path,
        ucp_dir=ucp_dir,
        userdata_dir=userdata_dir,
        config_path=ucp_cfg_path,
        junctions=tuple(junctions),
        launch_args=launch_args,
        linked_files=tuple(linked_files),
        villagestudio_dir=villagestudio_dir,
    )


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
    allow_unsigned_modules: bool = False,
    dry_run: bool = False,
    repo_root: Path | str | None = None,
) -> list[WorkerLayout]:
    """Provision `count` isolated UCP 3.0.8 worker folders under `workers_root`."""
    if count < 1:
        raise ValueError(f"count must be >= 1, got {count}")

    raw_workers_root = _assert_no_reparse_worker_root(workers_root, base_install=base_install)
    base = Path(base_install).resolve()
    root = raw_workers_root.resolve()
    base_cfg = _load_or_build_base_config(
        ucp_defaults_config=ucp_defaults_config,
        balance_mode=balance_mode,
        start_gold=start_gold,
        freeze_learning=freeze_learning,
    )

    layouts: list[WorkerLayout] = []
    for idx in range(count):
        worker_id = f"worker_{idx:02d}"
        layouts.append(
            provision_worker(
                base,
                root / worker_id,
                worker_id=worker_id,
                base_cfg=base_cfg,
                balance_mode=balance_mode,
                start_gold=start_gold,
                freeze_learning=freeze_learning,
                exe_name=exe_name,
                allow_unsigned_modules=allow_unsigned_modules,
                dry_run=dry_run,
                repo_root=repo_root,
            )
        )
    return layouts


def _strip_nested_junctions(root: Path) -> None:
    """Walk `root` top-down and remove any junctions/symlinks without descending into targets."""
    if not root.exists():
        return
    stack = [root]
    while stack:
        cur = stack.pop()
        try:
            entries = list(cur.iterdir())
        except OSError:
            continue
        for entry in entries:
            if _is_junction_or_symlink(entry):
                remove_junction_safe(entry)
            elif entry.is_dir():
                stack.append(entry)


def teardown_worker(worker: WorkerLayout | Path | str) -> None:
    """Safely remove one worker directory, hardlinks, and junctions without touching `base_install`."""
    if isinstance(worker, WorkerLayout):
        for link_file, _ in worker.linked_files:
            if link_file.exists() or link_file.is_symlink():
                link_file.unlink()
        for link_path, _ in worker.junctions:
            remove_junction_safe(link_path)
        w_dir = worker.worker_dir
    else:
        w_dir = Path(worker)

    if w_dir.exists():
        _strip_nested_junctions(w_dir)
        shutil.rmtree(w_dir)


def teardown_workers(layouts: Sequence[WorkerLayout]) -> None:
    """Safely remove worker directories, file links, and junctions without touching base assets."""
    for layout in layouts:
        teardown_worker(layout)
