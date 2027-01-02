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

import hashlib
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

REPO_ROOT: Path = Path(__file__).resolve().parents[2]
BUNDLED_VILLAGESTUDIO_MODULE: str = "villagestudio-0.1.0"

_EXPLICIT_PROTOCOL_RE = re.compile(
    r"""(?mx)
    (?:^|\s)(?:local\s+)?(?:BRIDGE_)?PROTOCOL_VERSION\s*=\s*["']?([A-Za-z0-9._+-]+)["']?
    | --\s*protocol[-_ ]version\s*[:=]\s*([A-Za-z0-9._+-]+)
    """,
    re.IGNORECASE,
)


@dataclass(frozen=True)
class BridgeDriftFinding:
    """Structured actionable finding for active or bundled-fallback bridge drift."""

    file: str
    scope: str  # "active" | "fallback"
    status: str  # "active_missing" | "active_digest_drift" | "active_protocol_drift" | "fallback_lagging" | "fallback_drifted" | "canonical_missing"
    severity: str  # "error" | "warning"
    action: str
    message: str
    active_sha256: str | None = None
    canonical_sha256: str | None = None
    fallback_sha256: str | None = None
    active_protocol_version: str | None = None
    canonical_protocol_version: str | None = None
    fallback_protocol_version: str | None = None


@dataclass(frozen=True)
class BridgeFileAudit:
    name: str
    canonical_path: Path
    canonical_sha256: str | None
    canonical_protocol_version: str | None
    active_path: Path
    active_exists: bool
    active_sha256: str | None
    active_protocol_version: str | None
    active_matches_canonical: bool
    fallback_path: Path
    fallback_exists: bool
    fallback_sha256: str | None
    fallback_protocol_version: str | None
    fallback_matches_canonical: bool
    fallback_matches_active: bool
    fallback_lags_active: bool
    active_protocol_matches_canonical: bool = True


@dataclass(frozen=True)
class BridgeAudit:
    files: tuple[BridgeFileAudit, ...]
    warnings: tuple[str, ...]
    all_active_match_canonical: bool
    any_fallback_lags_active: bool
    any_fallback_drifted_from_canonical: bool
    active_drift_errors: tuple[str, ...] = ()
    findings: tuple[BridgeDriftFinding, ...] = ()
    ready: bool = True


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
    bridge_audit: BridgeAudit | None = None
    ready: bool = False
    readiness_errors: tuple[str, ...] = ()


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


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _read_file_or_zip_member(
    path: Path, zip_path: Path | None, member_name: str
) -> tuple[bool, bytes | None]:
    if path.is_file():
        return True, path.read_bytes()
    if zip_path is not None and zip_path.is_file():
        try:
            with zipfile.ZipFile(zip_path, "r") as zf:
                for name in zf.namelist():
                    norm = name.replace("\\", "/")
                    if norm == member_name or norm.endswith("/" + member_name):
                        if norm.count("/") <= 1:
                            return True, zf.read(name)
        except zipfile.BadZipFile:
            return False, None
    return False, None


def _parse_version_tuple(version: str | None) -> tuple[int, ...] | None:
    if not version:
        return None
    nums = re.findall(r"\d+", version)
    if not nums:
        return None
    return tuple(int(n) for n in nums)


def extract_bridge_protocol_version(source: str, *, kind: str = "logik") -> str:
    """Extract an explicit bridge protocol version token if declared, otherwise derive a
    deterministic capability/schema protocol identifier from the Lua source."""
    explicit = _EXPLICIT_PROTOCOL_RE.search(source)
    if explicit:
        token = explicit.group(1) or explicit.group(2)
        if token:
            return token.strip()

    if kind == "init":
        no_comments = _strip_lua_comments(source)
        has_throttled = "LOGIC_CHECK_EVERY" in no_comments
        has_reload = bool(re.search(r"""\bcmd\.reload\b""", no_comments))
        has_every_tick = "everyTick" in no_comments
        if has_throttled and has_reload and has_every_tick:
            return "init-v2-throttled"
        if has_every_tick:
            return "init-v1-basic"
        return "init-v0-legacy"

    if kind == "eye":
        no_comments = _strip_lua_comments(source)
        has_game_over = bool(re.search(r"""["']game_over["']\s*:""", no_comments))
        has_winning = bool(re.search(r"""["']winning_team["']\s*:""", no_comments))
        has_pending = bool(re.search(r"""["']pending_start_gold["']\s*:""", no_comments))
        if has_game_over and has_winning and has_pending:
            return "eye-v3-pending-start"
        if has_game_over:
            return "eye-v2-game-over"
        return "eye-v1-legacy"

    code = _strip_lua_comments_and_strings(source)
    present_caps = [
        cap
        for cap in REQUIRED_LOGIK_CAPABILITIES
        if re.search(rf"\b[A-Za-z_][A-Za-z0-9_]*\.\s*{re.escape(cap)}\b", code)
    ]
    no_comments = _strip_lua_comments(source)
    has_uid_col = bool(re.search(r"""munition\s+uid\b""", no_comments))
    if len(present_caps) == len(REQUIRED_LOGIK_CAPABILITIES) and has_uid_col:
        return "logik-v3-uid"
    if len(present_caps) == len(REQUIRED_LOGIK_CAPABILITIES):
        return "logik-v2-modern"
    if present_caps:
        return f"logik-v1-partial({len(present_caps)})"
    return "logik-v0-legacy"


