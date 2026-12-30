"""Reusable UCP 3.0.8 installation, config, balance & Win32 dialog-watcher validator.

Zero third-party dependencies (stdlib + optional Win32 ctypes).
Checks:
1. `ucp-config.yml` `load-order` files exist on disk (dir or `.zip`).
2. Transitive dependencies from every active extension's `definition.yml` are
   present AND load strictly before their dependents.
3. `startResources` fair `noAdvantage` lock (`human == computer`) AND skirmish
   fairness setting `ausgleich == 3` (`noAdvantage`).
4. `Ascension-AI-Balance` / `rebalancer` JSON has ZERO deprecated/removed keys
   (`fortificationDamagePenalty`, `population_gathering_rate`, etc.).
5. Vanilla-Retraced maps are present in the install.
6. Win32 blocking-dialog watcher helper (with injectable window source for offline tests).
"""

from __future__ import annotations

import json
import re
import sys
import zipfile
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from tools.ucp_series.yaml_codec import YamlParseError, parse_yaml

# Builtin UCP 3.0.8 runtime dependencies supplied by the loader/GUI rather than extensions.
BUILTIN_EXTENSIONS: frozenset[str] = frozenset({"framework", "frontend"})

# Skirmish advantage index in Stronghold Crusader: 3 == noAdvantage (fair equal start).
FAIR_AUSGLEICH_VALUE = 3

# Removed / deprecated rebalancer-1.1.9 keys (sourced from S:/Projects/UCP/rebalancer/init.lua).
DEPRECATED_REBALANCER_KEYS: frozenset[str] = frozenset(
    {
        "fortificationDamagePenalty",
        "population_gathering_rate",
        "legacyTaxCurve",
        "oldUnitCosts",
    }
)

DEFAULT_VANILLA_RETRACED_MAPS: tuple[str, ...] = (
    "Green Haven.map",
    "Arnon River.map",
    "Great Euphrates.map",
    "Dunes of Nicaea.map",
)

# Static game/UCP3 files required for Stronghold Crusader + UCP 3.0.8 to boot cleanly in secure mode.
REQUIRED_BOOT_FILES: tuple[str, ...] = (
    "cr.tex",
    "ucp/code.zip",
    "ucp/extension-store.yml",
    "ucp/extension-store.yml.sig",
    "ucp/ucp-version.yml",
)

# Typical Win32 modal crash / error dialog titles & classes that stall unattended workers.
BLOCKING_DIALOG_CLASSES: frozenset[str] = frozenset({"#32770"})
BLOCKING_DIALOG_KEYWORDS: tuple[str, ...] = (
    "error",
    "exception",
    "crash",
    "fatal",
    "lua",
    "ucp",
    "stronghold crusader has stopped working",
    "directdraw",
    "assertion failed",
)
# Security / unsigned-module prompts MUST NEVER be auto-dismissed or bypassed by DialogWatcher.
SECURITY_DIALOG_KEYWORDS: tuple[str, ...] = (
    "security",
    "unsigned",
    "signature",
    "trust",
    "permission",
)


# Required modern bridge capability tokens in `logik.lua` and `eye.lua`.
REQUIRED_LOGIK_CAPABILITIES: tuple[str, ...] = (
    "startGold",
    "snap",
    "stance",
    "reloadSiege",
)
REQUIRED_EYE_CAPABILITIES: tuple[str, ...] = ("game_over",)


@dataclass(frozen=True)
class InstallReport:
    ok: bool
    install_dir: Path
    balance_mode: str
    load_order_count: int
    errors: tuple[str, ...]
    warnings: tuple[str, ...]
    maps_found: tuple[str, ...]
    unsigned_modules: tuple[str, ...] = ()
    bridge_capabilities_ok: bool = True
    bridge_capability_errors: tuple[str, ...] = ()


_LUA_BLOCK_COMMENT_RE = re.compile(r"--\[(=*)\[.*?\]\1\]", re.DOTALL)
_LUA_LINE_COMMENT_RE = re.compile(r"--[^\n]*")
_LUA_STRING_RE = re.compile(
    r'\[(=*)\[.*?\]\1\]|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'',
    re.DOTALL,
)


def _strip_lua_comments(src: str) -> str:
    return _LUA_LINE_COMMENT_RE.sub("", _LUA_BLOCK_COMMENT_RE.sub("", src))


