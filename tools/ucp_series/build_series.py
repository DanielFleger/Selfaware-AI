"""UCP 3.0.8 Module + Plugin Series Builder & Validator (11 extensions).

Builds and strictly validates the complete Selfaware-AI UCP 3.0.8 series
following `ChristmasCalendar-2.20.3` / `ChristmasCalendar-Hard-1.20.3` conventions
(`family`, `tags`, `dependencies`, `options.yml`, `config.yml`, `meta: version: 1.0.0`):

1. Core engine module (`modules/selfaware-engine-1.0.0`):
   - `type: module`, `tags: [ai, engine, tools]`, `game: [SHC==1.41, SHCE==1.41]`
   - `options.yml` exposing fairness profile, difficulty tier, and telemetry controls
2. Base content plugin (`plugins/Selfaware-AI-Core-1.0.0`):
   - `type: plugin`, `tags: [ai, content]`
   - `family`: root of `selfaware-ai-tier` with members
     `[Selfaware-AI-Casual, Selfaware-AI-Standard, Selfaware-AI-Tactician, Selfaware-AI-Nemesis]`
     and `default: Selfaware-AI-Standard`
3. 4 Difficulty Family plugins (pure declarative config plugins, ZERO Lua code):
   - `Selfaware-AI-Casual`, `Selfaware-AI-Standard`, `Selfaware-AI-Tactician`, `Selfaware-AI-Nemesis`
4. 5 Personality Pack plugins (pure declarative `ai.json` v2 + `aiSwapper` config, ZERO Lua code):
   - `Selfaware-AI-SamurAI` (`assassin_raider`)
   - `Selfaware-AI-EcoBoomer` (`eco_boomer`)
   - `Selfaware-AI-SiegeFortress` (`siege_fortress`)
   - `Selfaware-AI-Sovereign` (`sovereign`)
   - `Selfaware-AI-Quartermaster` (`quartermaster`)
"""

from __future__ import annotations

import argparse
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ai.mind.profile import load_pack, validate_pack
from ai.mind.wits import WITS_PROFILES, WITS_TIER_ORDER
from ai.observe.fairness import FAIRNESS_PROFILES
from tools.ucp_series.yaml_codec import YamlParseError, dump_yaml, parse_yaml

SERIES_VERSION = "1.0.0"
AUTHOR = "DanielFleger"
SUPPORTED_GAMES = ["SHC==1.41", "SHCE==1.41"]
FAMILY_NAME = "selfaware-ai-tier"
FRAMEWORK_DEP = "^3.0.8"
FRONTEND_DEP = ">=1.0.17 <2.0.0"
AISWAPPER_DEP = "^1.5.0"

DIFFICULTY_PLUGINS: tuple[tuple[str, str, str], ...] = (
    ("Selfaware-AI-Casual", "Selfaware AI: Casual", "casual"),
    ("Selfaware-AI-Standard", "Selfaware AI: Standard", "standard"),
    ("Selfaware-AI-Tactician", "Selfaware AI: Tactician", "tactician"),
    ("Selfaware-AI-Nemesis", "Selfaware AI: Nemesis", "nemesis"),
)

PERSONALITY_PLUGINS: tuple[tuple[str, str, str], ...] = (
    ("Selfaware-AI-SamurAI", "Selfaware AI: SamurAI", "assassin_raider"),
    ("Selfaware-AI-EcoBoomer", "Selfaware AI: Eco Boomer", "eco_boomer"),
    ("Selfaware-AI-SiegeFortress", "Selfaware AI: Siege Fortress", "siege_fortress"),
    ("Selfaware-AI-Sovereign", "Selfaware AI: Sovereign", "sovereign"),
    ("Selfaware-AI-Quartermaster", "Selfaware AI: Quartermaster", "quartermaster"),
)

_SEMVER_RE = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")