def _protocol_rank(version: str | None, kind: str) -> tuple[int, tuple[int, ...]]:
    if not version:
        return (0, ())
    if kind == "init":
        derived = {"init-v0-legacy": 0, "init-v1-basic": 1, "init-v2-throttled": 2}
        if version in derived:
            return (derived[version], (derived[version],))
    elif kind == "eye":
        derived = {"eye-v1-legacy": 1, "eye-v2-game-over": 2, "eye-v3-pending-start": 3}
        if version in derived:
            return (derived[version], (derived[version],))
    else:
        derived = {"logik-v0-legacy": 0, "logik-v2-modern": 2, "logik-v3-uid": 3}
        if version in derived:
            return (derived[version], (derived[version],))
        if version.startswith("logik-v1-partial"):
            return (1, _parse_version_tuple(version) or (1,))
    parsed = _parse_version_tuple(version)
    return (10, parsed or ())


def audit_bridge_files(
    install_dir: Path | str,
    *,
    repo_root: Path | str | None = None,
) -> BridgeAudit:
    """Read-only SHA-256 digest & protocol-version audit comparing:
    - Module initializer (`ucp/modules/villagestudio-0.1.0/init.lua` vs canonical `bridge/villagestudio/init.lua`)
    - Active overrides (`ucp/villagestudio/{logik,eye}.lua`)
    - Bundled module fallbacks (`ucp/modules/villagestudio-0.1.0/{logik,eye}.lua`)
    against canonical repo sources.

    Clearly flags when a bundled module fallback lags the active override without failing
    unrelated install checks, and treats missing/drifted `init.lua` as an active runtime error."""
    root = Path(install_dir)
    canon_root = REPO_ROOT if repo_root is None else Path(repo_root)
    active_dir = root / "ucp" / "villagestudio"
    fallback_dir = root / "ucp" / "modules" / BUNDLED_VILLAGESTUDIO_MODULE
    fallback_zip = root / "ucp" / "modules" / f"{BUNDLED_VILLAGESTUDIO_MODULE}.zip"

    # (filename, kind, canonical_path, module_only)
    specs = (
        ("init.lua", "init", canon_root / "bridge" / "villagestudio" / "init.lua", True),
        ("logik.lua", "logik", canon_root / "bridge" / "villagestudio" / "logik.lua", False),
        ("eye.lua", "eye", canon_root / "ai" / "eye" / "eye.lua", False),
    )

    audits: list[BridgeFileAudit] = []
    warnings: list[str] = []
    active_drift_errors: list[str] = []
    findings: list[BridgeDriftFinding] = []
    for fname, kind, canon_path, module_only in specs:
        canon_bytes = canon_path.read_bytes() if canon_path.is_file() else None
        canon_sha = _sha256_bytes(canon_bytes) if canon_bytes is not None else None
        canon_proto = (
            extract_bridge_protocol_version(
                canon_bytes.decode("utf-8", errors="replace"), kind=kind
            )
            if canon_bytes is not None
            else None
        )

        fb_path = fallback_dir / fname
        fb_exists, fb_bytes = _read_file_or_zip_member(fb_path, fallback_zip, fname)
        fb_sha = _sha256_bytes(fb_bytes) if fb_bytes is not None else None
        fb_proto = (
            extract_bridge_protocol_version(fb_bytes.decode("utf-8", errors="replace"), kind=kind)
            if fb_bytes is not None
            else None
        )
        fb_matches_canon = bool(fb_sha and canon_sha and fb_sha == canon_sha)

        if module_only:
            # UCP3 executes `ucp/modules/villagestudio-0.1.0/init.lua` directly as the live initializer
            act_path = fb_path
            act_exists = fb_exists
            act_bytes = fb_bytes
            act_sha = fb_sha
            act_proto = fb_proto
            act_label = f"ucp/modules/{BUNDLED_VILLAGESTUDIO_MODULE}/{fname}"
        else:
            act_path = active_dir / fname
            act_exists = act_path.is_file()
            act_bytes = act_path.read_bytes() if act_exists else None
            act_sha = _sha256_bytes(act_bytes) if act_bytes is not None else None
            act_proto = (
                extract_bridge_protocol_version(
                    act_bytes.decode("utf-8", errors="replace"), kind=kind
                )
                if act_bytes is not None
                else None
            )
            act_label = f"ucp/villagestudio/{fname}"

        act_matches_canon = bool(act_sha and canon_sha and act_sha == canon_sha)
        act_proto_matches_canon = bool(act_proto and canon_proto and act_proto == canon_proto)
        fb_matches_act = bool(fb_sha and act_sha and fb_sha == act_sha)

        fb_lags_active = False
        if not module_only and act_exists and fb_exists and not fb_matches_act:
            act_rank = _protocol_rank(act_proto, kind)
            fb_rank = _protocol_rank(fb_proto, kind)
            if (act_matches_canon and not fb_matches_canon) or act_rank > fb_rank:
                fb_lags_active = True
            elif act_proto != fb_proto:
                act_v = _parse_version_tuple(act_proto)
                fb_v = _parse_version_tuple(fb_proto)
                if act_v is not None and fb_v is not None and act_v > fb_v:
                    fb_lags_active = True

        if fb_lags_active:
            fb_msg = (
                f"Bundled bridge fallback ucp/modules/{BUNDLED_VILLAGESTUDIO_MODULE}/{fname} "
                f"lags active ucp/villagestudio/{fname} "
                f"(fallback proto={fb_proto}, sha256={fb_sha[:12]}; "
                f"active proto={act_proto}, sha256={act_sha[:12]}; "
                f"canonical proto={canon_proto}, sha256={(canon_sha or 'missing')[:12]})"
            )
            warnings.append(fb_msg)
            findings.append(
                BridgeDriftFinding(
                    file=fname,
                    scope="fallback",
                    status="fallback_lagging",
                    severity="warning",
                    action=f"sync ucp/modules/{BUNDLED_VILLAGESTUDIO_MODULE}/{fname} from canonical {canon_path.name}",
                    message=fb_msg,
                    active_sha256=act_sha,
                    canonical_sha256=canon_sha,
                    fallback_sha256=fb_sha,
                    active_protocol_version=act_proto,
                    canonical_protocol_version=canon_proto,
                    fallback_protocol_version=fb_proto,
                )
            )
        elif not module_only and act_exists and fb_exists and not fb_matches_act:
            fb_msg = (
                f"Bundled bridge fallback ucp/modules/{BUNDLED_VILLAGESTUDIO_MODULE}/{fname} "
                f"differs from active ucp/villagestudio/{fname} "
                f"(fallback proto={fb_proto}, sha256={fb_sha[:12]}; "
                f"active proto={act_proto}, sha256={act_sha[:12]})"
            )
            warnings.append(fb_msg)
            findings.append(
                BridgeDriftFinding(
                    file=fname,
                    scope="fallback",
                    status="fallback_drifted",
                    severity="warning",
                    action=f"sync ucp/modules/{BUNDLED_VILLAGESTUDIO_MODULE}/{fname} with canonical {canon_path.name}",
                    message=fb_msg,
                    active_sha256=act_sha,
                    canonical_sha256=canon_sha,
                    fallback_sha256=fb_sha,
                    active_protocol_version=act_proto,
                    canonical_protocol_version=canon_proto,
                    fallback_protocol_version=fb_proto,
                )
            )
        elif not module_only and fb_exists and canon_sha and not fb_matches_canon:
            fb_msg = (
                f"Bundled bridge fallback ucp/modules/{BUNDLED_VILLAGESTUDIO_MODULE}/{fname} "
                f"differs from canonical {canon_path.name} "
                f"(fallback proto={fb_proto}, sha256={fb_sha[:12]}; "
                f"canonical proto={canon_proto}, sha256={canon_sha[:12]})"
            )
            warnings.append(fb_msg)
            findings.append(
                BridgeDriftFinding(
                    file=fname,
                    scope="fallback",
                    status="fallback_drifted",
                    severity="warning",
                    action=f"sync ucp/modules/{BUNDLED_VILLAGESTUDIO_MODULE}/{fname} from canonical {canon_path.name}",
                    message=fb_msg,
                    active_sha256=act_sha,
                    canonical_sha256=canon_sha,
                    fallback_sha256=fb_sha,
                    active_protocol_version=act_proto,
                    canonical_protocol_version=canon_proto,
                    fallback_protocol_version=fb_proto,
                )
            )

        if canon_sha is None:
            miss_canon = f"Canonical bridge source missing for {fname}: {canon_path}"
            active_drift_errors.append(miss_canon)
            warnings.append(miss_canon)
            findings.append(
                BridgeDriftFinding(
                    file=fname,
                    scope="active",
                    status="canonical_missing",
                    severity="error",
                    action=f"restore canonical bridge file {canon_path}",
                    message=miss_canon,
                    active_sha256=act_sha,
                    canonical_sha256=None,
                    fallback_sha256=fb_sha,
                    active_protocol_version=act_proto,
                    canonical_protocol_version=None,
                    fallback_protocol_version=fb_proto,
                )
            )
        elif not act_exists:
            miss_act = (
                f"Active bridge {act_label} is missing "
                f"(canonical proto={canon_proto}, sha256={canon_sha[:12]})"
            )
            active_drift_errors.append(miss_act)
            warnings.append(miss_act)
            findings.append(
                BridgeDriftFinding(
                    file=fname,
                    scope="active",
                    status="active_missing",
                    severity="error",
                    action=f"install canonical {canon_path.name} to {act_label}",
                    message=miss_act,
                    active_sha256=None,
                    canonical_sha256=canon_sha,
                    fallback_sha256=fb_sha,
                    active_protocol_version=None,
                    canonical_protocol_version=canon_proto,
                    fallback_protocol_version=fb_proto,
                )
            )
        elif not act_matches_canon or not act_proto_matches_canon:
            status_code = (
                "active_protocol_drift" if not act_proto_matches_canon else "active_digest_drift"
            )
            act_msg = (
                f"Active bridge {act_label} differs from canonical {canon_path.name} "
                f"(active proto={act_proto}, sha256={act_sha[:12]}; "
                f"canonical proto={canon_proto}, sha256={canon_sha[:12]})"
            )
            active_drift_errors.append(act_msg)
            warnings.append(act_msg)
            findings.append(
                BridgeDriftFinding(
                    file=fname,
                    scope="active",
                    status=status_code,
                    severity="error",
                    action=f"re-sync {act_label} from canonical {canon_path.name}",
                    message=act_msg,
                    active_sha256=act_sha,
                    canonical_sha256=canon_sha,
                    fallback_sha256=fb_sha,
                    active_protocol_version=act_proto,
                    canonical_protocol_version=canon_proto,
                    fallback_protocol_version=fb_proto,
                )
            )

        audits.append(
            BridgeFileAudit(
                name=fname,
                canonical_path=canon_path,
                canonical_sha256=canon_sha,
                canonical_protocol_version=canon_proto,
                active_path=act_path,
                active_exists=act_exists,
                active_sha256=act_sha,
                active_protocol_version=act_proto,
                active_matches_canonical=act_matches_canon,
                fallback_path=fb_path,
                fallback_exists=fb_exists,
                fallback_sha256=fb_sha,
                fallback_protocol_version=fb_proto,
                fallback_matches_canonical=fb_matches_canon,
                fallback_matches_active=fb_matches_act,
                fallback_lags_active=fb_lags_active,
                active_protocol_matches_canonical=act_proto_matches_canon,
            )
        )

    all_active_match = all(
        a.active_matches_canonical and a.active_protocol_matches_canonical for a in audits
    )
    return BridgeAudit(
        files=tuple(audits),
        warnings=tuple(warnings),
        all_active_match_canonical=all_active_match,
        any_fallback_lags_active=any(a.fallback_lags_active for a in audits),
        any_fallback_drifted_from_canonical=any(
            a.fallback_exists and not a.fallback_matches_canonical for a in audits
        ),
        active_drift_errors=tuple(active_drift_errors),
        findings=tuple(findings),
        ready=all_active_match and not active_drift_errors,
    )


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