def _strip_lua_comments_and_strings(src: str) -> str:
    no_comments = _strip_lua_comments(src)
    return _LUA_STRING_RE.sub('""', no_comments)


def check_bridge_capabilities(install_dir: Path | str) -> tuple[bool, tuple[str, ...]]:
    """Verify the installed `logik.lua` and `eye.lua` contain executable PR #7 handlers
    (stripping comments and string literals for `logik.lua`, and verifying serialized JSON
    format + output for `eye.lua`)."""
    root = Path(install_dir)
    vs_dir = root / "ucp" / "villagestudio"
    errors: list[str] = []
    logik_path = vs_dir / "logik.lua"
    eye_path = vs_dir / "eye.lua"
    if not logik_path.is_file():
        errors.append(f"Missing bridge script: {logik_path}")
    else:
        raw_logik = logik_path.read_text(encoding="utf-8", errors="replace")
        logik_code = _strip_lua_comments_and_strings(raw_logik)
        for cap in REQUIRED_LOGIK_CAPABILITIES:
            # Must appear as an actual code branch/field check on a table (not inside comments/strings)
            pat = re.compile(rf"\b[A-Za-z_][A-Za-z0-9_]*\.\s*{re.escape(cap)}\b")
            if not pat.search(logik_code):
                errors.append(f"Outdated bridge logik.lua missing executable handler '{cap}'")
    if not eye_path.is_file():
        errors.append(f"Missing bridge eye script: {eye_path}")
    else:
        eye_no_comments = _strip_lua_comments(
            eye_path.read_text(encoding="utf-8", errors="replace")
        )
        for cap in REQUIRED_EYE_CAPABILITIES:
            # Must appear as an actual serialized JSON key `"game_over":` (not just a dead local variable)
            pat = re.compile(rf'["\']{re.escape(cap)}["\']\s*:')
            if not pat.search(eye_no_comments):
                errors.append(f"Outdated bridge eye.lua missing serialized field '{cap}'")
    return (not errors, tuple(errors))


def _declares_aiswapper_troops(cfg_doc: Any) -> list[str]:
    """Return declared `aiSwapper` `startTroops` root paths from a parsed `config.yml`, if any."""
    if not isinstance(cfg_doc, Mapping):
        return []
    ai_map = (
        cfg_doc.get("config-sparse", {})
        .get("modules", {})
        .get("aiSwapper", {})
        .get("config", {})
        .get("ai", {})
    )
    if not isinstance(ai_map, Mapping):
        return []
    roots: list[str] = []
    for entry in ai_map.values():
        if not isinstance(entry, Mapping):
            continue
        st = entry.get("startTroops")
        if not isinstance(st, Mapping):
            continue
        contents = st.get("contents") if isinstance(st.get("contents"), Mapping) else st
        sv = contents.get("suggested-value", contents.get("value"))
        if isinstance(sv, Mapping) and sv.get("active", True):
            roots.append(str(sv.get("root", "")))
    return roots