@dataclass(frozen=True)
class BuildResult:
    output_dir: Path
    module_dirs: tuple[Path, ...]
    plugin_dirs: tuple[Path, ...]

    @property
    def total_extensions(self) -> int:
        return len(self.module_dirs) + len(self.plugin_dirs)


@dataclass(frozen=True)
class ValidationReport:
    ok: bool
    extensions_checked: int
    errors: tuple[str, ...]
    families: dict[str, dict[str, Any]]


def _write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def _build_engine_module(modules_dir: Path) -> Path:
    mod_dir = modules_dir / f"selfaware-engine-{SERIES_VERSION}"
    definition = {
        "name": "selfaware-engine",
        "display-name": "Selfaware AI Engine",
        "version": SERIES_VERSION,
        "author": AUTHOR,
        "type": "module",
        "game": list(SUPPORTED_GAMES),
        "tags": ["ai", "engine", "tools"],
        "dependencies": {
            "framework": FRAMEWORK_DEP,
            "frontend": FRONTEND_DEP,
            "aiSwapper": AISWAPPER_DEP,
        },
        "meta": {"version": "1.0.0"},
    }
    options = {
        "meta": {"version": "1.0.0"},
        "options": [
            {
                "name": "selfaware-engine-fairness",
                "display": "GroupBox",
                "header": "Selfaware AI: Fairness & Wits",
                "text": "Select the executable L0 fairness contract and cognitive wits tier.",
                "hasHeader": True,
                "category": ["Selfaware AI"],
                "children": [
                    {
                        "url": "selfaware-engine.fairness.profile",
                        "text": "Fairness profile",
                        "display": "Dropdown",
                        "contents": {
                            "type": "enum",
                            "options": list(FAIRNESS_PROFILES.keys()),
                            "value": "fair_vs_shc_ai",
                        },
                    },
                    {
                        "url": "selfaware-engine.difficulty.tier",
                        "text": "Cognitive wits tier (zero cheats)",
                        "display": "Dropdown",
                        "contents": {
                            "type": "enum",
                            "options": list(WITS_TIER_ORDER),
                            "value": "standard",
                        },
                    },
                    {
                        "url": "selfaware-engine.difficulty.decisionCadenceTicks",
                        "text": "Decision cadence (game ticks)",
                        "display": "Number",
                        "contents": {"type": "number", "min": 1, "max": 120, "value": 40},
                    },
                    {
                        "url": "selfaware-engine.difficulty.lookaheadDepth",
                        "text": "Planning lookahead depth",
                        "display": "Number",
                        "contents": {"type": "number", "min": 1, "max": 4, "value": 2},
                    },
                    {
                        "url": "selfaware-engine.difficulty.multitaskSquadCap",
                        "text": "Multitask squad cap",
                        "display": "Number",
                        "contents": {"type": "number", "min": 1, "max": 16, "value": 4},
                    },
                    {
                        "url": "selfaware-engine.difficulty.counterAdaptationScale",
                        "text": "Counter adaptation scale (%)",
                        "display": "Number",
                        "contents": {"type": "number", "min": 0, "max": 100, "value": 55},
                    },
                ],
            },
            {
                "name": "selfaware-engine-telemetry",
                "display": "GroupBox",
                "header": "Selfaware AI: Telemetry & Audit",
                "text": "Configure structured match telemetry and gate audit traces.",
                "hasHeader": True,
                "category": ["Selfaware AI"],
                "children": [
                    {
                        "url": "selfaware-engine.telemetry.enabled",
                        "text": "Enable match telemetry JSONL",
                        "display": "Checkbox",
                        "contents": {"type": "boolean", "value": True},
                    },
                    {
                        "url": "selfaware-engine.telemetry.decisionTrace",
                        "text": "Record L2-L3 gate audit trace",
                        "display": "Checkbox",
                        "contents": {"type": "boolean", "value": False},
                    },
                    {
                        "url": "selfaware-engine.telemetry.snapshotIntervalTicks",
                        "text": "Telemetry snapshot interval (ticks)",
                        "display": "Number",
                        "contents": {"type": "number", "min": 1, "max": 800, "value": 50},
                    },
                ],
            },
        ],
    }
    init_lua = (
        "-- Selfaware AI Engine UCP 3.0.8 module entry point.\n"
        "-- Exposes runtime configuration selected by declarative difficulty and personality plugins.\n"
        "local M = {\n"
        "  activeConfig = {},\n"
        "}\n\n"
        "function M.enable(self, config)\n"
        "  M.activeConfig = config or {}\n"
        "end\n\n"
        "function M.disable(self, config)\n"
        "  M.activeConfig = {}\n"
        "end\n\n"
        "return M\n"
    )
    desc_en = (
        "# Selfaware AI Engine\n\n"
        "Core UCP 3.0.8 module providing the fairness-gated L0 observation layer, "
        "declarative L2-L3 Mind configuration hooks, and structured match telemetry.\n"
    )
    _write_text(mod_dir / "definition.yml", dump_yaml(definition))
    _write_text(mod_dir / "options.yml", dump_yaml(options))
    _write_text(mod_dir / "init.lua", init_lua)
    _write_text(mod_dir / "locale" / "description-en.md", desc_en)
    return mod_dir