def _discover_map_paths(install_dir: Path) -> dict[str, Path]:
    found: dict[str, Path] = {}
    search_dirs = [install_dir / "maps"]
    plugins_dir = install_dir / "ucp" / "plugins"
    if plugins_dir.is_dir():
        for p in sorted(plugins_dir.iterdir(), key=lambda x: x.name.lower()):
            if p.is_dir() and "vanilla-retraced" in p.name.lower():
                search_dirs.append(p / "resources" / "maps")
    for d in search_dirs:
        if d.is_dir():
            for mp in sorted(d.glob("*.map"), key=lambda x: x.name.lower()):
                found.setdefault(mp.name, mp)
    return found


def _discover_maps(install_dir: Path) -> set[str]:
    return set(_discover_map_paths(install_dir).keys())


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
    require_canonical_bridge: bool | None = None,
    require_canonical_fallback: bool | None = None,
    competitive_league: bool = False,
    require_equal_start_troops: bool = False,
    repo_root: Path | str | None = None,
) -> InstallReport:
    """Validate a UCP 3.0.8 worker or base game installation."""
    if competitive_league:
        require_modern_bridge = True
        if require_canonical_bridge is None:
            require_canonical_bridge = True
        if require_canonical_fallback is None:
            require_canonical_fallback = True
    else:
        if require_canonical_bridge is None:
            require_canonical_bridge = bool(require_modern_bridge)
        if require_canonical_fallback is None:
            require_canonical_fallback = False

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

    # 8b. SHA-256 digest & protocol-version audit (active override vs bundled fallback vs canonical).
    # Active bridge drift ALWAYS sets `ready=False` (fail-closed competitive league readiness)
    # and promotes directly into `errors` whenever `require_canonical_bridge` / `require_modern_bridge`
    # / `competitive_league` is requested. Bundled fallback drift is surfaced via structured
    # `bridge_audit.findings` and warnings with actionable sync status.
    bridge_audit = audit_bridge_files(root, repo_root=repo_root)
    warnings.extend(bridge_audit.warnings)
    if require_canonical_bridge and bridge_audit.active_drift_errors:
        errors.extend(bridge_audit.active_drift_errors)
    if require_canonical_fallback:
        for bf in bridge_audit.files:
            if not bf.fallback_exists:
                errors.append(
                    f"Missing bundled bridge fallback ucp/modules/{BUNDLED_VILLAGESTUDIO_MODULE}/{bf.name}"
                )
            elif not bf.fallback_matches_canonical:
                errors.append(
                    f"Stale bundled bridge fallback ucp/modules/{BUNDLED_VILLAGESTUDIO_MODULE}/{bf.name} "
                    f"(fallback sha256={(bf.fallback_sha256 or 'missing')[:12]} != "
                    f"canonical {(bf.canonical_sha256 or 'missing')[:12]})"
                )

    # 9. Optional competitive equal-start-troops check across personality plugins
    if require_equal_start_troops:
        eq_ok, eq_errs = check_equal_start_troops(ucp_dir)
        if not eq_ok:
            errors.extend(eq_errs)

    readiness_errors_list: list[str] = list(errors)
    for err in bridge_errs:
        if err not in readiness_errors_list:
            readiness_errors_list.append(err)
    for err in bridge_audit.active_drift_errors:
        if err not in readiness_errors_list:
            readiness_errors_list.append(err)
    is_ok = not errors
    is_ready = bool(is_ok and bridge_ok and bridge_audit.ready and not readiness_errors_list)

    return InstallReport(
        ok=is_ok,
        install_dir=root,
        balance_mode=balance_mode,
        load_order_count=len(load_order),
        errors=tuple(errors),
        warnings=tuple(warnings),
        maps_found=tuple(sorted(maps_found)),
        unsigned_modules=tuple(unsigned_modules),
        bridge_capabilities_ok=bridge_ok,
        bridge_capability_errors=bridge_errs,
        bridge_audit=bridge_audit,
        ready=is_ready,
        readiness_errors=tuple(readiness_errors_list),
    )