def check_equal_start_troops(ucp_dir: Path | str) -> tuple[bool, tuple[str, ...]]:
    """Verify all installed personality plugins (dirs & zips, discovered by metadata OR `Selfaware-AI-*`
    naming) declare valid `character.json` resources with identical `startTroops`."""
    plugins_dir = Path(ucp_dir) / "plugins"
    if not plugins_dir.is_dir():
        return True, ()
    seen: list[tuple[str, dict[str, Any]]] = []
    errors: list[str] = []

    for item in sorted(plugins_dir.iterdir()):
        if item.is_dir():
            cfg_path = item / "config.yml"
            declared_roots: list[str] = []
            if cfg_path.is_file():
                try:
                    declared_roots = _declares_aiswapper_troops(
                        parse_yaml(cfg_path.read_text(encoding="utf-8"))
                    )
                except Exception as exc:
                    errors.append(f"{item.name}: failed parsing config.yml: {exc}")
            ai_root = item / "resources" / "ai"
            is_personality = bool(declared_roots) or (
                item.name.startswith("Selfaware-AI-") and ai_root.is_dir()
            )
            if not is_personality:
                continue
            char_files = sorted(ai_root.glob("*/character.json")) if ai_root.is_dir() else []
            if not char_files:
                errors.append(f"{item.name}: missing resources/ai/*/character.json")
                continue
            for char_file in char_files:
                label = f"{item.name}/{char_file.parent.name}"
                try:
                    data = json.loads(char_file.read_text(encoding="utf-8"))
                except Exception as exc:
                    errors.append(f"{label}: failed parsing character.json: {exc}")
                    continue
                troops = data.get("startTroops") if isinstance(data, dict) else None
                if not isinstance(troops, dict) or not troops:
                    errors.append(f"{label}: missing or empty startTroops")
                    continue
                seen.append((label, troops))
        elif item.is_file() and item.suffix.lower() == ".zip":
            try:
                with zipfile.ZipFile(item, "r") as zf:
                    names = zf.namelist()
                    declared_roots = []
                    cfg_members = [m for m in names if m.replace("\\", "/").endswith("config.yml")]
                    for cm in cfg_members:
                        try:
                            declared_roots.extend(
                                _declares_aiswapper_troops(parse_yaml(zf.read(cm).decode("utf-8")))
                            )
                        except Exception as exc:
                            errors.append(f"{item.name}:{cm}: failed parsing config.yml: {exc}")
                    members = sorted(
                        m
                        for m in names
                        if "/resources/ai/" in ("/" + m.replace("\\", "/"))
                        and m.replace("\\", "/").endswith("/character.json")
                    )
                    has_ai_dir = any(
                        "/resources/ai/" in ("/" + m.replace("\\", "/")) for m in names
                    )
                    is_personality = bool(declared_roots) or (
                        item.name.startswith("Selfaware-AI-") and has_ai_dir
                    )
                    if not is_personality:
                        continue
                    if not members:
                        errors.append(f"{item.name}: missing resources/ai/*/character.json")
                    for member in members:
                        label = f"{item.name}:{member}"
                        data = json.loads(zf.read(member).decode("utf-8"))
                        troops = data.get("startTroops") if isinstance(data, dict) else None
                        if not isinstance(troops, dict) or not troops:
                            errors.append(f"{label}: missing or empty startTroops")
                            continue
                        seen.append((label, troops))
            except Exception as exc:
                errors.append(f"{item.name}: failed reading zip: {exc}")

    if len(seen) > 1:
        ref_name, ref_troops = seen[0]
        for pname, troops in seen[1:]:
            if troops != ref_troops:
                errors.append(
                    f"Unequal startTroops between '{ref_name}' and '{pname}': {ref_troops} != {troops}"
                )
    return (not errors, tuple(errors))


def verify_ausgleich_fair(ausgleich: int | None) -> tuple[bool, str]:
    """Verify the skirmish advantage setting equals `3` (`noAdvantage`)."""
    if ausgleich is None:
        return False, "Missing skirmish ausgleich setting (expected 3 == noAdvantage)"
    if int(ausgleich) != FAIR_AUSGLEICH_VALUE:
        return (
            False,
            f"Unfair skirmish ausgleich={ausgleich} (must equal {FAIR_AUSGLEICH_VALUE} == noAdvantage)",
        )
    return True, "ausgleich=3 (noAdvantage)"


def _find_extension_artifact(ucp_dir: Path, name: str, version: str | None) -> Path | None:
    candidates: list[Path] = []
    for sub in ("modules", "plugins"):
        base = ucp_dir / sub
        if not base.is_dir():
            continue
        if version:
            for exact in (base / f"{name}-{version}", base / f"{name}-{version}.zip"):
                if exact.exists():
                    return exact
        exact_plain = base / name
        if exact_plain.exists():
            return exact_plain
        for item in sorted(base.iterdir()):
            stem = item.name[:-4] if item.name.endswith(".zip") else item.name
            if stem == name or stem.startswith(f"{name}-"):
                candidates.append(item)
    return candidates[0] if candidates else None


def _read_definition_from_artifact(artifact: Path) -> dict[str, Any] | None:
    if artifact.is_dir():
        def_path = artifact / "definition.yml"
        if not def_path.is_file():
            return None
        parsed = parse_yaml(def_path.read_text(encoding="utf-8"))
        return parsed if isinstance(parsed, dict) else None
    if artifact.is_file() and artifact.suffix.lower() == ".zip":
        with zipfile.ZipFile(artifact, "r") as zf:
            for member in zf.namelist():
                norm = member.replace("\\", "/")
                if norm == "definition.yml" or norm.endswith("/definition.yml"):
                    if norm.count("/") <= 1:
                        text = zf.read(member).decode("utf-8")
                        parsed = parse_yaml(text)
                        return parsed if isinstance(parsed, dict) else None
    return None