def _build_core_plugin(plugins_dir: Path) -> Path:
    plug_dir = plugins_dir / f"Selfaware-AI-Core-{SERIES_VERSION}"
    member_names = [name for name, _, _ in DIFFICULTY_PLUGINS]
    definition = {
        "name": "Selfaware-AI-Core",
        "display-name": "Selfaware AI: Core",
        "version": SERIES_VERSION,
        "author": AUTHOR,
        "type": "plugin",
        "game": list(SUPPORTED_GAMES),
        "tags": ["ai", "content"],
        "family": [
            {
                "name": FAMILY_NAME,
                "root": True,
                "members": member_names,
                "default": "Selfaware-AI-Standard",
            }
        ],
        "dependencies": {
            "selfaware-engine": f"^{SERIES_VERSION}",
            "aiSwapper": AISWAPPER_DEP,
            "framework": FRAMEWORK_DEP,
            "frontend": FRONTEND_DEP,
        },
        "meta": {"version": "1.0.0"},
    }
    config = {
        "meta": {"version": "1.0.0"},
        "config-sparse": {
            "modules": {
                "selfaware-engine": {
                    "config": {
                        "fairness": {
                            "profile": {"contents": {"suggested-value": "fair_vs_shc_ai"}},
                        },
                        "telemetry": {
                            "enabled": {"contents": {"suggested-value": True}},
                        },
                    }
                }
            },
            "plugins": {},
        },
    }
    desc_en = (
        "# Selfaware AI: Core\n\n"
        "Base declarative content plugin anchoring the `selfaware-ai-tier` difficulty family "
        "and shared engine defaults.\n"
    )
    _write_text(plug_dir / "definition.yml", dump_yaml(definition))
    _write_text(plug_dir / "config.yml", dump_yaml(config))
    _write_text(plug_dir / "locale" / "description-en.md", desc_en)
    return plug_dir