BUILTIN_PERSONALITY_IDS: tuple[str, ...] = (
    "assassin_raider",
    "eco_boomer",
    "siege_fortress",
    "sovereign",
    "quartermaster",
)

# Canonical mapping from Selfaware-AI plugin / resource folder names to built-in pack IDs.
BUILTIN_PLUGIN_DIR_TO_ID: Mapping[str, str] = {
    "samurai": "assassin_raider",
    "assassin_raider": "assassin_raider",
    "ecoboomer": "eco_boomer",
    "eco_boomer": "eco_boomer",
    "siegefortress": "siege_fortress",
    "siege_fortress": "siege_fortress",
    "sovereign": "sovereign",
    "quartermaster": "quartermaster",
}

# Canonical SHA-256 digests of the 8 competitive Vanilla-Retraced schedule maps
# (verified identical across Vanilla-Retraced/resources/maps, Hillclimb-Vanilla, Hillclimb-Ascension).
CANONICAL_VANILLA_RETRACED_MAP_SHA256: Mapping[str, str] = {
    "Green Haven.map": "d0549d068d59322b634ed5f4083596a70c682039a5abfed0e3e8c3222cbc138b",
    "Arnon River.map": "830f4de1b2ed9c2cf15e9ccbdd4e77aa5f105d2c551c8e21376b4b54ea974b86",
    "Great Euphrates.map": "40d1bab757f84ac33f12b754501800f38864fd16387dae3ea3583cac144f9fa3",
    "Dunes of Nicaea.map": "3b7d4d21e2c33fc4f0ac4ec5ef31af806f2df3d196e91ce15a03189437cc99bf",
    "Drawn and Quartered.map": "ce3206ab51a184410b8c5ac4798c9cfc6787f29e413b4d9000d464f214612419",
    "Lakes of Konya.map": "f9734f7c4e878246cdacf114fdd796de46b79b3862d6c3f8b4c8b5dae858c006",
    "Flood plains of Jordan.map": "455adc0452fa3f409febca0947641873ff3c661c35770aee136644a48f076855",
    "Litani and Jordan.map": "4a8fa48d8c1594186489eff53145b0530253025772bd67ba92e9a7bfe714396c",
}