def check_rebalancer_deprecated_keys(balance_json: Mapping[str, Any]) -> tuple[str, ...]:
    """Recursively scan a rebalancer JSON payload for removed/deprecated keys."""
    found: list[str] = []

    def _walk(obj: Any, prefix: str) -> None:
        if isinstance(obj, Mapping):
            for k, v in obj.items():
                key_str = str(k)
                path = f"{prefix}.{key_str}" if prefix else key_str
                if key_str in DEPRECATED_REBALANCER_KEYS:
                    found.append(f"Deprecated rebalancer key '{path}'")
                _walk(v, path)
        elif isinstance(obj, list):
            for idx, item in enumerate(obj):
                _walk(item, f"{prefix}[{idx}]")

    _walk(balance_json, "")
    return tuple(found)


def _extract_val(node: Any) -> Any:
    if not isinstance(node, Mapping):
        return None
    contents = node.get("contents")
    if isinstance(contents, Mapping):
        if "value" in contents:
            return contents["value"]
        if "suggested-value" in contents:
            return contents["suggested-value"]
    return None


def _check_start_resources_fair_lock(cfg: Mapping[str, Any]) -> list[str]:
    errors: list[str] = []
    section = cfg.get("config-full") or cfg.get("config-sparse") or {}
    modules = section.get("modules") or {}
    sr = modules.get("startResources") or {}
    sr_cfg = sr.get("config") or {}
    start_gold = sr_cfg.get("startGold") or {}
    if not start_gold:
        errors.append("startResources.config.startGold missing (cannot verify noAdvantage lock)")
        return errors

    for mode in ("normal", "crusader", "deathmatch"):
        mode_tbl = start_gold.get(mode)
        if not isinstance(mode_tbl, Mapping):
            errors.append(f"startResources.startGold.{mode} missing")
            continue
        no_adv = mode_tbl.get("noAdvantage")
        if not isinstance(no_adv, Mapping):
            errors.append(f"startResources.startGold.{mode}.noAdvantage missing")
            continue
        human_val = _extract_val(no_adv.get("human"))
        comp_val = _extract_val(no_adv.get("computer"))
        if human_val is None or comp_val is None:
            errors.append(
                f"startResources.startGold.{mode}.noAdvantage missing human/computer value"
            )
        elif int(human_val) != int(comp_val):
            errors.append(
                f"Unfair startResources.startGold.{mode}.noAdvantage: human={human_val} != computer={comp_val}"
            )
    return errors


def _discover_maps(install_dir: Path) -> set[str]:
    found: set[str] = set()
    search_dirs = [install_dir / "maps"]
    plugins_dir = install_dir / "ucp" / "plugins"
    if plugins_dir.is_dir():
        for p in plugins_dir.iterdir():
            if p.is_dir() and "vanilla-retraced" in p.name.lower():
                search_dirs.append(p / "resources" / "maps")
    for d in search_dirs:
        if d.is_dir():
            for mp in d.glob("*.map"):
                found.add(mp.name)
    return found


def _is_module_signed(
    artifact: Path,
    defn: Mapping[str, Any] | None,
    ucp_dir: Path,
    ext_name: str,
    ext_ver: str | None,
) -> bool:
    """Return True if a UCP3 module carries signature metadata or a signature file."""
    if isinstance(defn, Mapping):
        sig_field = defn.get("signature")
        if isinstance(sig_field, str) and sig_field.strip():
            return True
        if defn.get("signed") is True:
            return True

    # Sidecar signature next to artifact or in ucp/signatures/
    if Path(f"{artifact}.sig").is_file():
        return True
    sig_dir = ucp_dir / "signatures"
    if sig_dir.is_dir():
        candidates = [sig_dir / f"{ext_name}.sig"]
        if ext_ver:
            candidates.append(sig_dir / f"{ext_name}-{ext_ver}.sig")
        if any(c.is_file() for c in candidates):
            return True

    if artifact.is_dir():
        return any(artifact.glob("*.sig"))
    if artifact.is_file() and artifact.suffix.lower() == ".zip":
        try:
            with zipfile.ZipFile(artifact, "r") as zf:
                return any(member.lower().endswith(".sig") for member in zf.namelist())
        except zipfile.BadZipFile:
            return False
    return False


