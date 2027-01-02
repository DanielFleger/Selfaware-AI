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
import shutil
from collections.abc import Mapping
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
_SAFE_PLUGIN_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")


DEFAULT_CUSTOM_OUTPUT_DIR = Path("dist") / "custom-plugins"
EMPTY_CASTLE_AIV_FILENAME = "empty_castle.aiv"
EMPTY_CASTLE_AIV_REL_SOURCE = Path("assets") / "ai" / "SamurAI" / "aiv" / "SamurAI_leer.aiv"
AIV_CASTLE_KEYS: tuple[str, ...] = tuple(f"castle_{i}" for i in range(1, 9))
_DYNAMIC_CASTLE_NOTE = (
    "Uses an empty castle template so our live engine builds the entire castle dynamically."
)


def _resolve_empty_castle_aiv(repo_root: Path | None = None) -> Path:
    candidates: list[Path] = []
    if repo_root is not None:
        candidates.append(Path(repo_root) / EMPTY_CASTLE_AIV_REL_SOURCE)
    default_root = Path(__file__).resolve().parents[2]
    candidates.append(default_root / EMPTY_CASTLE_AIV_REL_SOURCE)
    for src in candidates:
        if src.is_file() and src.stat().st_size > 0:
            return src
    raise FileNotFoundError(f"Missing or empty base empty-castle AIV template: {candidates[0]}")


def _validate_aiv_mapping(pname: str, ai_res_dir: Path, errors: list[str]) -> None:
    """Verify aiv/mapping.json maps castle_1..castle_8 to existing non-empty .aiv files."""
    aiv_dir = ai_res_dir / "aiv"
    mapping_path = aiv_dir / "mapping.json"
    if not mapping_path.is_file():
        return
    try:
        mp = json.loads(mapping_path.read_text(encoding="utf-8"))
    except Exception as exc:
        errors.append(f"{pname}/aiv/mapping.json: parse error: {exc}")
        return
    if not isinstance(mp, dict):
        errors.append(f"{pname}/aiv/mapping.json: must be a JSON object")
        return
    aiv_root = aiv_dir.resolve()
    for key in AIV_CASTLE_KEYS:
        val = mp.get(key)
        if not isinstance(val, str) or not val.strip():
            errors.append(
                f"{pname}/aiv/mapping.json: missing or empty '{key}' entry "
                "(empty slots hide the AI from Stronghold Crusader's skirmish picker)"
            )
            continue
        cleaned = val.strip()
        if not cleaned.lower().endswith(".aiv") or ".." in Path(cleaned).parts:
            errors.append(
                f"{pname}/aiv/mapping.json: '{key}' must reference a local .aiv file, got {val!r}"
            )
            continue
        target = (aiv_dir / cleaned).resolve()
        try:
            target.relative_to(aiv_root)
        except ValueError:
            errors.append(f"{pname}/aiv/mapping.json: '{key}' escapes aiv/ directory: {val!r}")
            continue
        if not target.is_file():
            errors.append(
                f"{pname}/aiv/mapping.json: '{key}' points to missing AIV file {cleaned!r}"
            )
        elif target.stat().st_size <= 0:
            errors.append(f"{pname}/aiv/mapping.json: '{key}' points to empty AIV file {cleaned!r}")


def _validate_semver(version: str) -> str:
    cleaned = str(version).strip()
    if not _SEMVER_RE.match(cleaned):
        raise ValueError(f"Invalid semantic version {version!r}; expected X.Y.Z (e.g. 1.0.0)")
    return cleaned


def _validate_safe_plugin_name(name: str) -> str:
    cleaned = str(name).strip()
    if (
        not cleaned
        or ".." in cleaned
        or "/" in cleaned
        or "\\" in cleaned
        or not _SAFE_PLUGIN_NAME_RE.match(cleaned)
    ):
        raise ValueError(
            f"Unsafe plugin_name {name!r}: must be a single path component matching [A-Za-z0-9._-]"
        )
    return cleaned


def _ensure_contained_dir(target: Path, parent: Path) -> Path:
    parent_res = parent.resolve()
    target_res = target.resolve()
    try:
        target_res.relative_to(parent_res)
    except ValueError as exc:
        raise ValueError(
            f"Refusing path outside output directory: {target_res} not under {parent_res}"
        ) from exc
    if target_res == parent_res:
        raise ValueError(f"Refusing to operate directly on output root: {target_res}")
    return target_res


# Competitive equal starting troops used when `competitive_equal_troops=True` so every
# league personality starts with identical forces across normal / crusader / deathmatch.
COMPETITIVE_EQUAL_START_TROOPS: dict[str, dict[str, int]] = {
    "normal": {"ArabArcher": 6, "Slave": 6},
    "crusader": {"ArabArcher": 36, "Assassin": 12, "Slave": 12},
    "deathmatch": {"ArabArcher": 6, "Slave": 6},
}

# Personality-tailored starting troops for aiSwapper 1.5.0 character.json
# (normal/deathmatch kept <= 18 total per aiSwapper scripts/troops.lua).
PERSONALITY_START_TROOPS: dict[str, dict[str, dict[str, int]]] = {
    "assassin_raider": {
        "normal": {"ArabArcher": 6, "Slave": 6},
        "crusader": {"ArabArcher": 36, "Assassin": 12, "Slave": 12},
        "deathmatch": {"ArabArcher": 6, "Slave": 6},
    },
    "eco_boomer": {
        "normal": {"EuropArcher": 8, "Spearman": 4},
        "crusader": {"EuropArcher": 40, "Crossbowman": 14, "Spearman": 6},
        "deathmatch": {"EuropArcher": 8, "Spearman": 4},
    },
    "siege_fortress": {
        "normal": {"Crossbowman": 6, "Engineer": 4, "Pikeman": 4},
        "crusader": {"Crossbowman": 34, "Swordsman": 16, "Engineer": 10},
        "deathmatch": {"Crossbowman": 6, "Engineer": 4, "Pikeman": 4},
    },
    "sovereign": {
        "normal": {"HorseArcher": 6, "Knight": 4, "EuropArcher": 4},
        "crusader": {"HorseArcher": 34, "Knight": 16, "Crossbowman": 10},
        "deathmatch": {"HorseArcher": 6, "Knight": 4, "EuropArcher": 4},
    },
    "quartermaster": {
        "normal": {"ArabArcher": 6, "ArabSwordsman": 6},
        "crusader": {"ArabArcher": 30, "ArabSwordsman": 20, "HorseArcher": 10},
        "deathmatch": {"ArabArcher": 6, "ArabSwordsman": 6},
    },
}