def _build_difficulty_plugin(plugins_dir: Path, name: str, display_name: str, tier: str) -> Path:
    wits = WITS_PROFILES[tier]
    plug_dir = plugins_dir / f"{name}-{SERIES_VERSION}"
    definition = {
        "name": name,
        "display-name": display_name,
        "version": SERIES_VERSION,
        "author": AUTHOR,
        "type": "plugin",
        "game": list(SUPPORTED_GAMES),
        "tags": ["ai", "content"],
        "family": [{"name": FAMILY_NAME}],
        "dependencies": {
            "Selfaware-AI-Core": f"^{SERIES_VERSION}",
            "selfaware-engine": f"^{SERIES_VERSION}",
            "framework": FRAMEWORK_DEP,
            "frontend": FRONTEND_DEP,
        },
        "meta": {"version": "1.0.0"},
    }
    config = {
        "meta": {"version": "1.0.0"},
        "config-sparse": {
            "modules": {
                "selfaware-engine": {
                    "config": {
                        "difficulty": {
                            "tier": {"contents": {"suggested-value": wits.tier}},
                            "decisionCadenceTicks": {
                                "contents": {"suggested-value": wits.decision_cadence_ticks}
                            },
                            "lookaheadDepth": {
                                "contents": {"suggested-value": wits.lookahead_depth}
                            },
                            "multitaskSquadCap": {
                                "contents": {"suggested-value": wits.multitask_squad_cap}
                            },
                            "counterAdaptationScale": {
                                "contents": {
                                    "suggested-value": int(
                                        round(wits.counter_adaptation_scale * 100)
                                    )
                                }
                            },
                        }
                    }
                }
            },
            "plugins": {},
        },
    }
    desc_en = (
        f"# {display_name}\n\n"
        f"Pure declarative UCP 3.0.8 difficulty tier plugin (`{tier}`, zero Lua code, zero cheats). "
        f"Sets decision cadence to {wits.decision_cadence_ticks} ticks, lookahead depth "
        f"{wits.lookahead_depth}, and multitask cap {wits.multitask_squad_cap}.\n"
    )
    _write_text(plug_dir / "definition.yml", dump_yaml(definition))
    _write_text(plug_dir / "config.yml", dump_yaml(config))
    _write_text(plug_dir / "locale" / "description-en.md", desc_en)
    return plug_dir


def _build_personality_plugin(
    plugins_dir: Path,
    name: str,
    display_name: str,
    personality_id: str,
    personalities_root: Path,
) -> Path:
    src_json = personalities_root / personality_id / "ai.json"
    pack = load_pack(src_json)
    plug_dir = plugins_dir / f"{name}-{SERIES_VERSION}"
    pack_rel_root = f"ucp/plugins/{name}-{SERIES_VERSION}/resources/ai/{pack.id}/"
    pack_rel_json = f"{pack_rel_root}ai.json"

    definition = {
        "name": name,
        "display-name": display_name,
        "version": SERIES_VERSION,
        "author": AUTHOR,
        "type": "plugin",
        "game": list(SUPPORTED_GAMES),
        "tags": ["ai", "aic", "content"],
        "dependencies": {
            "Selfaware-AI-Core": f"^{SERIES_VERSION}",
            "selfaware-engine": f"^{SERIES_VERSION}",
            "aiSwapper": AISWAPPER_DEP,
            "framework": FRAMEWORK_DEP,
            "frontend": FRONTEND_DEP,
        },
        "meta": {"version": "1.0.0"},
    }
    swapper_entry = {
        "name": pack.name,
        "root": pack_rel_root,
        "active": True,
    }
    config = {
        "meta": {"version": "1.0.0"},
        "config-sparse": {
            "modules": {
                "aiSwapper": {
                    "config": {
                        "ai": {
                            pack.lobby_slot: {
                                "lines": {"contents": {"suggested-value": dict(swapper_entry)}},
                                "portrait": {"contents": {"suggested-value": dict(swapper_entry)}},
                                "aiv": {"contents": {"suggested-value": dict(swapper_entry)}},
                                "startTroops": {
                                    "contents": {"suggested-value": dict(swapper_entry)}
                                },
                            }
                        }
                    }
                },
                "selfaware-engine": {
                    "config": {
                        "personalities": {
                            pack.lobby_slot: {
                                "id": {"contents": {"suggested-value": pack.id}},
                                "packPath": {"contents": {"suggested-value": pack_rel_json}},
                                "fairnessProfile": {
                                    "contents": {"suggested-value": pack.fairness_profile}
                                },
                            }
                        }
                    }
                },
            },
            "plugins": {},
        },
    }
    desc_en = (
        f"# {display_name}\n\n"
        f"Pure declarative personality pack (`{pack.id}`, slot `{pack.lobby_slot}`, "
        f"primary strategy `{pack.portfolio.primary_strategy}`, zero Lua code).\n"
    )
    _write_text(plug_dir / "definition.yml", dump_yaml(definition))
    _write_text(plug_dir / "config.yml", dump_yaml(config))
    _write_text(
        plug_dir / "resources" / "ai" / pack.id / "ai.json",
        json.dumps(pack.to_dict(), indent=2) + "\n",
    )
    _write_text(plug_dir / "locale" / "description-en.md", desc_en)
    return plug_dir