def verify_install(
    install_dir: Path | str,
    *,
    balance_mode: str = "vanilla",
    required_maps: Sequence[str] | None = DEFAULT_VANILLA_RETRACED_MAPS,
    ausgleich: int | None = FAIR_AUSGLEICH_VALUE,
    require_start_resources: bool = True,
    require_frozen_learning: bool = True,
    require_signed_modules: bool = False,
    require_boot_files: bool = True,
    require_modern_bridge: bool = False,
    require_equal_start_troops: bool = False,
) -> InstallReport:
    """Validate a UCP 3.0.8 worker or base game installation."""
    root = Path(install_dir)
    errors: list[str] = []
    warnings: list[str] = []
    unsigned_modules: list[str] = []

    ucp_cfg_path = root / "ucp" / "ucp-config.yml"
    root_cfg_path = root / "ucp-config.yml"
    cfg_path = ucp_cfg_path if ucp_cfg_path.is_file() else root_cfg_path
    if not cfg_path.is_file():
        return InstallReport(
            ok=False,
            install_dir=root,
            balance_mode=balance_mode,
            load_order_count=0,
            errors=(f"Missing ucp-config.yml at {root_cfg_path} (or {ucp_cfg_path})",),
            warnings=(),
            maps_found=(),
            unsigned_modules=(),
        )

    try:
        cfg = parse_yaml(cfg_path.read_text(encoding="utf-8"))
    except YamlParseError as exc:
        return InstallReport(
            ok=False,
            install_dir=root,
            balance_mode=balance_mode,
            load_order_count=0,
            errors=(f"Invalid ucp-config.yml: {exc}",),
            warnings=(),
            maps_found=(),
            unsigned_modules=(),
        )

    if not isinstance(cfg, Mapping):
        errors.append("ucp-config.yml root must be a YAML mapping")
        cfg = {}

    # 1. Ausgleich == 3 (noAdvantage) and freeze_learning == True checks (NEVER silently assume fair!)
    aus_ok, aus_msg = verify_ausgleich_fair(ausgleich)
    if not aus_ok:
        errors.append(aus_msg)

    sparse = cfg.get("config-sparse")
    full = cfg.get("config-full")
    if not isinstance(full, Mapping):
        errors.append(
            "ucp-config.yml missing required 'config-full' section (UCP 3.0.8 main.lua requires it)"
        )
        full = {}
    if not isinstance(sparse, Mapping):
        sparse = {}
    primary_cfg = full if full else sparse

    league_sec = primary_cfg.get("league")
    if not isinstance(league_sec, Mapping):
        errors.append(
            "ucp-config.yml missing required 'league' section (cannot verify ausgleich & freeze_learning)"
        )
        league_sec = {}
    else:
        if "ausgleich" not in league_sec or league_sec["ausgleich"] is None:
            errors.append(
                "ucp-config.yml missing required league.ausgleich (must equal 3 == noAdvantage)"
            )
        else:
            s_ok, s_msg = verify_ausgleich_fair(int(league_sec["ausgleich"]))
            if not s_ok:
                errors.append(f"ucp-config.yml league.ausgleich invalid: {s_msg}")
        if require_frozen_learning:
            if "freeze_learning" not in league_sec or league_sec["freeze_learning"] is None:
                errors.append(
                    "ucp-config.yml missing required league.freeze_learning (must explicitly be True)"
                )
            elif league_sec["freeze_learning"] is not True:
                errors.append(
                    "ucp-config.yml league.freeze_learning is not True (learning must be frozen)"
                )

    # 2. Load-order existence & transitive dependency ordering (UCP 3.0.8 reads config-full['load-order'])
    ucp_dir = root / "ucp"
    load_order = primary_cfg.get("load-order") or []
    if not isinstance(load_order, list) or not load_order:
        errors.append("ucp-config.yml config-full.load-order is empty or missing")
        load_order = []

    order_index: dict[str, int] = {}
    definitions: dict[str, dict[str, Any]] = {}
    for idx, entry in enumerate(load_order):
        if not isinstance(entry, Mapping) or "extension" not in entry:
            errors.append(f"load-order[{idx}] malformed: {entry!r}")
            continue
        ext_name = str(entry["extension"])
        ext_ver = str(entry["version"]) if entry.get("version") is not None else None
        order_index[ext_name] = idx
        artifact = _find_extension_artifact(ucp_dir, ext_name, ext_ver)
        if artifact is None:
            errors.append(
                f"load-order extension '{ext_name}' ({ext_ver}) not found under {ucp_dir}"
            )
            continue
        try:
            defn = _read_definition_from_artifact(artifact)
        except Exception as exc:
            errors.append(f"Failed reading definition.yml for '{ext_name}': {exc}")
            defn = None
        if defn is None:
            warnings.append(f"Extension '{ext_name}' has no readable definition.yml")
        else:
            definitions[ext_name] = defn

        is_module = (defn is not None and defn.get("type") == "module") or (
            artifact.parent.name == "modules"
        )
        if is_module and not _is_module_signed(artifact, defn, ucp_dir, ext_name, ext_ver):
            unsigned_modules.append(ext_name)

    # Transitive dependency check (every declared dependency present & loaded BEFORE dependent)
    for ext_name, defn in definitions.items():
        deps = defn.get("dependencies") or {}
        if not isinstance(deps, Mapping):
            continue
        for dep_name in deps:
            dep_str = str(dep_name)
            if dep_str in BUILTIN_EXTENSIONS:
                continue
            if dep_str not in order_index:
                errors.append(
                    f"Missing transitive dependency: '{ext_name}' requires '{dep_str}' not in load-order"
                )
            elif order_index[dep_str] > order_index[ext_name]:
                errors.append(
                    f"Load-order violation: dependency '{dep_str}' (pos {order_index[dep_str]}) "
                    f"loads after '{ext_name}' (pos {order_index[ext_name]})"
                )

    # 3. startResources fair noAdvantage lock
    if require_start_resources:
        errors.extend(_check_start_resources_fair_lock(cfg))

    # 4. Ascension-AI-Balance / rebalancer zero-deprecated-key check
    modules = primary_cfg.get("modules") or {}
    rebal_cfg = (modules.get("rebalancer") or {}).get("config") or {}
    bal_selector = _extract_val(rebal_cfg.get("balance_config_file_selector"))
    if balance_mode.lower() == "ascension":
        if "Ascension-AI-Balance" not in order_index:
            errors.append("Ascension balance mode requires 'Ascension-AI-Balance' in load-order")
        if not bal_selector:
            errors.append("Ascension balance mode requires rebalancer.balance_config_file_selector")

    if isinstance(bal_selector, str) and bal_selector.strip():
        matches = sorted(root.glob(bal_selector))
        if not matches:
            errors.append(f"Rebalancer balance JSON selector matched no files: {bal_selector}")
        for json_path in matches:
            try:
                bal_data = json.loads(json_path.read_text(encoding="utf-8"))
                errors.extend(check_rebalancer_deprecated_keys(bal_data))
            except Exception as exc:
                errors.append(f"Failed parsing balance JSON {json_path.name}: {exc}")

    # 5. Unsigned module security audit (never hidden; documents --ucp-no-security requirement)
    if unsigned_modules:
        mod_list = ", ".join(unsigned_modules)
        warnings.append(
            f"Unsigned UCP3 module(s) detected ({mod_list}): UCP 3.0.8 requires signing into "
            "a release store or explicitly opting into --ucp-no-security "
            "(allow_unsigned_modules=True in build_launch_args)."
        )
        if require_signed_modules:
            errors.append(
                f"Unsigned UCP3 module(s) rejected because require_signed_modules=True: {mod_list}"
            )

    # 6. Vanilla-Retraced maps check
    maps_found = _discover_maps(root)
    if required_maps:
        for req_map in required_maps:
            if req_map not in maps_found:
                errors.append(f"Required Vanilla-Retraced map missing: '{req_map}'")

    # 7. Required static boot files (cr.tex + UCP3 store/sig/code.zip/version metadata)
    if require_boot_files:
        for rel_file in REQUIRED_BOOT_FILES:
            if not (root / rel_file).is_file():
                errors.append(f"Required boot file missing: '{rel_file}'")

    # 8. Bridge capability check (startGold, snap, stance, reloadSiege, game_over)
    bridge_ok, bridge_errs = check_bridge_capabilities(root)
    if not bridge_ok:
        if require_modern_bridge:
            errors.extend(bridge_errs)
        else:
            warnings.extend(bridge_errs)

    # 9. Optional competitive equal-start-troops check across personality plugins
    if require_equal_start_troops:
        eq_ok, eq_errs = check_equal_start_troops(ucp_dir)
        if not eq_ok:
            errors.extend(eq_errs)

    return InstallReport(
        ok=not errors,
        install_dir=root,
        balance_mode=balance_mode,
        load_order_count=len(load_order),
        errors=tuple(errors),
        warnings=tuple(warnings),
        maps_found=tuple(sorted(maps_found)),
        unsigned_modules=tuple(unsigned_modules),
        bridge_capabilities_ok=bridge_ok,
        bridge_capability_errors=bridge_errs,
    )