# Canonical Ascension-AI-Balance 1.2.0 `ascension_ai.json` digests (raw & semantic JSON).
CANONICAL_ASCENSION_BALANCE_FILE_NAME = "ascension_ai.json"
CANONICAL_ASCENSION_BALANCE_SHA256 = (
    "870a2e5351c55dd183c157152fe81d44b0efda45f329a2b328133b0f21e50d6f"
)
CANONICAL_ASCENSION_BALANCE_SEMANTIC_SHA256 = (
    "b6907773ff3bd64278b9d34dc96d063d17d071604347d36599f309fcf7182598"
)


def _canonical_json_sha256(obj: Any) -> str:
    """Deterministic SHA-256 of canonical semantic JSON (`sort_keys=True`, compact separators)."""
    raw = json.dumps(obj, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return _sha256_bytes(raw)


def _expected_builtin_pack_id_for_plugin_dir(plugin_dir_name: str) -> str | None:
    """Extract expected built-in personality pack ID from a `Selfaware-AI-<Name>-<Ver>` dir."""
    low = plugin_dir_name.strip().lower()
    if not low.startswith("selfaware-ai-"):
        return None
    rest = low[len("selfaware-ai-") :]
    # Strip trailing version suffix like `-1.0.0`
    stem = re.sub(r"-\d+(?:\.\d+)*$", "", rest)
    return BUILTIN_PLUGIN_DIR_TO_ID.get(stem)


def resolve_canonical_map_hashes(
    required_maps: Sequence[str] | None = None,
    *,
    repo_root: Path | str | None = None,
) -> dict[str, str]:
    """Resolve canonical SHA-256 digests for required competitive Vanilla-Retraced maps.

    Search priority per map:
    1. Explicit repo reference map directory (`<repo_root>/maps` or `<repo_root>/data/maps`)
    2. Embedded canonical SHA-256 digests (`CANONICAL_VANILLA_RETRACED_MAP_SHA256`)
    3. Sibling `Vanilla-Retraced/resources/maps` reference tree when present on disk
    """
    canon_root = REPO_ROOT if repo_root is None else Path(repo_root)
    eff_maps = tuple(
        dict.fromkeys(
            str(m)
            for m in (DEFAULT_VANILLA_RETRACED_MAPS if required_maps is None else required_maps)
        )
    )
    repo_map_dirs = (canon_root / "maps", canon_root / "data" / "maps")
    vr_map_dirs = (
        canon_root.parent / "Vanilla-Retraced" / "resources" / "maps",
        REPO_ROOT.parent / "Vanilla-Retraced" / "resources" / "maps",
    )

    resolved: dict[str, str] = {}
    for m_name in eff_maps:
        found_sha: str | None = None
        for rdir in repo_map_dirs:
            cand = rdir / m_name
            if cand.is_file():
                found_sha = _sha256_bytes(cand.read_bytes())
                break
        if found_sha is None:
            found_sha = CANONICAL_VANILLA_RETRACED_MAP_SHA256.get(m_name)
        if found_sha is None:
            for vdir in vr_map_dirs:
                cand = vdir / m_name
                if cand.is_file():
                    found_sha = _sha256_bytes(cand.read_bytes())
                    break
        if found_sha is not None:
            resolved[m_name] = found_sha.lower()
    return resolved


def resolve_canonical_balance_hashes(
    balance_mode: str,
    *,
    repo_root: Path | str | None = None,
) -> dict[str, str]:
    """Resolve canonical expected rebalancer balance JSON hashes for `balance_mode`.

    For `ascension`, returns canonical Ascension 1.2.0 `ascension_ai.json` SHA-256 keyed by
    both filename and wildcard `*` so ANY matched rebalancer balance JSON file (regardless of
    filename or path) is checked against the authoritative Ascension 1.2.0 balance baseline.
    """
    bal_norm = str(balance_mode).strip().lower()
    if bal_norm != "ascension":
        return {}
    canon_root = REPO_ROOT if repo_root is None else Path(repo_root)
    for rel in (
        Path("ai") / "corpus" / "presets" / "ascension_1_2_0.json",
        Path("data") / "balance" / CANONICAL_ASCENSION_BALANCE_FILE_NAME,
        Path("resources") / "balance" / CANONICAL_ASCENSION_BALANCE_FILE_NAME,
    ):
        cand = canon_root / rel
        if cand.is_file():
            sha = _sha256_bytes(cand.read_bytes()).lower()
            return {CANONICAL_ASCENSION_BALANCE_FILE_NAME: sha, "*": sha}
    return {
        CANONICAL_ASCENSION_BALANCE_FILE_NAME: CANONICAL_ASCENSION_BALANCE_SHA256,
        "*": CANONICAL_ASCENSION_BALANCE_SHA256,
    }


def run_competitive_preflight(
    install_dir: Path | str,
    *,
    balance_mode: str = "vanilla",
    required_maps: Sequence[str] | None = None,
    custom_pack_paths: Mapping[str, Path | str] | None = None,
    expected_map_hashes: Mapping[str, str] | None = None,
    expected_balance_hashes: Mapping[str, str] | None = None,
    repo_root: Path | str | None = None,
    require_canonical_fallback: bool = True,
    require_equal_start_troops: bool = False,
    enforce_canonical_content_hashes: bool = True,
) -> dict[str, Any]:
    """Mandatory fail-closed competitive preflight check (Astra P0 #3).

    Verifies BEFORE any workspace cleanup or game launch:
    1. Active (`ucp/villagestudio/{logik,eye}.lua`) AND fallback
       (`ucp/modules/villagestudio-0.1.0/{logik,eye}.lua`) hashes match canonical repo files.
    2. League config presence (`ucp-config.yml` `config-full`, `league.ausgleich == 3`,
       `league.freeze_learning is True`, `startResources.noAdvantage` symmetric lock,
       balance-mode alignment, load-order & boot files).
    3. Balance files (`rebalancer` JSON in Ascension, absence of Ascension plugin in Vanilla)
       and optional expected balance hashes.
    4. Built-in packs (`ai/personalities/*/ai.json` schema-valid + SHA-256 hashes, plus drift
       check against any installed `ucp/plugins/Selfaware-AI-*/resources/ai/*/ai.json`) and
       custom packs.
    5. Required map existence & non-empty SHA-256 hashes (plus optional `expected_map_hashes`).

    Returns a structured report including `ok`, `errors`, `warnings`, independently observed
    config values (`observed_ausgleich`, `observed_freeze_learning`, `observed_balance_mode`),
    and `artifact_hashes` to record in every attempt manifest.
    """
    from ai.mind.profile import validate_pack

    root = Path(install_dir)
    canon_root = REPO_ROOT if repo_root is None else Path(repo_root)
    bal_norm = str(balance_mode).strip().lower()
    eff_maps = tuple(
        dict.fromkeys(
            str(m)
            for m in (DEFAULT_VANILLA_RETRACED_MAPS if required_maps is None else required_maps)
        )
    )

    eff_expected_map_hashes: dict[str, str] = (
        {str(k): str(v).strip().lower() for k, v in expected_map_hashes.items()}
        if expected_map_hashes is not None
        else (
            resolve_canonical_map_hashes(eff_maps, repo_root=canon_root)
            if enforce_canonical_content_hashes
            else {}
        )
    )
    eff_expected_balance_hashes: dict[str, str] = (
        {str(k): str(v).strip().lower() for k, v in expected_balance_hashes.items()}
        if expected_balance_hashes is not None
        else (
            resolve_canonical_balance_hashes(bal_norm, repo_root=canon_root)
            if enforce_canonical_content_hashes
            else {}
        )
    )

    rep = verify_install(
        root,
        balance_mode=bal_norm,
        required_maps=eff_maps,
        ausgleich=FAIR_AUSGLEICH_VALUE,
        require_start_resources=True,
        require_frozen_learning=True,
        require_boot_files=True,
        require_modern_bridge=True,
        require_canonical_bridge=True,
        require_canonical_fallback=require_canonical_fallback,
        competitive_league=True,
        require_equal_start_troops=require_equal_start_troops,
        repo_root=canon_root,
    )

    errors: list[str] = list(rep.errors)
    warnings: list[str] = list(rep.warnings)

    # Read config hashes and independently observed league/balance config fields
    ucp_cfg_path = root / "ucp" / "ucp-config.yml"
    root_cfg_path = root / "ucp-config.yml"
    cfg_path = ucp_cfg_path if ucp_cfg_path.is_file() else root_cfg_path
    ucp_config_sha256: str | None = None
    observed_ausgleich: int | None = None
    observed_freeze_learning: bool | None = None
    observed_balance_mode: str | None = None
    balance_file_hashes: dict[str, str] = {}

    if cfg_path.is_file():
        cfg_bytes = cfg_path.read_bytes()
        ucp_config_sha256 = _sha256_bytes(cfg_bytes)
        try:
            cfg = parse_yaml(cfg_bytes.decode("utf-8"))
        except YamlParseError:
            cfg = {}
        if isinstance(cfg, Mapping):
            primary_cfg = cfg.get("config-full") or cfg.get("config-sparse") or {}
            if isinstance(primary_cfg, Mapping):
                league_sec = primary_cfg.get("league") or {}
                if isinstance(league_sec, Mapping):
                    raw_aus = league_sec.get("ausgleich")
                    if isinstance(raw_aus, int) and not isinstance(raw_aus, bool):
                        observed_ausgleich = int(raw_aus)
                    raw_frz = league_sec.get("freeze_learning")
                    if isinstance(raw_frz, bool):
                        observed_freeze_learning = raw_frz
                    raw_bm = league_sec.get("balance_mode")
                    if isinstance(raw_bm, str) and raw_bm.strip():
                        observed_balance_mode = raw_bm.strip().lower()
                        if observed_balance_mode != bal_norm:
                            errors.append(
                                f"League config balance_mode drift: config={observed_balance_mode!r} "
                                f"!= requested {bal_norm!r}"
                            )
                load_order = primary_cfg.get("load-order") or []
                active_exts = {
                    str(e.get("extension", "")) for e in load_order if isinstance(e, Mapping)
                }
                if bal_norm == "vanilla" and "Ascension-AI-Balance" in active_exts:
                    errors.append(
                        "Balance drift: vanilla competitive run has Ascension-AI-Balance active in load-order"
                    )
                if observed_balance_mode is None:
                    observed_balance_mode = (
                        "ascension" if "Ascension-AI-Balance" in active_exts else "vanilla"
                    )
                    if observed_balance_mode != bal_norm:
                        errors.append(
                            f"Balance drift: resolved config balance={observed_balance_mode!r} "
                            f"!= requested {bal_norm!r}"
                        )
                modules = primary_cfg.get("modules") or {}
                rebal_cfg = (modules.get("rebalancer") or {}).get("config") or {}
                bal_selector = _extract_val(rebal_cfg.get("balance_config_file_selector"))
                if isinstance(bal_selector, str) and bal_selector.strip():
                    for jp in sorted(root.glob(bal_selector)):
                        if jp.is_file():
                            rel = str(jp.relative_to(root)).replace("\\", "/")
                            raw_b = jp.read_bytes()
                            sha = _sha256_bytes(raw_b)
                            balance_file_hashes[rel] = sha
                            sem_sha: str | None = None
                            try:
                                sem_sha = _canonical_json_sha256(json.loads(raw_b.decode("utf-8")))
                            except Exception:
                                sem_sha = None
                            if eff_expected_balance_hashes:
                                want = (
                                    eff_expected_balance_hashes.get(rel)
                                    or eff_expected_balance_hashes.get(jp.name)
                                    or eff_expected_balance_hashes.get("*")
                                )
                                if want is None:
                                    errors.append(
                                        f"Unexpected balance file '{rel}' not in expected_balance_hashes"
                                    )
                                else:
                                    want_norm = str(want).strip().lower()
                                    raw_ok = sha == want_norm
                                    canon_sem_ok = (
                                        want_norm == CANONICAL_ASCENSION_BALANCE_SHA256
                                        and sem_sha == CANONICAL_ASCENSION_BALANCE_SEMANTIC_SHA256
                                    )
                                    if not (raw_ok or canon_sem_ok):
                                        errors.append(
                                            f"Balance file hash drift for '{rel}': "
                                            f"{sha[:12]} != expected {want_norm[:12]}"
                                        )
                    if (
                        eff_expected_balance_hashes
                        and bal_norm == "ascension"
                        and not balance_file_hashes
                    ):
                        errors.append(
                            "Missing rebalancer balance files for expected_balance_hashes"
                        )
                elif eff_expected_balance_hashes and bal_norm == "ascension":
                    errors.append("Missing rebalancer balance files for expected_balance_hashes")

    # Built-in personality packs validation + canonical semantic SHA-256 + installed plugin drift audit
    builtin_pack_hashes: dict[str, str] = {}
    builtin_pack_dicts: dict[str, dict[str, Any]] = {}
    for pid in BUILTIN_PERSONALITY_IDS:
        p_path = canon_root / "ai" / "personalities" / pid / "ai.json"
        if not p_path.is_file():
            errors.append(f"Missing canonical built-in pack: {p_path}")
            continue
        raw_bytes = p_path.read_bytes()
        try:
            canon_pack = validate_pack(json.loads(raw_bytes.decode("utf-8")))
        except Exception as exc:
            errors.append(f"Invalid built-in pack '{pid}': {exc}")
            continue
        canon_dict = canon_pack.to_dict()
        builtin_pack_dicts[pid] = canon_dict
        builtin_pack_hashes[pid] = _canonical_json_sha256(canon_dict)

    plugins_dir = root / "ucp" / "plugins"
    if plugins_dir.is_dir():
        for plugin_entry in sorted(plugins_dir.glob("Selfaware-AI-*")):
            if plugin_entry.is_dir():
                expected_from_plugin = _expected_builtin_pack_id_for_plugin_dir(plugin_entry.name)
                ai_files = sorted(plugin_entry.glob("resources/ai/*/ai.json"))
                if expected_from_plugin is not None and not ai_files:
                    errors.append(
                        f"Missing ai.json in installed built-in personality plugin '{plugin_entry.name}' "
                        f"(expected pack '{expected_from_plugin}')"
                    )
                    continue
                for ai_json in ai_files:
                    if not ai_json.is_file():
                        continue
                    expected_from_dir = BUILTIN_PLUGIN_DIR_TO_ID.get(
                        ai_json.parent.name.strip().lower()
                    )
                    if (
                        expected_from_plugin is not None
                        and expected_from_dir is not None
                        and expected_from_plugin != expected_from_dir
                    ):
                        errors.append(
                            f"Installed built-in pack directory mismatch in '{plugin_entry.name}': "
                            f"plugin expects '{expected_from_plugin}' but resource dir expects '{expected_from_dir}'"
                        )
                        continue
                    expected_pid = expected_from_plugin or expected_from_dir
                    try:
                        installed_bytes = ai_json.read_bytes()
                        installed_raw = json.loads(installed_bytes.decode("utf-8"))
                        parsed_p = validate_pack(installed_raw)
                    except Exception as exc:
                        errors.append(
                            f"Invalid installed personality plugin pack {ai_json.name}: {exc}"
                        )
                        continue
                    if expected_pid is not None and parsed_p.id != expected_pid:
                        errors.append(
                            f"Installed built-in pack id mismatch for '{expected_pid}' ({ai_json}): "
                            f"got pack id '{parsed_p.id}'"
                        )
                        continue
                    target_pid = expected_pid or parsed_p.id
                    canon_sha = builtin_pack_hashes.get(target_pid)
                    canon_dict = builtin_pack_dicts.get(target_pid)
                    inst_sem_sha = _canonical_json_sha256(installed_raw)
                    if canon_sha is not None and (
                        inst_sem_sha != canon_sha or installed_raw != canon_dict
                    ):
                        errors.append(
                            f"Installed built-in pack drift for '{target_pid}' ({ai_json}): "
                            f"{inst_sem_sha[:12]} != canonical {canon_sha[:12]}"
                        )
            elif plugin_entry.is_file() and plugin_entry.suffix.lower() == ".zip":
                expected_from_plugin = _expected_builtin_pack_id_for_plugin_dir(plugin_entry.stem)
                try:
                    with zipfile.ZipFile(plugin_entry, "r") as zf:
                        ai_members = sorted(
                            m
                            for m in zf.namelist()
                            if "/resources/ai/" in ("/" + m.replace("\\", "/"))
                            and m.replace("\\", "/").endswith("/ai.json")
                        )
                        if expected_from_plugin is not None and not ai_members:
                            errors.append(
                                f"Missing ai.json in installed built-in personality plugin zip '{plugin_entry.name}' "
                                f"(expected pack '{expected_from_plugin}')"
                            )
                            continue
                        for member in ai_members:
                            parent_name = (
                                Path(member.replace("\\", "/")).parent.name.strip().lower()
                            )
                            expected_from_dir = BUILTIN_PLUGIN_DIR_TO_ID.get(parent_name)
                            if (
                                expected_from_plugin is not None
                                and expected_from_dir is not None
                                and expected_from_plugin != expected_from_dir
                            ):
                                errors.append(
                                    f"Installed built-in pack directory mismatch in '{plugin_entry.name}': "
                                    f"plugin expects '{expected_from_plugin}' but resource dir expects '{expected_from_dir}'"
                                )
                                continue
                            expected_pid = expected_from_plugin or expected_from_dir
                            try:
                                installed_raw = json.loads(zf.read(member).decode("utf-8"))
                                parsed_p = validate_pack(installed_raw)
                            except Exception as exc:
                                errors.append(
                                    f"Invalid installed personality plugin pack {plugin_entry.name}:{member}: {exc}"
                                )
                                continue
                            if expected_pid is not None and parsed_p.id != expected_pid:
                                errors.append(
                                    f"Installed built-in pack id mismatch for '{expected_pid}' ({plugin_entry.name}:{member}): "
                                    f"got pack id '{parsed_p.id}'"
                                )
                                continue
                            target_pid = expected_pid or parsed_p.id
                            canon_sha = builtin_pack_hashes.get(target_pid)
                            canon_dict = builtin_pack_dicts.get(target_pid)
                            inst_sem_sha = _canonical_json_sha256(installed_raw)
                            if canon_sha is not None and (
                                inst_sem_sha != canon_sha or installed_raw != canon_dict
                            ):
                                errors.append(
                                    f"Installed built-in pack drift for '{target_pid}' ({plugin_entry.name}:{member}): "
                                    f"{inst_sem_sha[:12]} != canonical {canon_sha[:12]}"
                                )
                except zipfile.BadZipFile as exc:
                    errors.append(f"Corrupted plugin zip '{plugin_entry.name}': {exc}")

    custom_pack_hashes: dict[str, str] = {}
    for label, cpath in sorted((custom_pack_paths or {}).items()):
        cp = Path(cpath)
        if not cp.is_file():
            errors.append(f"Missing custom pack '{label}': {cp}")
            continue
        cbytes = cp.read_bytes()
        try:
            validate_pack(json.loads(cbytes.decode("utf-8")))
        except Exception as exc:
            errors.append(f"Invalid custom pack '{label}' ({cp}): {exc}")
            continue
        custom_pack_hashes[str(label)] = _sha256_bytes(cbytes)

    # Map hashes
    map_paths = _discover_map_paths(root)
    map_hashes: dict[str, str] = {}
    for req_map in eff_maps:
        mp = map_paths.get(req_map)
        if mp is None or not mp.is_file():
            # Already reported by verify_install, ensure present if required_maps differed
            msg = f"Required map missing: '{req_map}'"
            if not any(req_map in e for e in errors):
                errors.append(msg)
            continue
        m_bytes = mp.read_bytes()
        if not m_bytes:
            errors.append(f"Required map is empty: '{req_map}'")
            continue
        m_sha = _sha256_bytes(m_bytes)
        map_hashes[req_map] = m_sha
        if eff_expected_map_hashes and req_map in eff_expected_map_hashes:
            want_m = str(eff_expected_map_hashes[req_map]).strip().lower()
            if m_sha != want_m:
                errors.append(
                    f"Map hash drift for '{req_map}': {m_sha[:12]} != expected {want_m[:12]}"
                )

    bridge_files_by_name = (
        {bf.name: bf for bf in rep.bridge_audit.files} if rep.bridge_audit is not None else {}
    )
    init_bf = bridge_files_by_name.get("init.lua")
    logik_bf = bridge_files_by_name.get("logik.lua")
    eye_bf = bridge_files_by_name.get("eye.lua")

    artifact_hashes: dict[str, Any] = {
        "active_init_sha256": init_bf.active_sha256 if init_bf else None,
        "fallback_init_sha256": init_bf.fallback_sha256 if init_bf else None,
        "canonical_init_sha256": init_bf.canonical_sha256 if init_bf else None,
        "active_logik_sha256": logik_bf.active_sha256 if logik_bf else None,
        "active_eye_sha256": eye_bf.active_sha256 if eye_bf else None,
        "fallback_logik_sha256": logik_bf.fallback_sha256 if logik_bf else None,
        "fallback_eye_sha256": eye_bf.fallback_sha256 if eye_bf else None,
        "canonical_logik_sha256": logik_bf.canonical_sha256 if logik_bf else None,
        "canonical_eye_sha256": eye_bf.canonical_sha256 if eye_bf else None,
        "effective_runtime_bridge": {
            name: {
                "path": str(bf.active_path),
                "sha256": bf.active_sha256,
                "protocol_version": bf.active_protocol_version,
                "matches_canonical": bf.active_matches_canonical,
            }
            for name, bf in sorted(bridge_files_by_name.items())
        },
        "ucp_config_sha256": ucp_config_sha256,
        "balance_files": balance_file_hashes,
        "builtin_packs": builtin_pack_hashes,
        "custom_packs": custom_pack_hashes,
        "maps": map_hashes,
    }

    return {
        "ok": not errors,
        "install_dir": str(root),
        "balance_mode": bal_norm,
        "errors": tuple(dict.fromkeys(errors)),
        "warnings": tuple(dict.fromkeys(warnings)),
        "observed_ausgleich": observed_ausgleich,
        "observed_freeze_learning": observed_freeze_learning,
        "observed_balance_mode": observed_balance_mode,
        "artifact_hashes": artifact_hashes,
    }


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