def build_series(output_dir: Path | str, *, repo_root: Path | None = None) -> BuildResult:
    """Build all 11 UCP 3.0.8 extensions cleanly into `output_dir`."""
    out = Path(output_dir)
    root = repo_root if repo_root is not None else Path(__file__).resolve().parents[2]
    personalities_root = root / "ai" / "personalities"

    modules_dir = out / "modules"
    plugins_dir = out / "plugins"
    modules_dir.mkdir(parents=True, exist_ok=True)
    plugins_dir.mkdir(parents=True, exist_ok=True)

    module_dirs = [_build_engine_module(modules_dir)]
    plugin_dirs = [_build_core_plugin(plugins_dir)]

    for name, display_name, tier in DIFFICULTY_PLUGINS:
        plugin_dirs.append(_build_difficulty_plugin(plugins_dir, name, display_name, tier))

    for name, display_name, personality_id in PERSONALITY_PLUGINS:
        plugin_dirs.append(
            _build_personality_plugin(
                plugins_dir, name, display_name, personality_id, personalities_root
            )
        )

    return BuildResult(
        output_dir=out,
        module_dirs=tuple(module_dirs),
        plugin_dirs=tuple(plugin_dirs),
    )


def _semver_tuple(ver: str) -> tuple[int, int, int] | None:
    m = _SEMVER_RE.match(ver.strip())
    if not m:
        return None
    return (int(m.group(1)), int(m.group(2)), int(m.group(3)))


def _satisfies_semver(version: str, spec: str) -> bool:
    v = _semver_tuple(version)
    if v is None:
        return False
    spec = spec.strip()
    if spec.startswith("^"):
        req = _semver_tuple(spec[1:].strip())
        if req is None:
            return False
        return v[0] == req[0] and v >= req
    if spec.startswith("="):
        req = _semver_tuple(spec[1:].strip())
        return req is not None and v == req
    if spec.startswith(">="):
        req = _semver_tuple(spec[2:].strip())
        return req is not None and v >= req
    req = _semver_tuple(spec)
    return req is not None and v == req