# ---------------------------------------------------------------------------
# Win32 Blocking-Dialog Watcher Helper
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class WindowInfo:
    hwnd: int
    pid: int
    class_name: str
    title: str


def is_blocking_dialog(win: WindowInfo, *, target_pids: frozenset[int] | None = None) -> bool:
    """Return True if `win` looks like an unattended-blocking Win32 modal error dialog.

    Explicitly excludes security / unsigned-module prompts so unattended tooling
    never attempts to dismiss or bypass interactive UCP security dialogs.
    """
    if target_pids is not None and win.pid not in target_pids:
        return False
    if win.class_name not in BLOCKING_DIALOG_CLASSES:
        return False
    low_title = win.title.lower()
    if any(sec_kw in low_title for sec_kw in SECURITY_DIALOG_KEYWORDS):
        return False
    return any(kw in low_title for kw in BLOCKING_DIALOG_KEYWORDS)


def enumerate_top_level_windows() -> list[WindowInfo]:
    """Enumerate visible top-level Win32 windows (returns empty list off Windows)."""
    if sys.platform != "win32":
        return []
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.windll.user32
    found: list[WindowInfo] = []

    enum_proc_t = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def _cb(hwnd: int, _lparam: int) -> bool:
        if not user32.IsWindowVisible(hwnd):
            return True
        pid = wintypes.DWORD(0)
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        cls_buf = ctypes.create_unicode_buffer(128)
        user32.GetClassNameW(hwnd, cls_buf, 128)
        title_len = user32.GetWindowTextLengthW(hwnd)
        title_buf = ctypes.create_unicode_buffer(title_len + 1)
        if title_len > 0:
            user32.GetWindowTextW(hwnd, title_buf, title_len + 1)
        found.append(
            WindowInfo(
                hwnd=int(hwnd),
                pid=int(pid.value),
                class_name=cls_buf.value,
                title=title_buf.value,
            )
        )
        return True

    user32.EnumWindows(enum_proc_t(_cb), 0)
    return found