PERSONALITY_FLAVOR: dict[str, dict[str, Any]] = {
    "assassin_raider": {
        "description": (
            "Selfaware-AI Assassin Raider: fast mercenary blitz using stealth assassins, "
            "fire raiders, and multi-front pressure. " + _DYNAMIC_CASTLE_NOTE
        ),
        "titles": [
            '"The Shadow"',
            '"The Arsonist"',
            '"The Silent Blade"',
            '"The Reckoner"',
            '"The Night Raider"',
            '"The Mercenary"',
            '"The Relentless"',
            '"The Selfaware"',
        ],
        "taunts": [
            "Your woodcutters are already burning.",
            "Check your granary. My assassins already did.",
            "I simulated this raid three times. You lose all three.",
            "Smoke on the wind means your market is gone.",
        ],
    },
    "eco_boomer": {
        "description": (
            "Selfaware-AI Eco Boomer: long-horizon industrial workshop economy scaling into "
            "dense crossbow and archer mass. " + _DYNAMIC_CASTLE_NOTE
        ),
        "titles": [
            '"The Architect"',
            '"The Guildmaster"',
            '"The Fletcher"',
            '"The Treasurer"',
            '"The Industrialist"',
            '"The Prosperous"',
            '"The Master Builder"',
            '"The Selfaware"',
        ],
        "taunts": [
            "My workshops outproduce your entire province.",
            "Every minute you wait, my economy doubles.",
            "Crossbows are rolling off the line.",
            "Count your gold. Mine is still compounding.",
        ],
    },
    "siege_fortress": {
        "description": (
            "Selfaware-AI Siege Fortress: moat-and-tower iron bastion transitioning into heavy "
            "armored infantry and siege breach engines. " + _DYNAMIC_CASTLE_NOTE
        ),
        "titles": [
            '"The Bastion"',
            '"The Iron Wall"',
            '"The Siegewright"',
            '"The Unbreakable"',
            '"The Moat Warden"',
            '"The Bombardier"',
            '"The Fortress"',
            '"The Selfaware"',
        ],
        "taunts": [
            "Throw your army at my moat. My towers need practice.",
            "My catapults are already ranging your gatehouse.",
            "Stone breaks iron, and trebuchets break stone.",
            "My keep stands. Yours will not.",
        ],
    },
    "sovereign": {
        "description": (
            "Selfaware-AI Sovereign: adaptive mobile skirmisher combining cavalry, horse archers, "
            "and rapid multi-front counter-adaptation. " + _DYNAMIC_CASTLE_NOTE
        ),
        "titles": [
            '"The Sovereign"',
            '"The Tactician"',
            '"The Outrider"',
            '"The Adaptive"',
            '"The Crown"',
            '"The Skirmisher"',
            '"The Commander"',
            '"The Selfaware"',
        ],
        "taunts": [
            "Your composition is already countered.",
            "Two fronts open, and your garrison can hold only one.",
            "Fast riders win slow wars.",
            "Adapt or fall behind.",
        ],
    },
    "quartermaster": {
        "description": (
            "Selfaware-AI Quartermaster: resilient granary logistics and 2v2 wingman coordinator "
            "built for tribute sharing, ally defense, and joint strikes. " + _DYNAMIC_CASTLE_NOTE
        ),
        "titles": [
            '"The Quartermaster"',
            '"The Logistician"',
            '"The Wingman"',
            '"The Steward"',
            '"The Supply Chief"',
            '"The Shieldbearer"',
            '"The Ally"',
            '"The Selfaware"',
        ],
        "taunts": [
            "My granaries are full and my allies are armed.",
            "Logistics wins sieges before the first arrow flies.",
            "Strike one of us and you answer to both.",
            "Supply lines secured. Advance when ready.",
        ],
    },
}

DEFAULT_BRIDGE_CONFIG_PATH = "ucp/villagestudio/selfaware_engine_config.json"


def _personality_dir_name(plugin_name: str) -> str:
    prefix = "Selfaware-AI-"
    return plugin_name[len(prefix) :] if plugin_name.startswith(prefix) else plugin_name


def _build_lines_json(
    ai_dir_name: str,
    personality_id: str,
    *,
    custom_description: str | None = None,
    custom_titles: tuple[str, ...] | list[str] | None = None,
    custom_taunts: tuple[str, ...] | list[str] | None = None,
    lines_overrides: Mapping[str, str] | None = None,
) -> dict[str, str]:
    flavor = PERSONALITY_FLAVOR.get(personality_id)
    if flavor is not None:
        titles = list(flavor["titles"])
        taunts = list(flavor["taunts"])
        description = custom_description or flavor["description"]
    else:
        titles = [
            f'"{ai_dir_name}"',
            '"The Strategist"',
            '"The Challenger"',
            '"The Tactician"',
            '"The Commander"',
            '"The Builder"',
            '"The Warden"',
            '"The Selfaware"',
        ]
        taunts = [
            "My plan is already in motion.",
            "Every tile on this map is accounted for.",
            "Adapt quickly or lose the field.",
            "Let us see whose strategy holds.",
        ]
        description = (
            custom_description
            or f"Selfaware-AI custom declarative personality pack ({personality_id}). "
            + _DYNAMIC_CASTLE_NOTE
        )
    if custom_titles:
        cleaned_titles = [str(t).strip() for t in custom_titles if str(t).strip()]
        for idx, t_val in enumerate(cleaned_titles[:8]):
            titles[idx] = t_val
    if custom_taunts:
        cleaned_taunts = [str(t).strip() for t in custom_taunts if str(t).strip()]
        for idx, t_val in enumerate(cleaned_taunts[:4]):
            taunts[idx] = t_val
    lines_dict = {
        "ai_name": ai_dir_name,
        "title_1": titles[0],
        "title_2": titles[1],
        "title_3": titles[2],
        "title_4": titles[3],
        "title_5": titles[4],
        "title_6": titles[5],
        "title_7": titles[6],
        "title_8": titles[7],
        "description": description,
        "unknown_1": ai_dir_name,
        "taunt_1": taunts[0],
        "taunt_2": taunts[1],
        "taunt_3": taunts[2],
        "taunt_4": taunts[3],
        "anger_1": "Error logged. Strategy updated.",
        "anger_2": "A solid move. I will counter it.",
        "plead": "Recalculating defensive options...",
        "nervous_1": "My keep is under pressure.",
        "nervous_2": "Win probability dropping. Adjusting posture.",
        "victory_1": "Match recorded. On to the next.",
        "victory_2": "Well played. Rematch whenever you are ready.",
        "victory_3": "Outcome matches projection.",
        "victory_4": "Victory secured by clean execution.",
        "request": "Send gold and I will press the advantage.",
        "thanks": "Supplies received and allocated.",
        "ally_death": "An ally has fallen. Rebalancing plan.",
        "congrats": "Good strike.",
        "boast": "Improving every round.",
        "help": "Reinforcements requested at my keep!",
        "extra": "...",
        "kick_player": "unused",
        "add_player": "unused",
        "siege": "Siege ring closing on your walls.",
        "no_attack_1": "Not yet. Force ratio is insufficient.",
        "no_attack_2": "Declined.",
        "no_help_1": "No spare troops available.",
        "no_help_2": "Declined.",
        "no_sent": "Nothing sent.",
        "sent": "Resources dispatched.",
        "team_winning": "Our coalition holds the lead.",
        "team_losing": "We are behind. Consolidating defenses.",
        "help_sent": "Relief force is en route.",
        "will_attack": "Target locked. Moving out.",
    }
    if lines_overrides:
        for k, v in lines_overrides.items():
            if isinstance(k, str) and isinstance(v, str) and v.strip():
                lines_dict[k] = v
    return lines_dict