def validate_series(output_dir: Path | str) -> ValidationReport:
    """Strictly validate all built UCP 3.0.8 extensions, YAML, deps, families, and pure-config rules."""
    out = Path(output_dir)
    errors: list[str] = []
    defs_by_name: dict[str, tuple[Path, dict[str, Any]]] = {}

    for kind_dir_name, expected_type in (("modules", "module"), ("plugins", "plugin")):
        kind_dir = out / kind_dir_name
        if not kind_dir.is_dir():
            errors.append(f"Missing directory: {kind_dir}")
            continue
        for ext_dir in sorted(p for p in kind_dir.iterdir() if p.is_dir()):
            def_path = ext_dir / "definition.yml"
            if not def_path.is_file():
                errors.append(f"{ext_dir.name}: missing definition.yml")
                continue
            try:
                parsed = parse_yaml(def_path.read_text(encoding="utf-8"))
            except YamlParseError as exc:
                errors.append(f"{ext_dir.name}/definition.yml: YAML parse error: {exc}")
                continue
            if not isinstance(parsed, dict):
                errors.append(f"{ext_dir.name}/definition.yml: root must be a mapping")
                continue

            for req_key in (
                "name",
                "display-name",
                "version",
                "author",
                "type",
                "game",
                "tags",
                "meta",
            ):
                if req_key not in parsed:
                    errors.append(f"{ext_dir.name}/definition.yml: missing key '{req_key}'")

            if parsed.get("type") != expected_type:
                errors.append(
                    f"{ext_dir.name}: expected type={expected_type}, got {parsed.get('type')!r}"
                )
            meta = parsed.get("meta")
            if not isinstance(meta, dict) or str(meta.get("version")) != "1.0.0":
                errors.append(f"{ext_dir.name}: meta.version must be '1.0.0'")
            games = parsed.get("game")
            if not isinstance(games, list) or "SHC==1.41" not in games or "SHCE==1.41" not in games:
                errors.append(f"{ext_dir.name}: game must contain SHC==1.41 and SHCE==1.41")

            name = str(parsed.get("name", ""))
            if name in defs_by_name:
                errors.append(f"Duplicate extension name '{name}'")
            defs_by_name[name] = (ext_dir, parsed)

            # Parse options.yml / config.yml if present
            for yml_name in ("options.yml", "config.yml"):
                yml_path = ext_dir / yml_name
                if yml_path.is_file():
                    try:
                        yml_data = parse_yaml(yml_path.read_text(encoding="utf-8"))
                        if (
                            not isinstance(yml_data, dict)
                            or str((yml_data.get("meta") or {}).get("version")) != "1.0.0"
                        ):
                            errors.append(
                                f"{ext_dir.name}/{yml_name}: missing meta.version == 1.0.0"
                            )
                    except YamlParseError as exc:
                        errors.append(f"{ext_dir.name}/{yml_name}: YAML parse error: {exc}")

            # Pure-config invariant for all difficulty & personality plugins (ZERO Lua code)
            if expected_type == "plugin":
                lua_files = list(ext_dir.rglob("*.lua"))
                if lua_files:
                    errors.append(
                        f"{ext_dir.name}: plugin must be pure declarative config (found Lua: {[f.name for f in lua_files]})"
                    )

            # Validate embedded ai.json v2 packs if present
            for ai_json in ext_dir.rglob("ai.json"):
                try:
                    validate_pack(json.loads(ai_json.read_text(encoding="utf-8")))
                except Exception as exc:
                    errors.append(f"{ext_dir.name}/{ai_json.name}: invalid ai.json v2: {exc}")

    # Exact 11-extension count check
    expected_names = {
        "selfaware-engine",
        "Selfaware-AI-Core",
        *(n for n, _, _ in DIFFICULTY_PLUGINS),
        *(n for n, _, _ in PERSONALITY_PLUGINS),
    }
    missing_exts = sorted(expected_names - set(defs_by_name.keys()))
    if missing_exts:
        errors.append(f"Missing required extensions: {missing_exts}")

    # Internal dependency semver & acyclicity check
    internal_graph: dict[str, list[str]] = {}
    for name, (_, parsed) in defs_by_name.items():
        deps = parsed.get("dependencies") or {}
        internal_graph[name] = []
        if not isinstance(deps, dict):
            errors.append(f"{name}: dependencies must be a mapping")
            continue
        for dep_name, dep_spec in deps.items():
            if dep_name in defs_by_name:
                internal_graph[name].append(dep_name)
                dep_ver = str(defs_by_name[dep_name][1].get("version", ""))
                if not _satisfies_semver(dep_ver, str(dep_spec)):
                    errors.append(
                        f"{name}: dependency {dep_name} ({dep_spec}) unsatisfied by {dep_ver}"
                    )

    # Cycle detection (DFS 3-color)
    color: dict[str, int] = {}

    def _dfs(node: str) -> None:
        color[node] = 1
        for nxt in internal_graph.get(node, ()):
            c = color.get(nxt, 0)
            if c == 1:
                errors.append(f"Dependency cycle involving '{node}' -> '{nxt}'")
            elif c == 0:
                _dfs(nxt)
        color[node] = 2

    for node in sorted(internal_graph):
        if color.get(node, 0) == 0:
            _dfs(node)

    # Family integrity check
    families: dict[str, dict[str, Any]] = {}
    for name, (_, parsed) in defs_by_name.items():
        fam_entries = parsed.get("family") or []
        if not isinstance(fam_entries, list):
            errors.append(f"{name}: family must be a list")
            continue
        for entry in fam_entries:
            if not isinstance(entry, dict) or "name" not in entry:
                errors.append(f"{name}: malformed family entry {entry!r}")
                continue
            fname = str(entry["name"])
            fam = families.setdefault(
                fname, {"roots": [], "declared_members": [], "actual_members": [], "default": None}
            )
            if entry.get("root") is True:
                fam["roots"].append(name)
                fam["declared_members"] = list(entry.get("members") or [])
                fam["default"] = entry.get("default")
            else:
                fam["actual_members"].append(name)

    for fname, fam in families.items():
        if len(fam["roots"]) != 1:
            errors.append(f"Family '{fname}': expected exactly 1 root, got {fam['roots']}")
        if fam["default"] not in fam["declared_members"]:
            errors.append(
                f"Family '{fname}': default {fam['default']!r} not in declared members {fam['declared_members']}"
            )
        if set(fam["declared_members"]) != set(fam["actual_members"]):
            errors.append(
                f"Family '{fname}': declared members {sorted(fam['declared_members'])} != actual {sorted(fam['actual_members'])}"
            )
        root_name = fam["roots"][0] if fam["roots"] else None
        if root_name:
            for member in fam["actual_members"]:
                deps = defs_by_name[member][1].get("dependencies") or {}
                if root_name not in deps:
                    errors.append(
                        f"Family '{fname}' member '{member}' must depend on root '{root_name}'"
                    )

    if FAMILY_NAME not in families:
        errors.append(f"Missing required family '{FAMILY_NAME}'")

    # Independent composability check for all 5 personality plugins:
    # must NOT belong to the mutually exclusive difficulty family and must target distinct lobby slots.
    seen_slots: dict[str, str] = {}
    for pname, _, _ in PERSONALITY_PLUGINS:
        entry = defs_by_name.get(pname)
        if entry is None:
            continue
        pdir, pdef = entry
        if pdef.get("family"):
            errors.append(
                f"{pname}: personality plugin must remain independently composable (unexpected family)"
            )
        tags = pdef.get("tags") or []
        if not isinstance(tags, list) or not tags:
            errors.append(f"{pname}: tags discovery metadata must be non-empty")
        for ai_json in pdir.rglob("ai.json"):
            pack = validate_pack(json.loads(ai_json.read_text(encoding="utf-8")))
            prev = seen_slots.get(pack.lobby_slot)
            if prev is not None and prev != pname:
                errors.append(
                    f"Personality lobby_slot collision on '{pack.lobby_slot}': {prev} vs {pname}"
                )
            seen_slots[pack.lobby_slot] = pname

    return ValidationReport(
        ok=not errors,
        extensions_checked=len(defs_by_name),
        errors=tuple(errors),
        families=families,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build & validate Selfaware-AI UCP 3.0.8 series")
    parser.add_argument(
        "--out",
        default=str(Path(__file__).resolve().parents[2] / "plugin" / "ucp-series"),
        help="Output directory for modules/ and plugins/",
    )
    parser.add_argument("--validate", action="store_true", help="Run strict post-build validation")
    args = parser.parse_args(argv)

    result = build_series(Path(args.out))
    print(
        f"Built {result.total_extensions} UCP 3.0.8 extensions "
        f"({len(result.module_dirs)} module, {len(result.plugin_dirs)} plugins) into {result.output_dir}"
    )
    if args.validate:
        report = validate_series(result.output_dir)
        if not report.ok:
            for err in report.errors:
                print(f"ERROR: {err}")
            return 1
        print(f"Validated {report.extensions_checked} extensions cleanly (0 errors).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