def close_window_handle(hwnd: int) -> bool:
    """Send WM_CLOSE to a blocking dialog HWND on Windows."""
    if sys.platform != "win32":
        return False
    import ctypes

    wm_close = 0x0010
    return bool(ctypes.windll.user32.PostMessageW(int(hwnd), wm_close, 0, 0))


class DialogWatcher:
    """Detects and optionally dismisses Win32 modal crash/error dialogs during worker runs."""

    def __init__(
        self,
        *,
        target_pids: Sequence[int] | None = None,
        enum_windows_fn: Callable[[], Sequence[WindowInfo]] = enumerate_top_level_windows,
        close_window_fn: Callable[[int], bool] = close_window_handle,
    ) -> None:
        self._target_pids = frozenset(int(p) for p in target_pids) if target_pids else None
        self._enum_windows = enum_windows_fn
        self._close_window = close_window_fn
        self.dismissed: list[WindowInfo] = []

    def scan(self) -> list[WindowInfo]:
        return [
            w for w in self._enum_windows() if is_blocking_dialog(w, target_pids=self._target_pids)
        ]

    def dismiss_all(self) -> list[WindowInfo]:
        hits = self.scan()
        closed: list[WindowInfo] = []
        for win in hits:
            if self._close_window(win.hwnd):
                closed.append(win)
                self.dismissed.append(win)
        return closed