def _build_engine_init_lua() -> str:
    """Generate strict _ENV-safe UCP 3.0.8 Lua module for `selfaware-engine`."""
    return (
        "-- Selfaware AI Engine UCP 3.0.8 module entry point (strict _ENV safe).\n"
        "-- Reads, validates, and applies UCP3 options.yml settings, writes the runtime\n"
        "-- bridge JSON config for the Stage-A helper runtime, and exposes getConfig()\n"
        "-- and applyDifficultyPlugin(tier) via UCP3 module exports.\n"
        "local type = type\n"
        "local pairs = pairs\n"
        "local ipairs = ipairs\n"
        "local tostring = tostring\n"
        "local tonumber = tonumber\n"
        "local error = error\n"
        "local pcall = pcall\n"
        "local math = math\n"
        "local string = string\n"
        "local table = table\n"
        "local io = io\n\n"
        "local DEFAULT_BRIDGE_PATH = " + json.dumps(DEFAULT_BRIDGE_CONFIG_PATH) + "\n\n"
        "local VALID_FAIRNESS = {\n"
        "  fair_human_strict = true,\n"
        "  fair_vs_shc_ai = true,\n"
        "  samurai_daniel_legacy = true,\n"
        "  handicap_human_apm = true,\n"
        "}\n\n"
        "local WITS_TIERS = {\n"
        "  casual = {\n"
        '    wits_tier = "casual",\n'
        "    decision_cadence_ticks = 80,\n"
        "    lookahead_depth = 1,\n"
        "    multitask_squad_cap = 2,\n"
        "    counter_adaptation_scale = 25,\n"
        "  },\n"
        "  standard = {\n"
        '    wits_tier = "standard",\n'
        "    decision_cadence_ticks = 40,\n"
        "    lookahead_depth = 2,\n"
        "    multitask_squad_cap = 4,\n"
        "    counter_adaptation_scale = 55,\n"
        "  },\n"
        "  tactician = {\n"
        '    wits_tier = "tactician",\n'
        "    decision_cadence_ticks = 16,\n"
        "    lookahead_depth = 3,\n"
        "    multitask_squad_cap = 8,\n"
        "    counter_adaptation_scale = 85,\n"
        "  },\n"
        "  nemesis = {\n"
        '    wits_tier = "nemesis",\n'
        "    decision_cadence_ticks = 4,\n"
        "    lookahead_depth = 4,\n"
        "    multitask_squad_cap = 16,\n"
        "    counter_adaptation_scale = 100,\n"
        "  },\n"
        "}\n\n"
        "local function extractValue(node)\n"
        '  if type(node) ~= "table" then\n'
        "    return node\n"
        "  end\n"
        '  if type(node.contents) == "table" then\n'
        "    if node.contents.value ~= nil then\n"
        "      return node.contents.value\n"
        "    end\n"
        '    if node.contents["suggested-value"] ~= nil then\n'
        '      return node.contents["suggested-value"]\n'
        "    end\n"
        "  end\n"
        "  if node.value ~= nil then\n"
        "    return node.value\n"
        "  end\n"
        "  return node\n"
        "end\n\n"
        "local function deepCopy(val)\n"
        '  if type(val) ~= "table" then\n'
        "    return val\n"
        "  end\n"
        "  local out = {}\n"
        "  for k, v in pairs(val) do\n"
        "    out[k] = deepCopy(v)\n"
        "  end\n"
        "  return out\n"
        "end\n\n"
        "local function clampInt(raw, lo, hi, fallback)\n"
        "  local n = tonumber(raw)\n"
        "  if n == nil then\n"
        "    return fallback\n"
        "  end\n"
        "  local i = math.floor(n + 0.5)\n"
        "  if i < lo then return lo end\n"
        "  if i > hi then return hi end\n"
        "  return i\n"
        "end\n\n"
        "local function escapeJsonString(s)\n"
        '  local escaped = string.gsub(s, "\\\\", "\\\\\\\\")\n'
        "  escaped = string.gsub(escaped, '\"', '\\\\\"')\n"
        '  escaped = string.gsub(escaped, "\\n", "\\\\n")\n'
        '  escaped = string.gsub(escaped, "\\r", "\\\\r")\n'
        '  escaped = string.gsub(escaped, "\\t", "\\\\t")\n'
        "  return '\"' .. escaped .. '\"'\n"
        "end\n\n"
        "local function isArray(tbl)\n"
        "  local count = 0\n"
        "  for k, _ in pairs(tbl) do\n"
        '    if type(k) ~= "number" or k < 1 or math.floor(k) ~= k then\n'
        "      return false\n"
        "    end\n"
        "    count = count + 1\n"
        "  end\n"
        "  return count > 0 and count == #tbl\n"
        "end\n\n"
        "local function encodeJson(val)\n"
        "  local t = type(val)\n"
        '  if val == nil then return "null" end\n'
        '  if t == "boolean" then return val and "true" or "false" end\n'
        '  if t == "number" then return tostring(val) end\n'
        '  if t == "string" then return escapeJsonString(val) end\n'
        '  if t == "table" then\n'
        "    if isArray(val) then\n"
        "      local parts = {}\n"
        "      for i = 1, #val do\n"
        "        parts[i] = encodeJson(val[i])\n"
        "      end\n"
        '      return "[" .. table.concat(parts, ",") .. "]"\n'
        "    end\n"
        "    local keys = {}\n"
        "    for k, _ in pairs(val) do\n"
        "      keys[#keys + 1] = tostring(k)\n"
        "    end\n"
        "    table.sort(keys)\n"
        "    local parts = {}\n"
        "    for i = 1, #keys do\n"
        "      local k = keys[i]\n"
        "      local v = val[k]\n"
        "      if v == nil then v = val[tonumber(k)] end\n"
        '      parts[#parts + 1] = escapeJsonString(k) .. ":" .. encodeJson(v)\n'
        "    end\n"
        '    return "{" .. table.concat(parts, ",") .. "}"\n'
        "  end\n"
        "  return escapeJsonString(tostring(val))\n"
        "end\n\n"
        "local function logWarning(msg)\n"
        "  local okLog, logFn = pcall(function() return log end)\n"
        "  if okLog and logFn ~= nil then\n"
        "    local okLvl, warnLvl = pcall(function() return WARNING end)\n"
        "    local lvl = (okLvl and warnLvl ~= nil) and warnLvl or 2\n"
        "    pcall(logFn, lvl, msg)\n"
        "  end\n"
        "end\n\n"
        "local function writeBridgeFile(path, payload)\n"
        "  if not io or not io.open or not path then\n"
        '    local err = "io unavailable"\n'
        '    logWarning("selfaware-engine: cannot write bridge config \'" .. tostring(path) .. "\': " .. err)\n'
        "    return false, err\n"
        "  end\n"
        '  local ok, fh, openErr = pcall(io.open, path, "wb")\n'
        "  if not ok or not fh then\n"
        '    local err = tostring(openErr or fh or "open failed")\n'
        '    logWarning("selfaware-engine: failed to open bridge config \'" .. tostring(path) .. "\' (missing directory or permission denied): " .. err)\n'
        "    return false, err\n"
        "  end\n"
        '  fh:write(encodeJson(payload) .. "\\n")\n'
        "  fh:close()\n"
        "  return true, nil\n"
        "end\n\n"
        "local M = {\n"
        "  enabled = false,\n"
        "  bridgeConfigPath = DEFAULT_BRIDGE_PATH,\n"
        "  activeConfig = {},\n"
        "  lastWriteOk = false,\n"
        "  lastWriteError = nil,\n"
        "}\n\n"
        "local function resolveSelf(arg1, arg2, arg3)\n"
        "  if arg1 == M then\n"
        "    return arg2, arg3\n"
        "  end\n"
        "  return arg1, arg2\n"
        "end\n\n"
        "local function firstNonNil(a, b)\n"
        "  if a ~= nil then return a end\n"
        "  return b\n"
        "end\n\n"
        "local function parseBool(raw, fallback)\n"
        "  if raw == nil then return fallback end\n"
        '  if type(raw) == "boolean" then return raw end\n'
        '  if raw == "true" or raw == 1 then return true end\n'
        '  if raw == "false" or raw == 0 then return false end\n'
        "  return fallback\n"
        "end\n\n"
        "local function extractPersonalities(raw)\n"
        "  local out = {}\n"
        '  if type(raw) ~= "table" then return out end\n'
        "  for slot, entry in pairs(raw) do\n"
        '    if type(entry) == "table" then\n'
        "      out[tostring(slot)] = {\n"
        "        id = extractValue(entry.id),\n"
        "        pack_path = extractValue(entry.packPath or entry.pack_path),\n"
        "        fairness_profile = extractValue(entry.fairnessProfile or entry.fairness_profile),\n"
        "      }\n"
        "    end\n"
        "  end\n"
        "  return out\n"
        "end\n\n"
        "function M.enable(self, config)\n"
        '  local cfg = (type(config) == "table") and config or {}\n'
        '  local fairnessTbl = (type(cfg.fairness) == "table") and cfg.fairness or {}\n'
        '  local diffTbl = (type(cfg.difficulty) == "table") and cfg.difficulty or {}\n'
        '  local teleTbl = (type(cfg.telemetry) == "table") and cfg.telemetry or {}\n'
        '  local balTbl = (type(cfg.balance) == "table") and cfg.balance or {}\n\n'
        "  local fairnessProfile = extractValue(cfg.fairness_profile)\n"
        "  if fairnessProfile == nil then\n"
        "    fairnessProfile = extractValue(fairnessTbl.profile)\n"
        "  end\n"
        "  if fairnessProfile == nil then\n"
        '    fairnessProfile = "fair_vs_shc_ai"\n'
        "  end\n"
        '  if type(fairnessProfile) ~= "string" or not VALID_FAIRNESS[fairnessProfile] then\n'
        '    error("Invalid fairness_profile: " .. tostring(fairnessProfile))\n'
        "  end\n\n"
        "  local witsTier = extractValue(cfg.wits_tier)\n"
        "  if witsTier == nil then\n"
        "    witsTier = extractValue(diffTbl.tier)\n"
        "  end\n"
        "  if witsTier == nil then\n"
        '    witsTier = "standard"\n'
        "  end\n"
        '  if type(witsTier) ~= "string" or WITS_TIERS[witsTier] == nil then\n'
        '    error("Invalid wits_tier: " .. tostring(witsTier))\n'
        "  end\n"
        "  local tierDefaults = WITS_TIERS[witsTier]\n\n"
        "  local telemetryEnabled = parseBool(\n"
        "    firstNonNil(extractValue(cfg.telemetry_enabled), extractValue(teleTbl.enabled)),\n"
        "    true\n"
        "  )\n"
        "  local decisionTrace = parseBool(\n"
        "    firstNonNil(extractValue(cfg.decision_trace), extractValue(teleTbl.decisionTrace)),\n"
        "    false\n"
        "  )\n"
        "  local snapshotInterval = clampInt(\n"
        "    firstNonNil(extractValue(cfg.snapshot_interval_ticks), extractValue(teleTbl.snapshotIntervalTicks)),\n"
        "    1, 800, 50\n"
        "  )\n"
        "  local balanceAutoProbe = parseBool(\n"
        "    firstNonNil(extractValue(cfg.balance_auto_probe), extractValue(balTbl.autoProbe)),\n"
        "    true\n"
        "  )\n\n"
        "  local bridgePath = extractValue(cfg.bridge_config_path)\n"
        '  if type(bridgePath) == "string" and #bridgePath > 0 then\n'
        "    M.bridgeConfigPath = bridgePath\n"
        "  end\n\n"
        "  M.activeConfig = {\n"
        "    enabled = true,\n"
        '    schema_version = "selfaware-engine-bridge.v1",\n'
        "    fairness_profile = fairnessProfile,\n"
        "    wits_tier = witsTier,\n"
        "    decision_cadence_ticks = clampInt(\n"
        "      extractValue(diffTbl.decisionCadenceTicks),\n"
        "      1, 120, tierDefaults.decision_cadence_ticks\n"
        "    ),\n"
        "    lookahead_depth = clampInt(\n"
        "      extractValue(diffTbl.lookaheadDepth),\n"
        "      1, 4, tierDefaults.lookahead_depth\n"
        "    ),\n"
        "    multitask_squad_cap = clampInt(\n"
        "      extractValue(diffTbl.multitaskSquadCap),\n"
        "      1, 16, tierDefaults.multitask_squad_cap\n"
        "    ),\n"
        "    counter_adaptation_scale = clampInt(\n"
        "      extractValue(diffTbl.counterAdaptationScale),\n"
        "      0, 100, tierDefaults.counter_adaptation_scale\n"
        "    ),\n"
        "    telemetry_enabled = telemetryEnabled,\n"
        "    decision_trace = decisionTrace,\n"
        "    snapshot_interval_ticks = snapshotInterval,\n"
        "    balance_auto_probe = balanceAutoProbe,\n"
        "    personalities = extractPersonalities(cfg.personalities),\n"
        "  }\n"
        "  M.enabled = true\n"
        "  local ok, err = writeBridgeFile(M.bridgeConfigPath, M.activeConfig)\n"
        "  M.lastWriteOk = ok\n"
        "  M.lastWriteError = err\n"
        '  local seatsProbe = io and io.open and io.open("ucp/villagestudio/seats.txt", "r") or nil\n'
        "  if seatsProbe then\n"
        "    seatsProbe:close()\n"
        "    M.runtimeHelperAttached = true\n"
        "  else\n"
        "    M.runtimeHelperAttached = false\n"
        '    logWarning("selfaware-engine: Python Selfaware runtime helper is NOT attached " ..\n'
        '      "(ucp/villagestudio/seats.txt missing). Start `python ai/run.py --attach` " ..\n'
        '      "for Selfaware-AI personalities to actively control their seats.")\n'
        "  end\n"
        "  return deepCopy(M.activeConfig)\n"
        "end\n\n"
        "function M.applyDifficultyPlugin(arg1, arg2, arg3)\n"
        "  local tier, overrides = resolveSelf(arg1, arg2, arg3)\n"
        '  if type(tier) ~= "string" or WITS_TIERS[tier] == nil then\n'
        '    error("Unknown difficulty tier: " .. tostring(tier))\n'
        "  end\n"
        "  if not M.enabled then\n"
        "    M.enable(M, {})\n"
        "  end\n"
        "  local defaults = WITS_TIERS[tier]\n"
        '  local ov = (type(overrides) == "table") and overrides or {}\n'
        "  M.activeConfig.wits_tier = defaults.wits_tier\n"
        "  M.activeConfig.decision_cadence_ticks = clampInt(\n"
        "    extractValue(ov.decisionCadenceTicks or ov.decision_cadence_ticks),\n"
        "    1, 120, defaults.decision_cadence_ticks\n"
        "  )\n"
        "  M.activeConfig.lookahead_depth = clampInt(\n"
        "    extractValue(ov.lookaheadDepth or ov.lookahead_depth),\n"
        "    1, 4, defaults.lookahead_depth\n"
        "  )\n"
        "  M.activeConfig.multitask_squad_cap = clampInt(\n"
        "    extractValue(ov.multitaskSquadCap or ov.multitask_squad_cap),\n"
        "    1, 16, defaults.multitask_squad_cap\n"
        "  )\n"
        "  M.activeConfig.counter_adaptation_scale = clampInt(\n"
        "    extractValue(ov.counterAdaptationScale or ov.counter_adaptation_scale),\n"
        "    0, 100, defaults.counter_adaptation_scale\n"
        "  )\n"
        "  local ok, err = writeBridgeFile(M.bridgeConfigPath, M.activeConfig)\n"
        "  M.lastWriteOk = ok\n"
        "  M.lastWriteError = err\n"
        '  local seatsProbe = io and io.open and io.open("ucp/villagestudio/seats.txt", "r") or nil\n'
        "  if seatsProbe then\n"
        "    seatsProbe:close()\n"
        "    M.runtimeHelperAttached = true\n"
        "  else\n"
        "    M.runtimeHelperAttached = false\n"
        '    logWarning("selfaware-engine: Python Selfaware runtime helper is NOT attached " ..\n'
        '      "(ucp/villagestudio/seats.txt missing). Start `python ai/run.py --attach` " ..\n'
        '      "for Selfaware-AI personalities to actively control their seats.")\n'
        "  end\n"
        "  return deepCopy(M.activeConfig)\n"
        "end\n\n"
        "function M.getConfig()\n"
        "  return deepCopy(M.activeConfig)\n"
        "end\n\n"
        "function M.disable(self, config)\n"
        "  M.enabled = false\n"
        "  M.activeConfig = {}\n"
        "  local ok, err = writeBridgeFile(M.bridgeConfigPath, { enabled = false })\n"
        "  M.lastWriteOk = ok\n"
        "  M.lastWriteError = err\n"
        "end\n\n"
        "return M\n"
    )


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
                    {
                        "url": "selfaware-engine.balance.autoProbe",
                        "text": "Auto-probe active balance tables (Vanilla / Ascension)",
                        "display": "Checkbox",
                        "contents": {"type": "boolean", "value": True},
                    },
                ],
            },
        ],
    }
    init_lua = _build_engine_init_lua()
    desc_en = (
        "# Selfaware AI Engine\n\n"
        "Core UCP 3.0.8 module providing the fairness-gated L0 observation layer, "
        "declarative L2-L3 Mind configuration hooks, and structured match telemetry.\n\n"
        "## Security Note (Unsigned Dev Module)\n\n"
        "Local development builds of `selfaware-engine` are unsigned. Official UCP 3.0.8 "
        "requires either signing the module into a signed release store or launching with "
        "`--ucp-no-security` (`allow_unsigned_modules=True` in `build_launch_args()`).\n"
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


def _json_plain(obj: Any) -> Any:
    if isinstance(obj, Mapping):
        return {str(k): _json_plain(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_json_plain(v) for v in obj]
    return obj


def _load_or_compile_pack(
    spec_path: Path,
    *,
    lobby_slot_override: str | None = None,
) -> tuple[Any, dict[str, Any] | None]:
    """Load an `ai-pack.v2` JSON or compile a `strategy-author.v1` JSON into `(AIPackV2, op_policy)`.

    Delegates to `tools.creator.load_pack_or_author` so scaffolded `strategy-author.v1`
    files carrying creator-level `lobby_slot` compile cleanly without rejecting `lobby_slot`.
    """
    from tools.creator import load_pack_or_author

    pack, op_policy, _src_fmt = load_pack_or_author(
        spec_path,
        lobby_slot_override=lobby_slot_override,
    )
    return pack, op_policy


def _slug_plugin_name(pack_id: str, display_name: str) -> str:
    tokens = re.findall(r"[A-Za-z0-9]+", display_name or pack_id)
    camel = "".join(t[:1].upper() + t[1:] for t in tokens) or "Custom"
    return f"Selfaware-AI-{camel}"


def _write_personality_plugin_from_pack(
    plugins_dir: Path,
    *,
    name: str,
    display_name: str,
    pack: Any,
    author: str = AUTHOR,
    version: str = SERIES_VERSION,
    competitive_equal_troops: bool = False,
    operation_policy: dict[str, Any] | None = None,
    description: str | None = None,
    titles: tuple[str, ...] | list[str] | None = None,
    taunts: tuple[str, ...] | list[str] | None = None,
    lines_overrides: Mapping[str, str] | None = None,
    portrait_path: Path | str | None = None,
    repo_root: Path | None = None,
) -> Path:
    safe_name = _validate_safe_plugin_name(name)
    safe_ver = _validate_semver(version)
    safe_author = str(author).strip() or AUTHOR
    personality_id = pack.id
    ai_dir_name = _validate_safe_plugin_name(_personality_dir_name(safe_name))
    plugins_dir.mkdir(parents=True, exist_ok=True)
    plug_dir = _ensure_contained_dir(plugins_dir / f"{safe_name}-{safe_ver}", plugins_dir)
    pack_rel_root = f"ucp/plugins/{safe_name}-{safe_ver}/resources/ai/{ai_dir_name}/"
    pack_rel_json = f"{pack_rel_root}ai.json"

    resolved_portrait: Path | None = None
    if portrait_path is not None:
        resolved_portrait = Path(portrait_path)
        if not resolved_portrait.is_file():
            raise FileNotFoundError(f"Portrait file not found: {resolved_portrait}")

    res_ai_root = _ensure_contained_dir(plug_dir / "resources" / "ai", plug_dir)
    if res_ai_root.is_dir():
        shutil.rmtree(res_ai_root)

    definition = {
        "name": safe_name,
        "display-name": display_name,
        "version": safe_ver,
        "author": safe_author,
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
        "name": ai_dir_name,
        "root": pack_rel_root,
        "active": True,
    }
    slot_swapper_cfg: dict[str, Any] = {
        "lines": {"contents": {"suggested-value": dict(swapper_entry)}},
        "aiv": {"contents": {"suggested-value": dict(swapper_entry)}},
        "startTroops": {"contents": {"suggested-value": dict(swapper_entry)}},
    }
    if resolved_portrait is not None:
        slot_swapper_cfg["portrait"] = {"contents": {"suggested-value": dict(swapper_entry)}}

    config = {
        "meta": {"version": "1.0.0"},
        "config-sparse": {
            "modules": {
                "aiSwapper": {
                    "config": {
                        "ai": {
                            pack.lobby_slot: slot_swapper_cfg,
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
    flavor = PERSONALITY_FLAVOR.get(personality_id)
    resolved_description = (
        description.strip()
        if isinstance(description, str) and description.strip()
        else (
            flavor["description"]
            if flavor is not None
            else (
                f"Selfaware-AI custom personality '{display_name}' ({personality_id}, "
                f"slot '{pack.lobby_slot}', primary '{pack.portfolio.primary_strategy}'). "
                + _DYNAMIC_CASTLE_NOTE
            )
        )
    )
    meta_json = {
        "name": ai_dir_name,
        "description": resolved_description,
        "author": safe_author,
        "link": "",
        "version": safe_ver,
        "defaultLang": "en",
        "supportedLang": ["en"],
        "switched": {
            "aiv": True,
            "startTroops": True,
            "lines": True,
            "portrait": resolved_portrait is not None,
            "binks": False,
            "speech": False,
            "aic": False,
            "lord": False,
        },
    }
    if competitive_equal_troops:
        troops = {k: dict(v) for k, v in COMPETITIVE_EQUAL_START_TROOPS.items()}
    else:
        base_troops = PERSONALITY_START_TROOPS.get(personality_id, COMPETITIVE_EQUAL_START_TROOPS)
        troops = {k: dict(v) for k, v in base_troops.items()}
    character_json = {"startTroops": troops}
    lines_json = _build_lines_json(
        ai_dir_name,
        personality_id,
        custom_description=resolved_description,
        custom_titles=titles,
        custom_taunts=taunts,
        lines_overrides=lines_overrides,
    )
    empty_aiv_src = _resolve_empty_castle_aiv(repo_root)
    aiv_mapping_json: dict[str, str] = {key: EMPTY_CASTLE_AIV_FILENAME for key in AIV_CASTLE_KEYS}

    runtime_warning_note = (
        "\n## Runtime Helper Required\n\n"
        "> **Warning:** This UCP 3.0.8 plugin packages lobby slot metadata, starting troops, "
        "and declarative `ai.json` v2 strategy configuration (zero Lua code). To let this "
        "Selfaware-AI personality actively control its seat in Stronghold Crusader, attach the "
        "Python Selfaware runtime helper (`python ai/run.py --attach`) while playing. If the "
        "Python runtime helper is not attached, `ucp/villagestudio/seats.txt` will be absent "
        "and Stronghold Crusader will not run Selfaware-AI decisions for this seat.\n"
    )
    desc_en = (
        f"# {display_name}\n\n"
        f"Pure declarative personality pack (`{pack.id}`, v{safe_ver}, by {safe_author}, "
        f"slot `{pack.lobby_slot}`, primary strategy `{pack.portfolio.primary_strategy}`, "
        f"zero Lua code).\n" + runtime_warning_note
    )
    readme_md = (
        f"# {display_name} (`{safe_name}` v{safe_ver})\n\n"
        f"- **Author:** {safe_author}\n"
        f"- **Pack ID:** `{pack.id}`\n"
        f"- **Lobby Slot:** `{pack.lobby_slot}`\n"
        f"- **Primary Strategy:** `{pack.portfolio.primary_strategy}`\n"
        f"- **Fairness Profile:** `{pack.fairness_profile}`\n" + runtime_warning_note
    )
    ai_res_dir = plug_dir / "resources" / "ai" / ai_dir_name
    _write_text(plug_dir / "definition.yml", dump_yaml(definition))
    _write_text(plug_dir / "config.yml", dump_yaml(config))
    _write_text(ai_res_dir / "meta.json", json.dumps(meta_json, indent=2) + "\n")
    _write_text(ai_res_dir / "character.json", json.dumps(character_json, indent=2) + "\n")
    _write_text(ai_res_dir / "lines.json", json.dumps(lines_json, indent=2) + "\n")
    aiv_dir = ai_res_dir / "aiv"
    aiv_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(empty_aiv_src, aiv_dir / EMPTY_CASTLE_AIV_FILENAME)
    _write_text(aiv_dir / "mapping.json", json.dumps(aiv_mapping_json, indent=2) + "\n")
    _write_text(ai_res_dir / "ai.json", json.dumps(pack.to_dict(), indent=2) + "\n")
    if resolved_portrait is not None:
        portrait_dest_dir = ai_res_dir / "portrait"
        portrait_dest_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(resolved_portrait, portrait_dest_dir / resolved_portrait.name)
    if operation_policy is not None:
        _write_text(
            ai_res_dir / "operation_policy.json",
            json.dumps(operation_policy, indent=2, sort_keys=True) + "\n",
        )
    _write_text(plug_dir / "locale" / "description-en.md", desc_en)
    _write_text(plug_dir / "README.md", readme_md)
    return plug_dir


def build_custom_personality_plugin(
    plugins_dir: Path | str,
    spec_path: Path | str,
    *,
    plugin_name: str | None = None,
    display_name: str | None = None,
    lobby_slot: str | None = None,
    author: str = AUTHOR,
    version: str = SERIES_VERSION,
    competitive_equal_troops: bool = False,
    description: str | None = None,
    titles: tuple[str, ...] | list[str] | None = None,
    taunts: tuple[str, ...] | list[str] | None = None,
    lines_overrides: Mapping[str, str] | None = None,
    portrait_path: Path | str | None = None,
) -> tuple[Path, Any]:
    """Compile and package ANY human-authored `strategy-author.v1` or `ai-pack.v2` JSON as a UCP 3.0.8 plugin."""
    src = Path(spec_path)
    pack, op_policy = _load_or_compile_pack(src, lobby_slot_override=lobby_slot)
    resolved_display = display_name or f"Selfaware AI: {pack.name}"
    resolved_name = _validate_safe_plugin_name(plugin_name or _slug_plugin_name(pack.id, pack.name))
    plug_dir = _write_personality_plugin_from_pack(
        Path(plugins_dir),
        name=resolved_name,
        display_name=resolved_display,
        pack=pack,
        author=author,
        version=version,
        competitive_equal_troops=competitive_equal_troops,
        operation_policy=op_policy,
        description=description,
        titles=titles,
        taunts=taunts,
        lines_overrides=lines_overrides,
        portrait_path=portrait_path,
    )
    return plug_dir, pack


def _build_personality_plugin(
    plugins_dir: Path,
    name: str,
    display_name: str,
    personality_id: str,
    personalities_root: Path,
    *,
    competitive_equal_troops: bool = False,
) -> Path:
    src_json = personalities_root / personality_id / "ai.json"
    pack = load_pack(src_json)
    return _write_personality_plugin_from_pack(
        plugins_dir,
        name=name,
        display_name=display_name,
        pack=pack,
        competitive_equal_troops=competitive_equal_troops,
    )


def build_series(
    output_dir: Path | str,
    *,
    repo_root: Path | None = None,
    extra_packs: tuple[Path | str | tuple[Path | str, str | None], ...] = (),
    competitive_equal_troops: bool = False,
    author: str = AUTHOR,
    version: str = SERIES_VERSION,
) -> BuildResult:
    """Build the UCP 3.0.8 engine + core + difficulty + personality series cleanly into `output_dir`.

    Supports custom `extra_packs` (`strategy-author.v1` or `ai-pack.v2`), rejects `lobby_slot`
    collisions fail-closed, and supports `competitive_equal_troops=True` for equal league starts.
    """
    out = Path(output_dir)
    root = repo_root if repo_root is not None else Path(__file__).resolve().parents[2]
    personalities_root = root / "ai" / "personalities"

    # Validate full manifest (all built-in + custom plugin names & lobby slots) BEFORE touching disk
    claimed_slots: dict[str, str] = {}
    claimed_names: set[str] = {
        "Selfaware-AI-Core",
        *(n for n, _, _ in DIFFICULTY_PLUGINS),
    }
    builtin_plans: list[tuple[str, str, str, Any]] = []
    for name, display_name, personality_id in PERSONALITY_PLUGINS:
        src_json = personalities_root / personality_id / "ai.json"
        pack = load_pack(src_json)
        safe_name = _validate_safe_plugin_name(name)
        if safe_name.lower() in {n.lower() for n in claimed_names}:
            raise ValueError(f"Duplicate plugin name '{safe_name}'")
        prev = claimed_slots.get(pack.lobby_slot)
        if prev is not None:
            raise ValueError(
                f"Personality lobby_slot collision on '{pack.lobby_slot}': {prev} vs {safe_name}"
            )
        claimed_names.add(safe_name)
        claimed_slots[pack.lobby_slot] = safe_name
        builtin_plans.append((safe_name, display_name, personality_id, pack))

    custom_plans: list[tuple[str, str, Any, dict[str, Any] | None]] = []
    for item in extra_packs:
        if isinstance(item, tuple):
            spec_p, slot_ov = item
        else:
            spec_p, slot_ov = item, None
        pack, op_policy = _load_or_compile_pack(Path(spec_p), lobby_slot_override=slot_ov)
        pname = _validate_safe_plugin_name(_slug_plugin_name(pack.id, pack.name))
        if pname.lower() in {n.lower() for n in claimed_names}:
            raise ValueError(
                f"Duplicate plugin name '{pname}' from {spec_p} collides with an existing extension"
            )
        prev = claimed_slots.get(pack.lobby_slot)
        if prev is not None:
            raise ValueError(
                f"Personality lobby_slot collision on '{pack.lobby_slot}': {prev} vs {pname} ({spec_p})"
            )
        claimed_names.add(pname)
        claimed_slots[pack.lobby_slot] = pname
        custom_plans.append((pname, f"Selfaware AI: {pack.name}", pack, op_policy))

    modules_dir = out / "modules"
    plugins_dir = out / "plugins"
    modules_dir.mkdir(parents=True, exist_ok=True)
    plugins_dir.mkdir(parents=True, exist_ok=True)

    module_dirs = [_build_engine_module(modules_dir)]
    plugin_dirs = [_build_core_plugin(plugins_dir)]

    for name, display_name, tier in DIFFICULTY_PLUGINS:
        plugin_dirs.append(_build_difficulty_plugin(plugins_dir, name, display_name, tier))

    for safe_name, display_name, _pid, pack in builtin_plans:
        plugin_dirs.append(
            _write_personality_plugin_from_pack(
                plugins_dir,
                name=safe_name,
                display_name=display_name,
                pack=pack,
                competitive_equal_troops=competitive_equal_troops,
                repo_root=root,
            )
        )

    for pname, display_name, pack, op_policy in custom_plans:
        plugin_dirs.append(
            _write_personality_plugin_from_pack(
                plugins_dir,
                name=pname,
                display_name=display_name,
                pack=pack,
                author=author,
                version=version,
                competitive_equal_troops=competitive_equal_troops,
                operation_policy=op_policy,
                repo_root=root,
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

    # Independent composability & aiSwapper 1.5.0 deep resource validation for ALL personality
    # plugins (the 5 built-ins PLUS any custom personality plugins packaged via --extra-pack /
    # build_custom_personality_plugin): must NOT belong to the mutually exclusive difficulty family
    # and must target distinct lobby slots with valid meta.json, character.json, lines.json,
    # aiv/mapping.json, ai.json v2, and consistent config.yml bindings.
    non_personality_exts = {
        "selfaware-engine",
        "Selfaware-AI-Core",
        *(n for n, _, _ in DIFFICULTY_PLUGINS),
    }
    personality_names = [pname for pname, _, _ in PERSONALITY_PLUGINS]
    for ext_name, (_ext_dir, ext_def) in sorted(defs_by_name.items()):
        if (
            ext_def.get("type") == "plugin"
            and ext_name not in non_personality_exts
            and ext_name not in personality_names
        ):
            personality_names.append(ext_name)

    seen_slots: dict[str, str] = {}
    for pname in personality_names:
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

        ai_dir_name = _personality_dir_name(pname)
        ai_res_dir = pdir / "resources" / "ai" / ai_dir_name
        req_files = (
            ai_res_dir / "meta.json",
            ai_res_dir / "character.json",
            ai_res_dir / "lines.json",
            ai_res_dir / "aiv" / "mapping.json",
            ai_res_dir / "ai.json",
        )
        for rf in req_files:
            if not rf.is_file():
                errors.append(
                    f"{pname}: missing required aiSwapper resource {rf.relative_to(pdir)}"
                )

        meta_path = ai_res_dir / "meta.json"
        if meta_path.is_file():
            try:
                meta = json.loads(meta_path.read_text(encoding="utf-8"))
                for mk in (
                    "name",
                    "description",
                    "author",
                    "version",
                    "defaultLang",
                    "supportedLang",
                    "switched",
                ):
                    if mk not in meta:
                        errors.append(f"{pname}/meta.json: missing required key '{mk}'")
                sw = meta.get("switched") or {}
                expected_sw = {
                    "aiv": True,
                    "startTroops": True,
                    "lines": True,
                    "binks": False,
                    "speech": False,
                    "aic": False,
                    "lord": False,
                }
                for sw_k, sw_v in expected_sw.items():
                    if sw.get(sw_k) is not sw_v:
                        errors.append(
                            f"{pname}/meta.json: switched.{sw_k}={sw.get(sw_k)!r} != {sw_v!r}"
                        )
                if not isinstance(sw.get("portrait"), bool):
                    errors.append(f"{pname}/meta.json: switched.portrait must be bool")
                elif sw.get("portrait") is True:
                    p_dir = ai_res_dir / "portrait"
                    if not p_dir.is_dir() or not any(p_dir.iterdir()):
                        errors.append(
                            f"{pname}/meta.json: switched.portrait=True but portrait/ directory is empty"
                        )
            except Exception as exc:
                errors.append(f"{pname}/meta.json: parse error: {exc}")

        char_path = ai_res_dir / "character.json"
        if char_path.is_file():
            try:
                ch = json.loads(char_path.read_text(encoding="utf-8"))
                st = ch.get("startTroops")
                if not isinstance(st, dict) or not {"normal", "crusader", "deathmatch"} <= set(st):
                    errors.append(
                        f"{pname}/character.json: startTroops must define normal, crusader, deathmatch"
                    )
            except Exception as exc:
                errors.append(f"{pname}/character.json: parse error: {exc}")

        lines_path = ai_res_dir / "lines.json"
        if lines_path.is_file():
            try:
                ln = json.loads(lines_path.read_text(encoding="utf-8"))
                for lk in ("ai_name", "description", "title_1", "taunt_1", "victory_1"):
                    if not isinstance(ln.get(lk), str) or not ln[lk]:
                        errors.append(f"{pname}/lines.json: missing non-empty key '{lk}'")
            except Exception as exc:
                errors.append(f"{pname}/lines.json: parse error: {exc}")

        _validate_aiv_mapping(pname, ai_res_dir, errors)

        ai_json_path = ai_res_dir / "ai.json"
        if ai_json_path.is_file():
            try:
                pack = validate_pack(json.loads(ai_json_path.read_text(encoding="utf-8")))
            except Exception as exc:
                errors.append(f"{pname}/ai.json: invalid ai-pack.v2: {exc}")
                pack = None
            if pack is not None:
                prev = seen_slots.get(pack.lobby_slot)
                if prev is not None and prev != pname:
                    errors.append(
                        f"Personality lobby_slot collision on '{pack.lobby_slot}': {prev} vs {pname}"
                    )
                seen_slots[pack.lobby_slot] = pname
                cfg_path = pdir / "config.yml"
                if cfg_path.is_file():
                    try:
                        cfg_data = parse_yaml(cfg_path.read_text(encoding="utf-8"))
                        mods = (
                            (cfg_data.get("config-sparse") or {}).get("modules") or {}
                            if isinstance(cfg_data, dict)
                            else {}
                        )
                        sw_ai = ((mods.get("aiSwapper") or {}).get("config") or {}).get("ai") or {}
                        eng_p = ((mods.get("selfaware-engine") or {}).get("config") or {}).get(
                            "personalities"
                        ) or {}
                        if pack.lobby_slot not in sw_ai:
                            errors.append(
                                f"{pname}/config.yml: aiSwapper missing lobby_slot '{pack.lobby_slot}'"
                            )
                        if pack.lobby_slot not in eng_p:
                            errors.append(
                                f"{pname}/config.yml: selfaware-engine missing lobby_slot '{pack.lobby_slot}'"
                            )
                    except YamlParseError:
                        pass  # Already recorded in YAML parse check above

    # Validate selfaware-engine/init.lua exists and exports required API
    engine_entry = defs_by_name.get("selfaware-engine")
    if engine_entry is not None:
        init_lua_path = engine_entry[0] / "init.lua"
        if not init_lua_path.is_file():
            errors.append("selfaware-engine: missing init.lua")
        else:
            lua_src = init_lua_path.read_text(encoding="utf-8")
            for sym in (
                "function M.enable",
                "function M.getConfig",
                "function M.applyDifficultyPlugin",
                "function M.disable",
            ):
                if sym not in lua_src:
                    errors.append(f"selfaware-engine/init.lua: missing required export '{sym}'")

    return ValidationReport(
        ok=not errors,
        extensions_checked=len(defs_by_name),
        errors=tuple(errors),
        families=families,
    )


def validate_single_plugin(plugin_dir: Path | str) -> ValidationReport:
    """Strictly validate a standalone custom personality plugin directory."""
    pdir = Path(plugin_dir)
    errors: list[str] = []
    if not pdir.is_dir():
        return ValidationReport(
            ok=False,
            extensions_checked=0,
            errors=(f"Missing plugin directory: {pdir}",),
            families={},
        )
    def_path = pdir / "definition.yml"
    if not def_path.is_file():
        return ValidationReport(
            ok=False,
            extensions_checked=0,
            errors=(f"{pdir.name}: missing definition.yml",),
            families={},
        )
    try:
        pdef = parse_yaml(def_path.read_text(encoding="utf-8"))
    except YamlParseError as exc:
        return ValidationReport(
            ok=False,
            extensions_checked=1,
            errors=(f"{pdir.name}/definition.yml: YAML parse error: {exc}",),
            families={},
        )
    if not isinstance(pdef, dict):
        errors.append(f"{pdir.name}/definition.yml: root must be a mapping")
        pdef = {}
    for req_key in ("name", "display-name", "version", "author", "type", "game", "tags", "meta"):
        if req_key not in pdef:
            errors.append(f"{pdir.name}/definition.yml: missing key '{req_key}'")
    if pdef.get("type") != "plugin":
        errors.append(f"{pdir.name}: expected type='plugin', got {pdef.get('type')!r}")
    if pdef.get("version") and not _SEMVER_RE.match(str(pdef.get("version"))):
        errors.append(f"{pdir.name}: invalid semver version {pdef.get('version')!r}")
    if list(pdir.rglob("*.lua")):
        errors.append(f"{pdir.name}: custom personality plugin must contain zero Lua files")

    pname = str(pdef.get("name", pdir.name))
    ai_dir_name = _personality_dir_name(pname)
    ai_res_dir = pdir / "resources" / "ai" / ai_dir_name
    for rf in (
        pdir / "config.yml",
        ai_res_dir / "meta.json",
        ai_res_dir / "character.json",
        ai_res_dir / "lines.json",
        ai_res_dir / "aiv" / "mapping.json",
        ai_res_dir / "ai.json",
        pdir / "README.md",
    ):
        if not rf.is_file():
            errors.append(f"{pname}: missing required file {rf.relative_to(pdir)}")

    _validate_aiv_mapping(pname, ai_res_dir, errors)

    if (ai_res_dir / "ai.json").is_file():
        try:
            pack = validate_pack(json.loads((ai_res_dir / "ai.json").read_text(encoding="utf-8")))
        except Exception as exc:
            errors.append(f"{pname}/ai.json: invalid ai-pack.v2: {exc}")
            pack = None
        if pack is not None and (pdir / "config.yml").is_file():
            try:
                cfg_data = parse_yaml((pdir / "config.yml").read_text(encoding="utf-8"))
                mods = (
                    (cfg_data.get("config-sparse") or {}).get("modules") or {}
                    if isinstance(cfg_data, dict)
                    else {}
                )
                sw_ai = ((mods.get("aiSwapper") or {}).get("config") or {}).get("ai") or {}
                eng_p = ((mods.get("selfaware-engine") or {}).get("config") or {}).get(
                    "personalities"
                ) or {}
                if pack.lobby_slot not in sw_ai:
                    errors.append(f"{pname}/config.yml: aiSwapper missing slot '{pack.lobby_slot}'")
                if pack.lobby_slot not in eng_p:
                    errors.append(
                        f"{pname}/config.yml: selfaware-engine missing slot '{pack.lobby_slot}'"
                    )
            except YamlParseError as exc:
                errors.append(f"{pname}/config.yml: YAML parse error: {exc}")

    if (ai_res_dir / "meta.json").is_file():
        try:
            meta = json.loads((ai_res_dir / "meta.json").read_text(encoding="utf-8"))
            sw = meta.get("switched") or {}
            if sw.get("portrait") is True:
                p_sub = ai_res_dir / "portrait"
                if not p_sub.is_dir() or not any(p_sub.iterdir()):
                    errors.append(f"{pname}/meta.json: switched.portrait=True but no portrait file")
        except Exception as exc:
            errors.append(f"{pname}/meta.json: parse error: {exc}")

    return ValidationReport(
        ok=not errors,
        extensions_checked=1,
        errors=tuple(errors),
        families={},
    )


def main(argv: list[str] | None = None) -> int:
    repo_root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(description="Build & validate Selfaware-AI UCP 3.0.8 series")
    parser.add_argument(
        "--out",
        "--output-dir",
        dest="output_dir",
        default=None,
        help=(
            "Output directory for modules/ and plugins/ "
            "(defaults to plugin/ucp-series for full series, or dist/custom-plugins for --single-plugin)"
        ),
    )
    parser.add_argument(
        "--single-plugin",
        default=None,
        help=(
            "Single-plugin build mode: package ONLY this strategy-author.v1 or ai-pack.v2 JSON "
            "into <output-dir>/plugins/<Name>-<Version>/ without overwriting the shipped series."
        ),
    )
    parser.add_argument(
        "--author",
        default=AUTHOR,
        help=f"Modder/author name written into definition.yml & meta.json (default: {AUTHOR}).",
    )
    parser.add_argument(
        "--version",
        default=SERIES_VERSION,
        help=f"Semantic version X.Y.Z for packaged custom plugin(s) (default: {SERIES_VERSION}).",
    )
    parser.add_argument(
        "--plugin-name",
        default=None,
        help="Optional explicit UCP3 plugin folder/extension name (used with --single-plugin).",
    )
    parser.add_argument(
        "--display-name",
        default=None,
        help="Optional display name (used with --single-plugin).",
    )
    parser.add_argument(
        "--slot",
        default=None,
        help="Optional SHC lobby slot override (used with --single-plugin).",
    )
    parser.add_argument(
        "--description",
        default=None,
        help="Optional character description for meta.json & lines.json (used with --single-plugin).",
    )
    parser.add_argument(
        "--title",
        dest="titles",
        action="append",
        default=None,
        help="Optional character title line (repeatable, up to 8; used with --single-plugin).",
    )
    parser.add_argument(
        "--taunt",
        dest="taunts",
        action="append",
        default=None,
        help="Optional character taunt line (repeatable, up to 4; used with --single-plugin).",
    )
    parser.add_argument(
        "--portrait",
        default=None,
        help="Optional path to a custom portrait asset copied into resources/ai/<Name>/portrait/.",
    )
    parser.add_argument(
        "--extra-pack",
        action="append",
        default=[],
        help="Optional custom strategy-author.v1 or ai-pack.v2 JSON path (append ':slot' to override lobby slot)",
    )
    parser.add_argument(
        "--competitive",
        action="store_true",
        help="Use identical competitive startTroops across all built personality plugins",
    )
    parser.add_argument("--validate", action="store_true", help="Run strict post-build validation")
    args = parser.parse_args(argv)

    if args.single_plugin:
        target_root = (
            Path(args.output_dir)
            if args.output_dir is not None
            else (repo_root / DEFAULT_CUSTOM_OUTPUT_DIR)
        )
        plugins_dir = target_root / "plugins"
        plug_dir, pack = build_custom_personality_plugin(
            plugins_dir,
            Path(args.single_plugin),
            plugin_name=args.plugin_name,
            display_name=args.display_name,
            lobby_slot=args.slot,
            author=args.author,
            version=args.version,
            competitive_equal_troops=bool(args.competitive),
            description=args.description,
            titles=args.titles,
            taunts=args.taunts,
            portrait_path=args.portrait,
        )
        print(
            f"Built single UCP 3.0.8 plugin '{plug_dir.name}' (pack={pack.id}, slot={pack.lobby_slot}, "
            f"author={args.author}, version={args.version}) into {plug_dir}"
        )
        if args.validate:
            report = validate_single_plugin(plug_dir)
            if not report.ok:
                for err in report.errors:
                    print(f"ERROR: {err}")
                return 1
            print(f"Validated single plugin '{plug_dir.name}' cleanly (0 errors).")
        return 0

    out_dir = (
        Path(args.output_dir)
        if args.output_dir is not None
        else (repo_root / "plugin" / "ucp-series")
    )
    extra_items: list[tuple[Path, str | None]] = []
    for raw_ep in args.extra_pack:
        if ":" in raw_ep and not Path(raw_ep).exists():
            p_part, slot_part = raw_ep.rsplit(":", 1)
            if len(p_part) > 1 and "/" not in slot_part and "\\" not in slot_part:
                extra_items.append((Path(p_part), slot_part.strip() or None))
            else:
                extra_items.append((Path(raw_ep), None))
        else:
            extra_items.append((Path(raw_ep), None))

    result = build_series(
        out_dir,
        extra_packs=tuple(extra_items),
        competitive_equal_troops=bool(args.competitive),
        author=args.author,
        version=args.version,
    )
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
