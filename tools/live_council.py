"""20-Setup Live Council & Evolutionary 16-Contender League Tool for Stronghold Crusader.

Provides deterministic multi-balance (Vanilla 1.41 + Ascension 1.2.0), multi-gold
(0 / 500 / 3,000 / 10,000), 27-map Tournament + Green Haven evaluation, an 8-Metric
Live Scorecard over ``eye.json`` snapshots, and an evolutionary 16-contender league
(keep top 8, drop bottom 8, mutate 2 children per survivor, clamped & validated
through Rust's ``PersonalityProfile`` competence floors via ``ai._native.decide_json``).

Safety guarantees:
- Strictly READ-ONLY with respect to Hillclimb balance configs (``ucp-config.yml``,
  ``ucp-config.gold-*.yml``, ``ascension_ai.json`` are NEVER modified).
- Clears ``befehl.json`` to ``{}`` before launching a live match (never freezes on Tick 0).
- Checks that ``vorn.txt`` is absent during unattended runs so the automated game window
  stays strictly in the background and never steals focus from the user.
- Terminates ONLY the exact child PID(s) spawned by this tool — never kills unrelated
  ``Stronghold Crusader.exe`` processes (such as ``LiveDemo``).
"""

from __future__ import annotations

import argparse
import copy
import datetime
import hashlib
import json
import math
import os
import random
import subprocess
import sys
import time
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

UCP_ROOT = REPO_ROOT.parent
HILLCLIMB_INSTANCES: dict[str, Path] = {
    "vanilla": UCP_ROOT / "Hillclimb-Vanilla",
    "ascension": UCP_ROOT / "Hillclimb-Ascension",
}
TOURNAMENT_MAPS_DIR = UCP_ROOT / "Ascension-AI-Tournament" / "resources" / "maps"
DEFAULT_COUNCIL_DIR = REPO_ROOT / "data" / "council"
DEFAULT_PERMIT_PATH = REPO_ROOT / "data" / "research" / "partie_freigabe.json"
BASELINE_SAMURAI_COMMIT = "b1d9e1dd"
BASELINE_SAMURAI_PROFILE = REPO_ROOT / "ai" / "samurai" / "ai.json"
CHAMPION_PROFILE_PATH = REPO_ROOT / "ai" / "personalities" / "champion" / "ai.json"
ASCENSION_RULES_PRESET_PATH = REPO_ROOT / "ai" / "corpus" / "presets" / "ascension_1_2_0.json"

BALANCES: tuple[str, ...] = ("vanilla", "ascension")
GOLD_TIERS: tuple[int, ...] = (0, 500, 3000, 10000)
BENCHMARK_MAP = "Green Haven.map"
TOURNAMENT_8P_MAP = "Green Haven retraced.map"
FAIR_AUSGLEICH_VALUE = 3  # noAdvantage center stop (100%/100% fair tax)
PROFILE_SCHEMA_VERSION = "ai-json.v2"

# Named timing constants (zero bare numeric waits/deadlines anywhere in code).
BOOT_LOG_TIMEOUT_S = 45.0
LOG_POLL_INTERVAL_S = 0.25
MENU_SETTLE_SHORT_S = 1.0
MENU_SETTLE_MEDIUM_S = 1.5
EYE_POLL_EARLY_S = 0.05
EYE_POLL_RUNNING_S = 0.15
PROCESS_TERMINATE_TIMEOUT_S = 5.0
AI_STOP_TIMEOUT_S = 15.0
DEFAULT_MAX_TICKS = 25000
DEFAULT_MATCH_TIMEOUT_S = 900.0
DEFAULT_LIVE_TEMPO = 180
START_TEMPO = 40

# Official 27-map AI Ascension Tournament pool (Appendix VI, sorted).
TOURNAMENT_MAPS_1V1: tuple[str, ...] = (
    "Ancient Terraces.map",
    "Beaten Heart.map",
    "Berg Alawia.map",
    "Conquest Deadly Ascent.map",
    "Conquest Dune.map",
    "Crimson Rivers.map",
    "Dusty River.map",
    "Fissure.map",
    "Guilty Modder.map",
    "Insel Kyklos.map",
    "Oasis Power.map",
    "Rumble.map",
    "Silence.map",
    "Trommelhügel.map",
    "Watcher's Eye.map",
)
TOURNAMENT_MAPS_2V2: tuple[str, ...] = (
    "Fading Riches.map",
    "Green Trench.map",
    "Hammer and Anvil.map",
    "Heimatland - Der Archipel.map",
    "Heimatland - Der Graben.map",
    "Heimatland - Die Klamm.map",
    "Mesopotamien.map",
    "Rocky Crenels.map",
    "Two Montains.map",
)
TOURNAMENT_MAPS_FFA: tuple[str, ...] = (
    "Desert Throne.map",
    "Green Haven retraced.map",
    "Mayhem.map",
)
TOURNAMENT_MAPS: tuple[str, ...] = tuple(
    sorted((*TOURNAMENT_MAPS_1V1, *TOURNAMENT_MAPS_2V2, *TOURNAMENT_MAPS_FFA))
)
TOURNAMENT_MAPS_4P_PLUS: tuple[str, ...] = tuple(
    sorted((*TOURNAMENT_MAPS_2V2, *TOURNAMENT_MAPS_FFA))
)

# Canonical 1-based Stronghold Crusader `currentAI` character IDs (1..16).
SHC_AI_IDS: dict[str, int] = {
    "rat": 1,
    "snake": 2,
    "pig": 3,
    "wolf": 4,
    "saladin": 5,
    "caliph": 6,
    "sultan": 7,
    "richard": 8,
    "frederick": 9,
    "phillip": 10,
    "wazir": 11,
    "emir": 12,
    "nizar": 13,
    "sheriff": 14,
    "marshal": 15,
    "abbot": 16,
    "samurai": 16,
    "samurai b1d9e1dd": 16,
}

# Exact OpenSHC unit/building/resource IDs verified in `crates/samurai-core/src/rules.rs`.
EYE_GOLD_GOODS_INDEX = 14  # RT_GOLD=15 -> 0-based index 14 in eye.lua goods[0..23]
EYE_WEAPON_GOODS_SLICE = slice(16, 24)  # RT_BOW=17 .. RT_IRONARMOR=24

UT_TUNNELER = 5
UT_E_ARCHER = 22
UT_E_XBOW = 23
UT_E_SPEAR = 24
UT_E_PIKE = 25
UT_E_MACE = 26
UT_E_SWORD = 27
UT_E_KNIGHT = 28
UT_E_ENGINEER = 30
UT_E_MONK = 37
UT_S_CATAPULT = 39
UT_S_TREBUCHET = 40
UT_S_MANGONEL = 41
UT_LORD = 55
UT_S_TOWER = 58
UT_S_BATTERINGRAM = 59
UT_S_SHIELD = 60
UT_S_BALLISTA = 61
UT_A_ARCHER = 70
UT_A_SLAVE = 71
UT_A_SLINGER = 72
UT_A_ASSASSIN = 73
UT_A_HARCHER = 74
UT_A_SWORDSMAN = 75
UT_A_FIRETHROWER = 76
UT_S_FBALLISTA = 77

EURO_BARRACKS_UNIT_IDS: frozenset[int] = frozenset(
    {
        UT_E_ARCHER,
        UT_E_XBOW,
        UT_E_SPEAR,
        UT_E_PIKE,
        UT_E_MACE,
        UT_E_SWORD,
        UT_E_KNIGHT,
    }
)
RANGED_GARRISON_UNIT_IDS: frozenset[int] = frozenset({UT_E_ARCHER, UT_E_XBOW, UT_A_ARCHER})
COMBAT_UNIT_IDS: frozenset[int] = frozenset(
    {
        UT_TUNNELER,
        UT_E_ARCHER,
        UT_E_XBOW,
        UT_E_SPEAR,
        UT_E_PIKE,
        UT_E_MACE,
        UT_E_SWORD,
        UT_E_KNIGHT,
        UT_E_MONK,
        UT_S_CATAPULT,
        UT_S_TREBUCHET,
        UT_S_MANGONEL,
        UT_S_TOWER,
        UT_S_BATTERINGRAM,
        UT_S_SHIELD,
        UT_S_BALLISTA,
        UT_A_ARCHER,
        UT_A_SLAVE,
        UT_A_SLINGER,
        UT_A_ASSASSIN,
        UT_A_HARCHER,
        UT_A_SWORDSMAN,
        UT_A_FIRETHROWER,
        UT_S_FBALLISTA,
    }
)

BT_BARRACKS = 9
BT_ARMORY = 11
BT_FLETCHER = 12
BT_BLACKSMITH = 13
BT_POLETURNER = 14
BT_ARMOURER = 15
BT_TANNER = 16
BT_ENGINEERSGUILD = 24
BT_MANORHOUSE = 40
BT_STONEKEEP = 41
BT_STRONGHOLD = 42
BT_GATEHOUSELARGE = 45
BT_GATEHOUSESMALL = 46
BT_DRAWBRIDGE = 49
BT_FIREBALLISTA = 54
BT_KILLINGPIT = 67
BT_PITCHDITCH = 68
BT_TOWER1 = 74
BT_TOWER2 = 75
BT_TOWER3 = 76
BT_TOWER4 = 77
BT_TOWER5 = 78
BT_CATAPULT = 80
BT_TREBUCHET = 81
BT_BATTERINGRAM = 82
BT_SIEGETOWER = 83
BT_SHIELD = 84
BT_MANGONEL = 86
BT_BALLISTA = 87

WEAPON_WORKSHOP_BT_IDS: frozenset[int] = frozenset(
    {BT_FLETCHER, BT_BLACKSMITH, BT_POLETURNER, BT_ARMOURER, BT_TANNER}
)
TOWER_BT_IDS: frozenset[int] = frozenset({BT_TOWER1, BT_TOWER2, BT_TOWER3, BT_TOWER4, BT_TOWER5})
HEAVY_TOWER_BT_IDS: frozenset[int] = frozenset({BT_TOWER4, BT_TOWER5})
GATEHOUSE_BT_IDS: frozenset[int] = frozenset({BT_GATEHOUSELARGE, BT_GATEHOUSESMALL})
KEEP_BT_IDS: frozenset[int] = frozenset({BT_MANORHOUSE, BT_STONEKEEP, BT_STRONGHOLD})

# Required bridge commands in `ucp/villagestudio/logik.lua` for unattended matches.
REQUIRED_LOGIK_MARKERS: tuple[str, ...] = (
    "cmd.startGold",
    "cmd.eigenesGefecht",
    "cmd.ausgleich",
    "cmd.saat",
    "cmd.tempo",
    "cmd.menue",
)

# Exact Rust `PersonalityProfile` competence floors & ceilings (`crates/samurai-core/src/profile.rs`).
ROLE_AFFINITY_KEYS: tuple[str, ...] = (
    "stealth_strike",
    "fire_raider",
    "mobile_skirmish",
    "ranged_dps",
    "heavy_melee",
    "siege_breach",
)
CORE_ROLE_KEYS: frozenset[str] = frozenset({"ranged_dps", "siege_breach"})

FLOAT_KNOB_BOUNDS: dict[str, tuple[float, float]] = {
    "tower_investment_bias": (0.35, 3.0),
    "moat_roi_multiplier": (0.25, 3.0),
    "granary_ring_priority": (0.30, 3.0),
    "weapon_prod_vs_merc_bias": (0.20, 4.0),
    "payback_max_months": (3.0, 24.0),
    "risk_quantile": (0.15, 0.95),
    "counter_adaptation_weight": (0.35, 2.5),
    "defence_chest_coverage": (0.25, 2.0),
}
INT_KNOB_BOUNDS: dict[str, tuple[int, int]] = {
    "enclose_perimeter_max_tiles": (40, 260),
    "fear_factor_eco_target": (-5, 2),
    "fear_factor_combat_target": (0, 5),
}
ROLE_AFFINITY_BOUNDS: dict[str, tuple[float, float]] = {
    key: (0.35 if key in CORE_ROLE_KEYS else 0.20, 3.0) for key in ROLE_AFFINITY_KEYS
}
PRIMARY_STRATEGIES: tuple[str, ...] = (
    "eco.growth_first",
    "fortress.siege_push",
    "mil.raid_race",
    "mil.turtle_then_strike",
    "balanced.combined_arms",
)
MIN_MUTATION_DISTANCE = 0.04

SCORECARD_WEIGHTS: dict[str, float] = {
    "win_survival": 0.30,
    "peak_army": 0.12,
    "euro_barracks_troops": 0.10,
    "weapon_workshops": 0.10,
    "towers_and_emplacements": 0.12,
    "field_siege_engines": 0.10,
    "idle_gold_discipline": 0.08,
    "wall_moat_integrity": 0.08,
}

# Setup difficulty rating used as opponent anchor for Elo computation.
FORMAT_OPPONENT_ELO: dict[str, float] = {
    "1v1": 1500.0,
    "1v2": 1600.0,
    "1v3": 1700.0,
    "1v4": 1800.0,
    "2v2": 1550.0,
    "3v3": 1575.0,
    "4v4": 1600.0,
}

# ---------------------------------------------------------------------------
# 1. 20-Setup Live Council Definition
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class CouncilSetup:
    """Single deterministic live test council matchup."""

    setup_id: int
    slug: str
    match_format: str
    balance: str
    start_gold: int
    map_name: str
    use_tournament_rotation: bool
    contender_seats: tuple[int, ...]
    opponents: tuple[str, ...]
    contender_corners: tuple[int, ...]
    opponent_corners: tuple[int, ...]
    crown_benchmark: bool = False
    opponent_kind: str = "classic_ai"
    description: str = ""

    @property
    def total_players(self) -> int:
        return len(self.contender_seats) + len(self.opponents)

    @property
    def opponent_seats(self) -> tuple[int, ...]:
        start = len(self.contender_seats) + 1
        return tuple(range(start, start + len(self.opponents)))

    @property
    def opponent_ai_ids(self) -> tuple[int, ...]:
        return tuple(resolve_ai_id(name) for name in self.opponents)


def resolve_ai_id(lord_name: str) -> int:
    """Resolve a classic SHC lord name or SamurAI baseline name to its 1..16 AI ID."""
    key = lord_name.strip().lower()
    if key in SHC_AI_IDS:
        return SHC_AI_IDS[key]
    raise ValueError(f"Unknown Stronghold Crusader lord/AI name: {lord_name!r}")


COUNCIL_SETUPS: tuple[CouncilSetup, ...] = (
    # --- 1v1 Matchups (Setups 1..5 across 0 / 500 / 3,000 / 10,000g) ---
    CouncilSetup(
        setup_id=1,
        slug="1v1_wolf_3k_vanilla",
        match_format="1v1",
        balance="vanilla",
        start_gold=3000,
        map_name=BENCHMARK_MAP,
        use_tournament_rotation=False,
        contender_seats=(1,),
        opponents=("Wolf",),
        contender_corners=(1,),
        opponent_corners=(5,),
        description="1v1 vs Wolf (3,000g, Green Haven, Vanilla)",
    ),
    CouncilSetup(
        setup_id=2,
        slug="1v1_saladin_500_ascension",
        match_format="1v1",
        balance="ascension",
        start_gold=500,
        map_name="Beaten Heart.map",
        use_tournament_rotation=True,
        contender_seats=(1,),
        opponents=("Saladin",),
        contender_corners=(1,),
        opponent_corners=(2,),
        description="1v1 vs Saladin (500g, Tournament map, Ascension)",
    ),
    CouncilSetup(
        setup_id=3,
        slug="1v1_richard_0_vanilla",
        match_format="1v1",
        balance="vanilla",
        start_gold=0,
        map_name="Ancient Terraces.map",
        use_tournament_rotation=True,
        contender_seats=(1,),
        opponents=("Richard",),
        contender_corners=(1,),
        opponent_corners=(2,),
        description="1v1 vs Richard (0g, Tournament map, Vanilla)",
    ),
    CouncilSetup(
        setup_id=4,
        slug="1v1_caliph_3k_ascension",
        match_format="1v1",
        balance="ascension",
        start_gold=3000,
        map_name="Oasis Power.map",
        use_tournament_rotation=True,
        contender_seats=(1,),
        opponents=("Caliph",),
        contender_corners=(1,),
        opponent_corners=(2,),
        description="1v1 vs Caliph (3,000g, Tournament map, Ascension)",
    ),
    CouncilSetup(
        setup_id=5,
        slug="1v1_samurai_b1d9e1dd_10k_vanilla",
        match_format="1v1",
        balance="vanilla",
        start_gold=10000,
        map_name=BENCHMARK_MAP,
        use_tournament_rotation=False,
        contender_seats=(1,),
        opponents=("SamurAI b1d9e1dd",),
        contender_corners=(1,),
        opponent_corners=(5,),
        opponent_kind="samurai_baseline",
        description="1v1 vs SamurAI b1d9e1dd (10,000g, Green Haven, Vanilla)",
    ),
    # --- 1v2 Outnumbered (Setups 6..8) ---
    CouncilSetup(
        setup_id=6,
        slug="1v2_wolf_saladin_3k_vanilla",
        match_format="1v2",
        balance="vanilla",
        start_gold=3000,
        map_name=BENCHMARK_MAP,
        use_tournament_rotation=False,
        contender_seats=(1,),
        opponents=("Wolf", "Saladin"),
        contender_corners=(1,),
        opponent_corners=(4, 5),
        description="1v2 vs Wolf + Saladin (3,000g, Green Haven, Vanilla)",
    ),
    CouncilSetup(
        setup_id=7,
        slug="1v2_2x_wolf_10k_ascension",
        match_format="1v2",
        balance="ascension",
        start_gold=10000,
        map_name="Hammer and Anvil.map",
        use_tournament_rotation=True,
        contender_seats=(1,),
        opponents=("Wolf", "Wolf"),
        contender_corners=(1,),
        opponent_corners=(2, 3),
        description="1v2 vs 2x Wolf (10,000g, Tournament map, Ascension)",
    ),
    CouncilSetup(
        setup_id=8,
        slug="1v2_richard_caliph_500_vanilla",
        match_format="1v2",
        balance="vanilla",
        start_gold=500,
        map_name="Rocky Crenels.map",
        use_tournament_rotation=True,
        contender_seats=(1,),
        opponents=("Richard", "Caliph"),
        contender_corners=(1,),
        opponent_corners=(2, 3),
        description="1v2 vs Richard + Caliph (500g, Tournament map, Vanilla)",
    ),
    # --- 1v3 Outnumbered (Setups 9..12 — including Crown 3x Wolf 10k Benchmarks) ---
    CouncilSetup(
        setup_id=9,
        slug="1v3_3x_wolf_10k_vanilla_crown",
        match_format="1v3",
        balance="vanilla",
        start_gold=10000,
        map_name=BENCHMARK_MAP,
        use_tournament_rotation=False,
        contender_seats=(1,),
        opponents=("Wolf", "Wolf", "Wolf"),
        contender_corners=(1,),
        opponent_corners=(4, 5, 6),
        crown_benchmark=True,
        description="1v3 vs 3x Wolf (10,000g, Green Haven, Vanilla) [CROWN VANILLA]",
    ),
    CouncilSetup(
        setup_id=10,
        slug="1v3_3x_wolf_10k_ascension_crown",
        match_format="1v3",
        balance="ascension",
        start_gold=10000,
        map_name=BENCHMARK_MAP,
        use_tournament_rotation=False,
        contender_seats=(1,),
        opponents=("Wolf", "Wolf", "Wolf"),
        contender_corners=(1,),
        opponent_corners=(4, 5, 6),
        crown_benchmark=True,
        description="1v3 vs 3x Wolf (10,000g, Green Haven, Ascension) [CROWN ASCENSION]",
    ),
    CouncilSetup(
        setup_id=11,
        slug="1v3_wolf_saladin_richard_3k_vanilla",
        match_format="1v3",
        balance="vanilla",
        start_gold=3000,
        map_name="Desert Throne.map",
        use_tournament_rotation=True,
        contender_seats=(1,),
        opponents=("Wolf", "Saladin", "Richard"),
        contender_corners=(1,),
        opponent_corners=(2, 3, 4),
        description="1v3 vs Wolf + Saladin + Richard (3,000g, Tournament map, Vanilla)",
    ),
    CouncilSetup(
        setup_id=12,
        slug="1v3_wolf_caliph_sultan_10k_ascension",
        match_format="1v3",
        balance="ascension",
        start_gold=10000,
        map_name="Mayhem.map",
        use_tournament_rotation=True,
        contender_seats=(1,),
        opponents=("Wolf", "Caliph", "Sultan"),
        contender_corners=(1,),
        opponent_corners=(2, 3, 4),
        description="1v3 vs Wolf + Caliph + Sultan (10,000g, Tournament map, Ascension)",
    ),
    # --- 1v4 Extreme Outnumbered (Setups 13..14) ---
    CouncilSetup(
        setup_id=13,
        slug="1v4_wolf_saladin_richard_caliph_10k_vanilla",
        match_format="1v4",
        balance="vanilla",
        start_gold=10000,
        map_name=BENCHMARK_MAP,
        use_tournament_rotation=False,
        contender_seats=(1,),
        opponents=("Wolf", "Saladin", "Richard", "Caliph"),
        contender_corners=(1,),
        opponent_corners=(4, 5, 6, 7),
        description="1v4 vs Wolf + Saladin + Richard + Caliph (10,000g, Green Haven, Vanilla)",
    ),
    CouncilSetup(
        setup_id=14,
        slug="1v4_pig_snake_rat_sultan_3k_ascension",
        match_format="1v4",
        balance="ascension",
        start_gold=3000,
        map_name=BENCHMARK_MAP,
        use_tournament_rotation=False,
        contender_seats=(1,),
        opponents=("Pig", "Snake", "Rat", "Sultan"),
        contender_corners=(1,),
        opponent_corners=(4, 5, 6, 7),
        description="1v4 vs Pig + Snake + Rat + Sultan (3,000g, Green Haven, Ascension)",
    ),
    # --- Allied-Side vs Opposite-Side Team Matchups (Setups 15..20) ---
    CouncilSetup(
        setup_id=15,
        slug="2v2_allies_vs_wolf_saladin_3k_vanilla",
        match_format="2v2",
        balance="vanilla",
        start_gold=3000,
        map_name=BENCHMARK_MAP,
        use_tournament_rotation=False,
        contender_seats=(1, 2),
        opponents=("Wolf", "Saladin"),
        contender_corners=(1, 2),
        opponent_corners=(5, 6),
        description="2v2 (2 Contenders T1 vs Wolf + Saladin T2, 3,000g, Green Haven, Vanilla)",
    ),
    CouncilSetup(
        setup_id=16,
        slug="2v2_allies_vs_richard_caliph_10k_ascension",
        match_format="2v2",
        balance="ascension",
        start_gold=10000,
        map_name=BENCHMARK_MAP,
        use_tournament_rotation=False,
        contender_seats=(1, 2),
        opponents=("Richard", "Caliph"),
        contender_corners=(1, 2),
        opponent_corners=(5, 6),
        description="2v2 (2 Contenders T1 vs Richard + Caliph T2, 10,000g, Green Haven, Ascension)",
    ),
    CouncilSetup(
        setup_id=17,
        slug="3v3_allies_vs_wolf_saladin_richard_3k_vanilla",
        match_format="3v3",
        balance="vanilla",
        start_gold=3000,
        map_name=BENCHMARK_MAP,
        use_tournament_rotation=False,
        contender_seats=(1, 2, 3),
        opponents=("Wolf", "Saladin", "Richard"),
        contender_corners=(1, 2, 3),
        opponent_corners=(5, 6, 7),
        description=(
            "3v3 (3 Contenders T1 vs Wolf + Saladin + Richard T2, 3,000g, Green Haven, Vanilla)"
        ),
    ),
    CouncilSetup(
        setup_id=18,
        slug="3v3_allies_vs_2x_wolf_caliph_10k_ascension",
        match_format="3v3",
        balance="ascension",
        start_gold=10000,
        map_name=TOURNAMENT_8P_MAP,
        use_tournament_rotation=True,
        contender_seats=(1, 2, 3),
        opponents=("Wolf", "Wolf", "Caliph"),
        contender_corners=(1, 2, 3),
        opponent_corners=(5, 6, 7),
        description=(
            "3v3 (3 Contenders T1 vs 2x Wolf + Caliph T2, 10,000g, Tournament map, Ascension)"
        ),
    ),
    CouncilSetup(
        setup_id=19,
        slug="4v4_allies_vs_wolf_saladin_richard_caliph_10k_vanilla",
        match_format="4v4",
        balance="vanilla",
        start_gold=10000,
        map_name=BENCHMARK_MAP,
        use_tournament_rotation=False,
        contender_seats=(1, 2, 3, 4),
        opponents=("Wolf", "Saladin", "Richard", "Caliph"),
        contender_corners=(1, 2, 3, 4),
        opponent_corners=(5, 6, 7, 8),
        description=(
            "4v4 (4 Contenders T1 vs Wolf + Saladin + Richard + Caliph T2, "
            "10,000g, Green Haven, Vanilla)"
        ),
    ),
    CouncilSetup(
        setup_id=20,
        slug="4v4_allies_vs_wolf_saladin_richard_sultan_500_ascension",
        match_format="4v4",
        balance="ascension",
        start_gold=500,
        map_name=BENCHMARK_MAP,
        use_tournament_rotation=False,
        contender_seats=(1, 2, 3, 4),
        opponents=("Wolf", "Saladin", "Richard", "Sultan"),
        contender_corners=(1, 2, 3, 4),
        opponent_corners=(5, 6, 7, 8),
        description=(
            "4v4 (4 Contenders T1 vs Wolf + Saladin + Richard + Sultan T2, "
            "500g, Green Haven, Ascension)"
        ),
    ),
)

_SETUPS_BY_ID: dict[int, CouncilSetup] = {s.setup_id: s for s in COUNCIL_SETUPS}


def get_setup(setup_id: int) -> CouncilSetup:
    """Return the exact `CouncilSetup` for ID `1..20`."""
    if setup_id not in _SETUPS_BY_ID:
        raise ValueError(
            f"Unknown council setup_id {setup_id!r}; expected 1..{len(COUNCIL_SETUPS)}"
        )
    return _SETUPS_BY_ID[setup_id]


def rotate_tournament_map(setup: CouncilSetup, round_index: int = 0) -> str:
    """Resolve the map for `setup` at `round_index`, rotating cleanly over Tournament maps.

    Round 0 always returns the canonical `setup.map_name`. Subsequent rounds rotate
    deterministically across the capacity-compatible Tournament pool (all 27 maps for 1v1,
    the 12 4p+ maps for 1v2/1v3, and `Green Haven retraced.map` for 6p+ tournament setups).
    """
    if not setup.use_tournament_rotation or round_index <= 0:
        return setup.map_name
    if setup.total_players <= 2:
        pool = TOURNAMENT_MAPS
    elif setup.total_players <= 4:
        pool = TOURNAMENT_MAPS_4P_PLUS
    else:
        return TOURNAMENT_8P_MAP
    base_idx = pool.index(setup.map_name) if setup.map_name in pool else (setup.setup_id - 1)
    return pool[(base_idx + round_index) % len(pool)]


def verify_council_maps(
    setups: Sequence[CouncilSetup] = COUNCIL_SETUPS,
    instances: Mapping[str, Path] = HILLCLIMB_INSTANCES,
) -> dict[str, Any]:
    """Verify every council map + all 27 Tournament maps exist in both Hillclimb map folders."""
    required = sorted({BENCHMARK_MAP, *TOURNAMENT_MAPS, *(s.map_name for s in setups)})
    missing_by_balance: dict[str, list[str]] = {}
    for balance, inst_dir in instances.items():
        maps_dir = Path(inst_dir) / "maps"
        missing = [name for name in required if not (maps_dir / name).is_file()]
        missing_by_balance[balance] = missing
    all_ok = all(not missing for missing in missing_by_balance.values())
    return {
        "ok": all_ok,
        "checked_maps": len(required),
        "tournament_pool_size": len(TOURNAMENT_MAPS),
        "missing_by_balance": missing_by_balance,
    }


# ---------------------------------------------------------------------------
# 2. Declarative `ai.json` v2 Schema & Rust Competence-Floor Validation
# ---------------------------------------------------------------------------

CHAMPION_PROFILE: dict[str, Any] = {
    "schema_version": PROFILE_SCHEMA_VERSION,
    "id": "champion",
    "name": "Champion",
    "generation": 0,
    "parent_id": None,
    "lineage": ["champion"],
    "tower_investment_bias": 1.15,
    "moat_roi_multiplier": 1.10,
    "granary_ring_priority": 1.10,
    "enclose_perimeter_max_tiles": 135,
    "weapon_prod_vs_merc_bias": 1.20,
    "retool_fletchers": True,
    "payback_max_months": 12.0,
    "risk_quantile": 0.55,
    "counter_adaptation_weight": 1.15,
    "defence_chest_coverage": 0.85,
    "fear_factor_eco_target": -5,
    "fear_factor_combat_target": 5,
    "role_affinity": {
        "stealth_strike": 1.00,
        "fire_raider": 0.90,
        "mobile_skirmish": 1.05,
        "ranged_dps": 1.30,
        "heavy_melee": 1.20,
        "siege_breach": 1.20,
    },
    "primary_strategy": "eco.growth_first",
    "abilities": "all",
    "fairness": [f"F{i}" for i in range(1, 13)],
}

# 15 diverse sibling archetypes around `champion` to form the 16-contender Generation 0 roster.
_GEN0_ARCHETYPES: tuple[tuple[str, str, dict[str, Any]], ...] = (
    ("champion", "Champion", {}),
    (
        "iron_bastion",
        "Iron Bastion",
        {
            "tower_investment_bias": 2.10,
            "moat_roi_multiplier": 1.75,
            "granary_ring_priority": 1.45,
            "enclose_perimeter_max_tiles": 175,
            "weapon_prod_vs_merc_bias": 1.65,
            "defence_chest_coverage": 1.25,
            "risk_quantile": 0.68,
            "role_affinity": {
                "stealth_strike": 0.55,
                "fire_raider": 0.45,
                "mobile_skirmish": 0.70,
                "ranged_dps": 1.75,
                "heavy_melee": 1.45,
                "siege_breach": 1.35,
            },
            "primary_strategy": "fortress.siege_push",
        },
    ),
    (
        "siege_breaker",
        "Siege Breaker",
        {
            "tower_investment_bias": 1.05,
            "moat_roi_multiplier": 0.85,
            "enclose_perimeter_max_tiles": 125,
            "weapon_prod_vs_merc_bias": 1.40,
            "payback_max_months": 10.5,
            "risk_quantile": 0.52,
            "counter_adaptation_weight": 1.25,
            "role_affinity": {
                "stealth_strike": 0.65,
                "fire_raider": 0.75,
                "mobile_skirmish": 0.90,
                "ranged_dps": 1.35,
                "heavy_melee": 1.50,
                "siege_breach": 2.25,
            },
            "primary_strategy": "fortress.siege_push",
        },
    ),
    (
        "euro_smithy",
        "Euro Smithy",
        {
            "tower_investment_bias": 1.35,
            "weapon_prod_vs_merc_bias": 2.85,
            "retool_fletchers": True,
            "payback_max_months": 16.0,
            "defence_chest_coverage": 0.95,
            "role_affinity": {
                "stealth_strike": 0.45,
                "fire_raider": 0.40,
                "mobile_skirmish": 0.65,
                "ranged_dps": 1.85,
                "heavy_melee": 1.95,
                "siege_breach": 1.30,
            },
            "primary_strategy": "eco.growth_first",
        },
    ),
    (
        "desert_storm",
        "Desert Storm",
        {
            "tower_investment_bias": 0.75,
            "moat_roi_multiplier": 0.65,
            "enclose_perimeter_max_tiles": 100,
            "weapon_prod_vs_merc_bias": 0.55,
            "payback_max_months": 7.5,
            "risk_quantile": 0.36,
            "counter_adaptation_weight": 1.30,
            "role_affinity": {
                "stealth_strike": 1.30,
                "fire_raider": 1.45,
                "mobile_skirmish": 2.20,
                "ranged_dps": 1.45,
                "heavy_melee": 0.85,
                "siege_breach": 0.95,
            },
            "primary_strategy": "mil.raid_race",
        },
    ),
    (
        "shadow_blade",
        "Shadow Blade",
        {
            "tower_investment_bias": 0.85,
            "moat_roi_multiplier": 0.95,
            "enclose_perimeter_max_tiles": 110,
            "weapon_prod_vs_merc_bias": 0.70,
            "payback_max_months": 8.0,
            "risk_quantile": 0.38,
            "counter_adaptation_weight": 1.45,
            "role_affinity": {
                "stealth_strike": 2.35,
                "fire_raider": 1.15,
                "mobile_skirmish": 1.40,
                "ranged_dps": 1.20,
                "heavy_melee": 0.95,
                "siege_breach": 1.10,
            },
            "primary_strategy": "mil.raid_race",
        },
    ),
    (
        "fire_vanguard",
        "Fire Vanguard",
        {
            "tower_investment_bias": 0.80,
            "moat_roi_multiplier": 0.70,
            "granary_ring_priority": 1.30,
            "weapon_prod_vs_merc_bias": 0.65,
            "payback_max_months": 7.0,
            "risk_quantile": 0.32,
            "defence_chest_coverage": 0.65,
            "role_affinity": {
                "stealth_strike": 1.25,
                "fire_raider": 2.30,
                "mobile_skirmish": 1.50,
                "ranged_dps": 1.15,
                "heavy_melee": 0.90,
                "siege_breach": 1.25,
            },
            "primary_strategy": "mil.raid_race",
        },
    ),
    (
        "eco_titan",
        "Eco Titan",
        {
            "tower_investment_bias": 1.45,
            "moat_roi_multiplier": 1.30,
            "granary_ring_priority": 1.80,
            "enclose_perimeter_max_tiles": 190,
            "weapon_prod_vs_merc_bias": 2.35,
            "payback_max_months": 19.5,
            "risk_quantile": 0.72,
            "defence_chest_coverage": 1.15,
            "role_affinity": {
                "stealth_strike": 0.55,
                "fire_raider": 0.50,
                "mobile_skirmish": 0.85,
                "ranged_dps": 1.60,
                "heavy_melee": 1.75,
                "siege_breach": 1.55,
            },
            "primary_strategy": "eco.growth_first",
        },
    ),
    (
        "steel_phalanx",
        "Steel Phalanx",
        {
            "tower_investment_bias": 1.30,
            "moat_roi_multiplier": 1.25,
            "enclose_perimeter_max_tiles": 115,
            "weapon_prod_vs_merc_bias": 1.95,
            "payback_max_months": 13.0,
            "risk_quantile": 0.60,
            "defence_chest_coverage": 1.35,
            "role_affinity": {
                "stealth_strike": 0.50,
                "fire_raider": 0.45,
                "mobile_skirmish": 0.75,
                "ranged_dps": 1.30,
                "heavy_melee": 2.30,
                "siege_breach": 1.40,
            },
            "primary_strategy": "mil.turtle_then_strike",
        },
    ),
    (
        "watchtower_queen",
        "Watchtower Queen",
        {
            "tower_investment_bias": 2.55,
            "moat_roi_multiplier": 1.50,
            "granary_ring_priority": 1.35,
            "enclose_perimeter_max_tiles": 165,
            "weapon_prod_vs_merc_bias": 1.55,
            "risk_quantile": 0.70,
            "defence_chest_coverage": 1.40,
            "role_affinity": {
                "stealth_strike": 0.60,
                "fire_raider": 0.50,
                "mobile_skirmish": 0.90,
                "ranged_dps": 2.25,
                "heavy_melee": 1.15,
                "siege_breach": 1.45,
            },
            "primary_strategy": "mil.turtle_then_strike",
        },
    ),
    (
        "moat_warden",
        "Moat Warden",
        {
            "tower_investment_bias": 1.80,
            "moat_roi_multiplier": 2.45,
            "granary_ring_priority": 1.90,
            "enclose_perimeter_max_tiles": 150,
            "weapon_prod_vs_merc_bias": 1.35,
            "counter_adaptation_weight": 1.55,
            "defence_chest_coverage": 1.30,
            "role_affinity": {
                "stealth_strike": 0.65,
                "fire_raider": 0.60,
                "mobile_skirmish": 0.85,
                "ranged_dps": 1.65,
                "heavy_melee": 1.35,
                "siege_breach": 1.25,
            },
            "primary_strategy": "mil.turtle_then_strike",
        },
    ),
    (
        "adaptive_sage",
        "Adaptive Sage",
        {
            "tower_investment_bias": 1.40,
            "moat_roi_multiplier": 1.20,
            "granary_ring_priority": 1.25,
            "enclose_perimeter_max_tiles": 145,
            "weapon_prod_vs_merc_bias": 1.30,
            "payback_max_months": 12.5,
            "risk_quantile": 0.56,
            "counter_adaptation_weight": 2.25,
            "defence_chest_coverage": 1.05,
            "role_affinity": {
                "stealth_strike": 1.15,
                "fire_raider": 1.05,
                "mobile_skirmish": 1.25,
                "ranged_dps": 1.50,
                "heavy_melee": 1.40,
                "siege_breach": 1.45,
            },
            "primary_strategy": "balanced.combined_arms",
        },
    ),
    (
        "blitz_raider",
        "Blitz Raider",
        {
            "tower_investment_bias": 0.65,
            "moat_roi_multiplier": 0.55,
            "granary_ring_priority": 0.90,
            "enclose_perimeter_max_tiles": 85,
            "weapon_prod_vs_merc_bias": 0.45,
            "retool_fletchers": False,
            "payback_max_months": 5.5,
            "risk_quantile": 0.25,
            "counter_adaptation_weight": 1.10,
            "defence_chest_coverage": 0.55,
            "role_affinity": {
                "stealth_strike": 1.75,
                "fire_raider": 1.85,
                "mobile_skirmish": 1.95,
                "ranged_dps": 1.10,
                "heavy_melee": 1.05,
                "siege_breach": 1.05,
            },
            "primary_strategy": "mil.raid_race",
        },
    ),
    (
        "crusader_lord",
        "Crusader Lord",
        {
            "tower_investment_bias": 1.50,
            "moat_roi_multiplier": 1.15,
            "enclose_perimeter_max_tiles": 160,
            "weapon_prod_vs_merc_bias": 2.15,
            "retool_fletchers": True,
            "payback_max_months": 14.0,
            "risk_quantile": 0.58,
            "counter_adaptation_weight": 1.35,
            "defence_chest_coverage": 1.00,
            "role_affinity": {
                "stealth_strike": 0.50,
                "fire_raider": 0.45,
                "mobile_skirmish": 1.30,
                "ranged_dps": 1.55,
                "heavy_melee": 2.10,
                "siege_breach": 1.75,
            },
            "primary_strategy": "fortress.siege_push",
        },
    ),
    (
        "fletcher_baron",
        "Fletcher Baron",
        {
            "tower_investment_bias": 1.70,
            "moat_roi_multiplier": 1.05,
            "granary_ring_priority": 1.20,
            "enclose_perimeter_max_tiles": 140,
            "weapon_prod_vs_merc_bias": 2.60,
            "retool_fletchers": True,
            "payback_max_months": 15.0,
            "risk_quantile": 0.62,
            "role_affinity": {
                "stealth_strike": 0.55,
                "fire_raider": 0.55,
                "mobile_skirmish": 1.00,
                "ranged_dps": 2.40,
                "heavy_melee": 1.10,
                "siege_breach": 1.35,
            },
            "primary_strategy": "eco.growth_first",
        },
    ),
    (
        "allied_marshal",
        "Allied Marshal",
        {
            "tower_investment_bias": 1.55,
            "moat_roi_multiplier": 1.35,
            "granary_ring_priority": 1.40,
            "enclose_perimeter_max_tiles": 155,
            "weapon_prod_vs_merc_bias": 1.50,
            "payback_max_months": 13.5,
            "risk_quantile": 0.50,
            "counter_adaptation_weight": 1.65,
            "defence_chest_coverage": 1.45,
            "role_affinity": {
                "stealth_strike": 0.90,
                "fire_raider": 0.85,
                "mobile_skirmish": 1.35,
                "ranged_dps": 1.65,
                "heavy_melee": 1.55,
                "siege_breach": 1.65,
            },
            "primary_strategy": "balanced.combined_arms",
        },
    ),
)


def clamp_profile_knobs(raw_profile: Mapping[str, Any]) -> tuple[dict[str, Any], list[str]]:
    """Clamp every `ai.json` v2 knob to Rust `PersonalityProfile` competence bounds."""
    prof = copy.deepcopy(CHAMPION_PROFILE)
    section = raw_profile.get("personality") or raw_profile.get("profile")
    merged: dict[str, Any] = dict(raw_profile)
    if isinstance(section, Mapping):
        merged.update(section)

    notes: list[str] = []
    prof_id = str(merged.get("id") or merged.get("name") or "contender").strip()
    if not prof_id:
        prof_id = "contender"
        notes.append("id defaulted to contender")
    prof["id"] = prof_id
    prof["name"] = str(merged.get("name") or prof_id).strip() or prof_id
    prof["schema_version"] = PROFILE_SCHEMA_VERSION
    if "generation" in merged:
        prof["generation"] = int(merged["generation"])
    if "parent_id" in merged:
        prof["parent_id"] = merged["parent_id"]
    if "lineage" in merged and isinstance(merged["lineage"], list):
        prof["lineage"] = [str(x) for x in merged["lineage"]]
    else:
        prof["lineage"] = [prof_id]

    for key, (lo, hi) in FLOAT_KNOB_BOUNDS.items():
        val = merged.get(key, prof[key])
        try:
            fval = float(val)
        except (TypeError, ValueError):
            fval = float(prof[key])
            notes.append(f"{key} invalid -> {fval}")
        if not math.isfinite(fval):
            fval = float(prof[key])
            notes.append(f"{key} non-finite -> {fval}")
        clamped = round(max(lo, min(hi, fval)), 4)
        if abs(clamped - fval) > 1e-9:
            notes.append(f"{key} clamped {fval} -> {clamped}")
        prof[key] = clamped

    for key, (lo, hi) in INT_KNOB_BOUNDS.items():
        val = merged.get(key, prof[key])
        try:
            ival = int(round(float(val)))
        except (TypeError, ValueError):
            ival = int(prof[key])
            notes.append(f"{key} invalid -> {ival}")
        clamped_i = max(lo, min(hi, ival))
        if clamped_i != ival:
            notes.append(f"{key} clamped {ival} -> {clamped_i}")
        prof[key] = clamped_i

    prof["retool_fletchers"] = bool(merged.get("retool_fletchers", prof["retool_fletchers"]))

    raw_strategy = str(merged.get("primary_strategy") or prof["primary_strategy"]).strip()
    prof["primary_strategy"] = raw_strategy or "eco.growth_first"

    raw_ra = merged.get("role_affinity")
    ra_out: dict[str, float] = dict(prof["role_affinity"])
    if isinstance(raw_ra, Mapping):
        for rkey in ROLE_AFFINITY_KEYS:
            if rkey in raw_ra:
                ra_out[rkey] = raw_ra[rkey]
    elif isinstance(raw_ra, (list, tuple)):
        for idx, rkey in enumerate(ROLE_AFFINITY_KEYS):
            if idx < len(raw_ra):
                ra_out[rkey] = raw_ra[idx]

    for rkey, (lo, hi) in ROLE_AFFINITY_BOUNDS.items():
        try:
            fval = float(ra_out[rkey])
        except (TypeError, ValueError):
            fval = float(CHAMPION_PROFILE["role_affinity"][rkey])
            notes.append(f"role_affinity.{rkey} invalid -> {fval}")
        if not math.isfinite(fval):
            fval = float(CHAMPION_PROFILE["role_affinity"][rkey])
            notes.append(f"role_affinity.{rkey} non-finite -> {fval}")
        clamped = round(max(lo, min(hi, fval)), 4)
        if abs(clamped - fval) > 1e-9:
            notes.append(f"role_affinity.{rkey} clamped {fval} -> {clamped}")
        ra_out[rkey] = clamped
    prof["role_affinity"] = ra_out

    return prof, notes


def check_competence_floors(profile: Mapping[str, Any]) -> list[str]:
    """Return competence-floor or ceiling violations for `profile` (`[]` means strictly valid)."""
    violations: list[str] = []
    for key, (lo, hi) in FLOAT_KNOB_BOUNDS.items():
        raw = profile.get(key)
        if not isinstance(raw, (int, float)) or isinstance(raw, bool) or not math.isfinite(raw):
            violations.append(f"{key} missing/non-finite")
        elif not (lo <= float(raw) <= hi):
            violations.append(f"{key}={raw} outside [{lo}, {hi}]")
    for key, (lo, hi) in INT_KNOB_BOUNDS.items():
        raw = profile.get(key)
        if not isinstance(raw, int) or isinstance(raw, bool):
            violations.append(f"{key} missing/non-int")
        elif not (lo <= raw <= hi):
            violations.append(f"{key}={raw} outside [{lo}, {hi}]")
    ra = profile.get("role_affinity")
    if not isinstance(ra, Mapping):
        violations.append("role_affinity missing/not-dict")
    else:
        for rkey, (lo, hi) in ROLE_AFFINITY_BOUNDS.items():
            raw = ra.get(rkey)
            if not isinstance(raw, (int, float)) or isinstance(raw, bool) or not math.isfinite(raw):
                violations.append(f"role_affinity.{rkey} missing/non-finite")
            elif not (lo <= float(raw) <= hi):
                violations.append(f"role_affinity.{rkey}={raw} outside [{lo}, {hi}]")
    return violations


def _validation_probe_snapshot(start_gold: int = 3000) -> dict[str, Any]:
    """Representative settled mid-game snapshot for Rust `decide_json` profile verification."""
    return {
        "deterministic": True,
        "eco": {
            "gold": start_gold,
            "wood": 80,
            "stone": 90,
            "iron": 25,
            "pitch": 10,
            "population": 56,
            "housing": 64,
            "free_peasants": 12,
            "open_jobs": 2,
            "popularity": 85.0,
            "has_granary": True,
            "has_market": True,
            "has_barracks": True,
            "has_armoury": True,
            "has_merc_post": True,
            "has_stables": True,
            "has_engineers_guild": True,
            "standing_woodcutters": 8,
            "standing_quarries": 2,
            "standing_iron_mines": 2,
            "standing_fletchers": 3,
            "standing_blacksmiths": 1,
            "standing_armourers": 1,
            "standing_poleturners": 1,
            "standing_tanners": 1,
            "weapon_stock": [8, 6, 4, 4, 4, 4, 6, 4],
            "own_towers": 1,
            "planned_towers": 3,
            "enemy_count": 3,
            "active_combat_threat_ratio": 0.65,
            "monthly_income": 420.0,
            "uncovered_threat_gold": 600.0,
            "planned_wall_stone": 60,
            "planned_tower_bt": BT_TOWER5,
            "active_siege_engines": 1,
            "standing_dairy_farms": 2,
            "food_stock": 90,
            "food_produced_monthly": 36.0,
        },
        "castle": {
            "own_defense_turrets": 1,
            "own_square_towers": 1,
            "own_round_towers": 0,
            "uncovered_moat_tiles": 24,
            "total_moat_tiles": 40,
            "enemy_siege_engines": 3,
            "enemy_ranged_count": 40,
            "enemy_melee_count": 30,
            "enemy_cavalry_count": 12,
            "mounted_ballistas": 0,
            "mounted_mangonels": 0,
            "damaged_fortification_count": 1,
            "nearest_enemy_distance": 55.0,
        },
        "military": {
            "horses_available": 4,
            "own_fear_factor": 3,
            "own_units": [[UT_E_XBOW, 16], [UT_E_PIKE, 10], [UT_A_HARCHER, 10]],
            "own_garrison_units": [[UT_E_XBOW, 8]],
            "own_assault_units": [[UT_E_XBOW, 8], [UT_E_PIKE, 10], [UT_A_HARCHER, 10]],
            "observed_enemy_units": [[UT_E_SWORD, 18], [UT_E_XBOW, 20], [UT_S_CATAPULT, 3]],
            "enemy_fortification_score": 1.4,
            "enemies": [
                {
                    "player_id": 2,
                    "is_ally": False,
                    "is_alive": True,
                    "is_active": True,
                    "distance": 110.0,
                    "lord_hp_ratio": 1.0,
                    "fortification_strength": 1.4,
                    "visible_units": [[UT_E_SWORD, 18], [UT_E_XBOW, 20]],
                    "fear_factor": -2,
                }
            ],
            "current_target_id": 2,
            "enemy_exposed_workers": 4,
        },
        "siege": {
            "enemy_fortification_score": 1.5,
            "enemy_towers": 3,
            "enemy_gatehouses": 2,
            "enemy_wall_tiles": 80,
            "enemy_ranged_defenders": 24,
            "own_catapults": 0,
            "own_trebuchets": 0,
            "own_portable_shields": 0,
            "own_battering_rams": 0,
            "own_engineers": 2,
        },
    }


def validate_profile_with_rust(profile: Mapping[str, Any]) -> dict[str, Any]:
    """Clamp & verify an `ai.json` v2 profile through Rust `ai._native.decide_json`."""
    from ai import _native

    clamped, clamp_notes = clamp_profile_knobs(profile)
    violations = check_competence_floors(clamped)
    if violations:
        raise ValueError(f"Profile failed competence-floor check after clamping: {violations}")

    probe = _validation_probe_snapshot(3000)
    probe["profile"] = clamped
    decision = _native.decide_json(probe)
    if decision is None:
        raise RuntimeError(
            "Native Rust samurai_core DLL is unavailable; cannot validate PersonalityProfile."
        )
    if decision.get("profile_id") != clamped["id"]:
        raise RuntimeError(
            f"Rust profile_id mismatch: got {decision.get('profile_id')!r}, "
            f"expected {clamped['id']!r}"
        )
    for section in ("eco", "tax_rations", "castle", "military", "siege"):
        if not isinstance(decision.get(section), Mapping):
            raise RuntimeError(f"Rust decide_json missing planner section {section!r}")
    return {
        "valid": True,
        "profile": clamped,
        "profile_id": clamped["id"],
        "abi_version": decision.get("abi_version"),
        "clamp_notes": clamp_notes,
        "rust_explain": decision.get("explain", ""),
        "decision": decision,
    }


def profile_knob_vector(profile: Mapping[str, Any]) -> tuple[float, ...]:
    """Project all evolvable knobs of an `ai.json` v2 profile into `[0, 1]` coordinates."""
    vec: list[float] = []
    for key, (lo, hi) in FLOAT_KNOB_BOUNDS.items():
        vec.append((float(profile[key]) - lo) / max(1e-9, hi - lo))
    for key, (lo, hi) in INT_KNOB_BOUNDS.items():
        vec.append((float(profile[key]) - lo) / max(1e-9, float(hi - lo)))
    vec.append(1.0 if profile.get("retool_fletchers", True) else 0.0)
    ra = profile["role_affinity"]
    for rkey, (lo, hi) in ROLE_AFFINITY_BOUNDS.items():
        vec.append((float(ra[rkey]) - lo) / max(1e-9, hi - lo))
    return tuple(vec)


def knob_distance(vec_a: Sequence[float], vec_b: Sequence[float]) -> float:
    """Normalized RMS Euclidean distance between two knob vectors in `[0, 1]`."""
    if not vec_a:
        return 0.0
    sq = sum((a - b) ** 2 for a, b in zip(vec_a, vec_b, strict=True))
    return math.sqrt(sq / len(vec_a))


def mean_pairwise_diversity(profiles: Sequence[Mapping[str, Any]]) -> float:
    """Compute mean pairwise normalized RMS knob distance across a population."""
    if len(profiles) < 2:
        return 0.0
    vecs = [profile_knob_vector(p) for p in profiles]
    total = 0.0
    pairs = 0
    for i in range(len(vecs)):
        for j in range(i + 1, len(vecs)):
            total += knob_distance(vecs[i], vecs[j])
            pairs += 1
    return round(total / pairs, 4) if pairs else 0.0


# ---------------------------------------------------------------------------
# 3. 8-Metric Live Scorecard (`eye.json` + AI decision telemetry)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class MetricScore:
    """Single scored pillar of the 8-Metric Live Scorecard."""

    key: str
    label: str
    raw_value: Any
    detail: str
    score: float
    weight: float


@dataclass(frozen=True)
class LiveScorecard:
    """Complete 8-Metric Live Scorecard for one player slot."""

    slot: int
    tick: int
    map_name: str
    outcome: str
    composite_score: float
    metrics: tuple[MetricScore, ...]
    summary: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {
            "slot": self.slot,
            "tick": self.tick,
            "map_name": self.map_name,
            "outcome": self.outcome,
            "composite_score": self.composite_score,
            "metrics": [asdict(m) for m in self.metrics],
            "summary": dict(self.summary),
        }


def _parse_owner_type_counts(raw: Any) -> dict[tuple[int, int], int]:
    """Parse `eye.json` `units` or `buildings` mapping (compact dict OR tabular rows)."""
    counts: dict[tuple[int, int], int] = {}
    if not isinstance(raw, Mapping):
        return counts
    if "columns" in raw and "rows" in raw:
        cols = [str(c) for c in (raw.get("columns") or ())]
        rows = raw.get("rows") or ()
        idx = {name: i for i, name in enumerate(cols)}
        if "owner" in idx and "type" in idx:
            i_own, i_typ = idx["owner"], idx["type"]
            for row in rows:
                try:
                    key = (int(row[i_own]), int(row[i_typ]))
                except (IndexError, TypeError, ValueError):
                    continue
                counts[key] = counts.get(key, 0) + 1
        return counts
    for key_str, val in raw.items():
        if not isinstance(key_str, str) or ":" not in key_str:
            continue
        owner_s, type_s = key_str.split(":", 1)
        if owner_s.isdigit() and type_s.isdigit():
            try:
                cnt = int(val)
            except (TypeError, ValueError):
                continue
            if cnt > 0:
                counts[(int(owner_s), int(type_s))] = cnt
    return counts


def _index_eye_players(eye: Mapping[str, Any]) -> dict[int, Mapping[str, Any]]:
    players: dict[int, Mapping[str, Any]] = {}
    raw_players = eye.get("players")
    if isinstance(raw_players, (list, tuple)):
        for row in raw_players:
            if isinstance(row, Mapping) and isinstance(row.get("slot"), int):
                players[int(row["slot"])] = row
    elif isinstance(raw_players, Mapping):
        for k, row in raw_players.items():
            if isinstance(row, Mapping):
                try:
                    players[int(k)] = row
                except (TypeError, ValueError):
                    pass
    return players


def _detect_primary_slot(players: Mapping[int, Mapping[str, Any]]) -> int:
    """Pick the most likely active contender slot when `--slot` is omitted."""

    def _is_active(row: Mapping[str, Any]) -> bool:
        return (
            int(row.get("population", 0)) > 0
            or int(row.get("army", 0)) > 0
            or int(row.get("housing", 0)) > 0
            or int(row.get("human_entry", -1)) == 1
            or int(row.get("current_ai", 0)) > 0
        )

    if 1 in players and _is_active(players[1]):
        return 1
    for sl in sorted(players):
        if _is_active(players[sl]):
            return sl
    return min(players) if players else 1


def _extract_player_gold(row: Mapping[str, Any]) -> int:
    goods = row.get("goods")
    base_gold = 0
    if isinstance(goods, (list, tuple)) and len(goods) > EYE_GOLD_GOODS_INDEX:
        base_gold = int(goods[EYE_GOLD_GOODS_INDEX])
    elif isinstance(row.get("gold"), (int, float)) and not isinstance(row.get("gold"), bool):
        base_gold = int(row["gold"])
    pending = int(row.get("pending_start_gold", 0) or 0)
    return max(0, base_gold + pending)


def _extract_weapon_stock(row: Mapping[str, Any]) -> int:
    goods = row.get("goods")
    if isinstance(goods, (list, tuple)) and len(goods) >= 24:
        return sum(max(0, int(x)) for x in goods[EYE_WEAPON_GOODS_SLICE])
    return 0


def compute_live_scorecard(
    eye: Mapping[str, Any],
    *,
    slot: int | None = None,
    telemetry: Mapping[str, Any] | None = None,
) -> LiveScorecard:
    """Compute the exact 8-Metric Live Scorecard from an `eye.json` snapshot & optional telemetry."""
    players = _index_eye_players(eye)
    if not players:
        raise ValueError("eye snapshot has no 'players' entries")
    eff_slot = int(slot) if slot is not None else _detect_primary_slot(players)
    if eff_slot not in players:
        raise ValueError(f"Slot {eff_slot} not present in eye snapshot (have {sorted(players)})")

    prow = players[eff_slot]
    tick = max(0, int(eye.get("tick", 0)))
    map_name = str(eye.get("map", ""))
    game_over = int(eye.get("game_over", 0)) != 0
    tel = dict(telemetry) if isinstance(telemetry, Mapping) else {}

    units = _parse_owner_type_counts(eye.get("units"))
    bldgs = _parse_owner_type_counts(eye.get("buildings"))

    def _u(ut: int) -> int:
        return units.get((eff_slot, ut), 0)

    def _b(bt: int) -> int:
        return bldgs.get((eff_slot, bt), 0)

    my_team = int(prow.get("team", 0))
    own_dead = int(prow.get("lord_killed_by", 0)) != 0
    winning_team = int(prow.get("winning_team", 0)) != 0

    enemy_rows = [
        r
        for s, r in players.items()
        if s != eff_slot
        and (
            int(r.get("population", 0)) > 0
            or int(r.get("army", 0)) > 0
            or int(r.get("current_ai", 0)) > 0
            or int(r.get("human_entry", -1)) == 1
            or int(r.get("lord_killed_by", 0)) != 0
        )
        and (my_team == 0 or int(r.get("team", 0)) != my_team)
    ]
    enemies_total = len(enemy_rows)
    enemies_eliminated = sum(1 for r in enemy_rows if int(r.get("lord_killed_by", 0)) != 0)
    elim_ratio = (enemies_eliminated / enemies_total) if enemies_total > 0 else 0.0

    # 1. Win / Survival
    won = bool(
        winning_team or (not own_dead and enemies_total > 0 and enemies_eliminated == enemies_total)
    )
    tick_prog = min(1.0, tick / 24000.0)
    if won:
        outcome = "WIN"
        win_score = 100.0
    elif not own_dead:
        outcome = "SURVIVED"
        win_score = min(90.0, 50.0 + 30.0 * tick_prog + 15.0 * elim_ratio)
    else:
        outcome = "LOSS"
        win_score = min(40.0, 25.0 * tick_prog + 15.0 * elim_ratio)
    if game_over and not won and not own_dead:
        # Rare draw / aborted match while alive
        outcome = "DRAW"

    # 2. Peak Army
    live_combat_units = sum(_u(ut) for ut in COMBAT_UNIT_IDS)
    cur_army = max(int(prow.get("army", 0)), live_combat_units)
    peak_army = max(cur_army, int(tel.get("peak_army", 0) or 0))
    kills = int(prow.get("troops_killed", 0))
    losses = int(prow.get("troops_lost", 0))
    kd_bonus = 10.0 * min(1.0, kills / max(10.0, losses + 10.0)) if kills > 0 else 0.0
    peak_army_score = min(100.0, (peak_army / 120.0) * 90.0 + kd_bonus)

    # 3. European Barracks Troops
    euro_troops = sum(_u(ut) for ut in EURO_BARRACKS_UNIT_IDS)
    peak_euro = max(euro_troops, int(tel.get("peak_euro_troops", 0) or 0))
    has_barracks = _b(BT_BARRACKS) > 0
    has_armory = _b(BT_ARMORY) > 0
    euro_share = (euro_troops / max(1, live_combat_units)) if live_combat_units > 0 else 0.0
    euro_score = min(
        100.0,
        (peak_euro / 40.0) * 80.0 + (10.0 if has_barracks else 0.0) + (10.0 if has_armory else 0.0),
    )

    # 4. Weapon Workshops
    workshop_counts = {bt: _b(bt) for bt in sorted(WEAPON_WORKSHOP_BT_IDS)}
    total_workshops = sum(workshop_counts.values())
    distinct_workshop_types = sum(1 for c in workshop_counts.values() if c > 0)
    weapon_stock = _extract_weapon_stock(prow)
    workshop_score = min(
        100.0,
        total_workshops * 12.5
        + min(20.0, distinct_workshop_types * 5.0)
        + min(10.0, weapon_stock * 0.5),
    )

    # 5. Manned Towers + Ballistas / Mangonels
    total_towers = sum(_b(bt) for bt in TOWER_BT_IDS)
    heavy_towers = sum(_b(bt) for bt in HEAVY_TOWER_BT_IDS)
    ballistas = max(_u(UT_S_BALLISTA), _b(BT_BALLISTA))
    mangonels = max(_u(UT_S_MANGONEL), _b(BT_MANGONEL))
    emplacements = ballistas + mangonels
    ranged_defenders = sum(_u(ut) for ut in RANGED_GARRISON_UNIT_IDS)
    manned_towers = int(
        tel.get(
            "manned_towers",
            min(total_towers, ranged_defenders // 3) if total_towers > 0 else 0,
        )
    )
    tower_score = min(
        100.0,
        total_towers * 14.0
        + heavy_towers * 10.0
        + emplacements * 18.0
        + min(16.0, manned_towers * 6.0),
    )

    # 6. Field Siege Engines
    catapults = max(_u(UT_S_CATAPULT), _b(BT_CATAPULT))
    trebuchets = max(_u(UT_S_TREBUCHET), _b(BT_TREBUCHET))
    rams = max(_u(UT_S_BATTERINGRAM), _b(BT_BATTERINGRAM))
    siege_towers = max(_u(UT_S_TOWER), _b(BT_SIEGETOWER))
    fire_ballistas = max(_u(UT_S_FBALLISTA), _b(BT_FIREBALLISTA))
    shields = max(_u(UT_S_SHIELD), _b(BT_SHIELD))
    engineers = _u(UT_E_ENGINEER)
    tunnelers = _u(UT_TUNNELER)
    has_eng_guild = _b(BT_ENGINEERSGUILD) > 0
    heavy_siege = catapults + trebuchets + rams + siege_towers + fire_ballistas
    field_siege_score = min(
        100.0,
        heavy_siege * 20.0
        + min(20.0, shields * 4.0)
        + (15.0 if has_eng_guild else 0.0)
        + min(15.0, (engineers + tunnelers) * 2.5),
    )

    # 7. Idle Gold Discipline
    current_gold = _extract_player_gold(prow)
    observed_idle_gold = float(tel.get("mean_idle_gold", current_gold))
    healthy_chest = 1200.0 + peak_army * 15.0
    excess_gold = max(0.0, observed_idle_gold - healthy_chest)
    if tick < 400:
        # Early opening drip: do not penalize unspent starting treasury heavily yet.
        idle_gold_score = 100.0 * math.exp(-excess_gold / 15000.0)
    else:
        idle_gold_score = 100.0 * math.exp(-excess_gold / 4000.0)
        if peak_army == 0 and observed_idle_gold > 1500.0 and tick >= 800:
            idle_gold_score *= 0.5

    # 8. Wall / Moat Integrity
    gatehouses = sum(_b(bt) for bt in GATEHOUSE_BT_IDS)
    drawbridges = _b(BT_DRAWBRIDGE)
    killing_pits = _b(BT_KILLINGPIT)
    pitch_ditches = _b(BT_PITCHDITCH)
    keep_standing = sum(_b(bt) for bt in KEEP_BT_IDS) > 0
    wall_tiles = int(tel.get("wall_tiles", eye.get("wall_tiles", 0)) or 0)
    moat_tiles = int(tel.get("moat_tiles", eye.get("moat_tiles", 0)) or 0)
    damaged_forts = int(tel.get("damaged_fortifications", 0) or 0)
    wall_moat_raw = (
        (20.0 if keep_standing else 0.0)
        + min(30.0, gatehouses * 15.0)
        + min(15.0, drawbridges * 15.0)
        + min(20.0, killing_pits * 3.0 + pitch_ditches * 2.0)
        + min(25.0, wall_tiles * 0.4 + moat_tiles * 0.6)
        - min(25.0, damaged_forts * 5.0)
    )
    wall_moat_score = max(0.0, min(100.0, wall_moat_raw))

    metrics = (
        MetricScore(
            key="win_survival",
            label="Win / Survival",
            raw_value=outcome,
            detail=f"{outcome} @ tick {tick} (elim {enemies_eliminated}/{enemies_total})",
            score=round(win_score, 2),
            weight=SCORECARD_WEIGHTS["win_survival"],
        ),
        MetricScore(
            key="peak_army",
            label="Peak Army",
            raw_value=peak_army,
            detail=f"peak={peak_army} live={cur_army} K/D={kills}/{losses}",
            score=round(peak_army_score, 2),
            weight=SCORECARD_WEIGHTS["peak_army"],
        ),
        MetricScore(
            key="euro_barracks_troops",
            label="European Barracks Troops",
            raw_value=peak_euro,
            detail=(
                f"euro={peak_euro} ({euro_share * 100.0:.0f}% share) "
                f"barracks={int(has_barracks)} armory={int(has_armory)}"
            ),
            score=round(euro_score, 2),
            weight=SCORECARD_WEIGHTS["euro_barracks_troops"],
        ),
        MetricScore(
            key="weapon_workshops",
            label="Weapon Workshops",
            raw_value=total_workshops,
            detail=(
                f"shops={total_workshops} types={distinct_workshop_types} "
                f"weapon_stock={weapon_stock}"
            ),
            score=round(workshop_score, 2),
            weight=SCORECARD_WEIGHTS["weapon_workshops"],
        ),
        MetricScore(
            key="towers_and_emplacements",
            label="Manned Towers + Ballistas/Mangonels",
            raw_value={"towers": total_towers, "ballistas": ballistas, "mangonels": mangonels},
            detail=(
                f"towers={total_towers} (heavy={heavy_towers}, manned~={manned_towers}) "
                f"bal={ballistas} man={mangonels}"
            ),
            score=round(tower_score, 2),
            weight=SCORECARD_WEIGHTS["towers_and_emplacements"],
        ),
        MetricScore(
            key="field_siege_engines",
            label="Field Siege Engines",
            raw_value=heavy_siege,
            detail=(
                f"heavy={heavy_siege} (cat={catapults} treb={trebuchets} ram={rams} "
                f"st={siege_towers} fbal={fire_ballistas}) shields={shields} eng={engineers}"
            ),
            score=round(field_siege_score, 2),
            weight=SCORECARD_WEIGHTS["field_siege_engines"],
        ),
        MetricScore(
            key="idle_gold_discipline",
            label="Idle Gold Discipline",
            raw_value=round(observed_idle_gold, 1),
            detail=(
                f"gold={int(round(observed_idle_gold))}g chest={int(healthy_chest)}g "
                f"excess={int(round(excess_gold))}g"
            ),
            score=round(idle_gold_score, 2),
            weight=SCORECARD_WEIGHTS["idle_gold_discipline"],
        ),
        MetricScore(
            key="wall_moat_integrity",
            label="Wall / Moat Integrity",
            raw_value={
                "gatehouses": gatehouses,
                "drawbridges": drawbridges,
                "wall_tiles": wall_tiles,
                "moat_tiles": moat_tiles,
            },
            detail=(
                f"gates={gatehouses} draw={drawbridges} pits={killing_pits} "
                f"pitch={pitch_ditches} walls={wall_tiles} moat={moat_tiles}"
            ),
            score=round(wall_moat_score, 2),
            weight=SCORECARD_WEIGHTS["wall_moat_integrity"],
        ),
    )

    composite = round(sum(m.score * m.weight for m in metrics), 2)
    return LiveScorecard(
        slot=eff_slot,
        tick=tick,
        map_name=map_name,
        outcome=outcome,
        composite_score=composite,
        metrics=metrics,
        summary={
            "won": won,
            "survived": not own_dead,
            "enemies_eliminated": enemies_eliminated,
            "enemies_total": enemies_total,
            "population": int(prow.get("population", 0)),
            "gold": current_gold,
            "kills": kills,
            "losses": losses,
        },
    )


def score_eye_file(
    eye_path: Path | str,
    *,
    slot: int | None = None,
    telemetry_path: Path | str | None = None,
) -> LiveScorecard:
    """Load `eye.json` (and optional telemetry JSON) and return its 8-Metric Live Scorecard."""
    eye = json.loads(Path(eye_path).read_text(encoding="utf-8"))
    telemetry = None
    if telemetry_path is not None:
        telemetry = json.loads(Path(telemetry_path).read_text(encoding="utf-8"))
    return compute_live_scorecard(eye, slot=slot, telemetry=telemetry)


def format_scorecard_table(card: LiveScorecard) -> str:
    """Render an 8-Metric Live Scorecard as a clean Markdown table."""
    lines = [
        f"### 8-Metric Live Scorecard — Slot {card.slot} | Map: {card.map_name or 'unknown'} "
        f"| Tick: {card.tick} | Outcome: {card.outcome}",
        "",
        "| # | Metric | Score | Weight | Details |",
        "|---:|---|---:|---:|---|",
    ]
    for idx, metric in enumerate(card.metrics, 1):
        lines.append(
            f"| {idx} | {metric.label} | {metric.score:6.2f} | "
            f"{metric.weight * 100.0:4.0f}% | {metric.detail} |"
        )
    lines.append(f"| | **Composite Scorecard** | **{card.composite_score:6.2f}** | **100%** | |")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# 4. Evolutionary 16-Contender League (`seed-gen` & `evolve`)
# ---------------------------------------------------------------------------


def gen_dir_path(council_dir: Path, gen: int) -> Path:
    return Path(council_dir) / f"gen_{int(gen):03d}"


def load_champion_base_profile() -> dict[str, Any]:
    """Load `ai/personalities/champion/ai.json` when present, else use `CHAMPION_PROFILE`."""
    base = copy.deepcopy(CHAMPION_PROFILE)
    if CHAMPION_PROFILE_PATH.is_file():
        disk_doc = json.loads(CHAMPION_PROFILE_PATH.read_text(encoding="utf-8"))
        if isinstance(disk_doc, Mapping):
            merged = {**base, **disk_doc}
            merged["id"] = "champion"
            merged["name"] = str(disk_doc.get("name") or "SamurAI Champion")
            clamped, _ = clamp_profile_knobs(merged)
            return clamped
    return base


def seed_generation(
    council_dir: Path | str = DEFAULT_COUNCIL_DIR,
    *,
    gen: int = 0,
    seed: int = 20270102,
) -> dict[str, Any]:
    """Seed Generation `gen` with 16 diverse, Rust-validated `ai.json` v2 contenders."""
    gdir = gen_dir_path(Path(council_dir), gen)
    gdir.mkdir(parents=True, exist_ok=True)
    champion_base = load_champion_base_profile()
    contenders: list[dict[str, Any]] = []
    written_files: list[str] = []

    for slug, display_name, overrides in _GEN0_ARCHETYPES:
        raw = copy.deepcopy(champion_base)
        raw["id"] = slug
        raw["name"] = display_name if slug != "champion" else champion_base["name"]
        raw["generation"] = gen
        raw["parent_id"] = "champion" if slug != "champion" else None
        raw["lineage"] = ["champion"] if slug == "champion" else ["champion", slug]
        for key, val in overrides.items():
            if key == "role_affinity" and isinstance(val, Mapping):
                ra = dict(raw["role_affinity"])
                ra.update(val)
                raw["role_affinity"] = ra
            else:
                raw[key] = val
        verdict = validate_profile_with_rust(raw)
        clean = verdict["profile"]
        target = gdir / f"{clean['id']}.json"
        target.write_text(json.dumps(clean, indent=2) + "\n", encoding="utf-8")
        written_files.append(str(target))
        contenders.append(clean)

    diversity = mean_pairwise_diversity(contenders)
    manifest = {
        "schema_version": "council-generation.v1",
        "generation": gen,
        "seed": seed,
        "contender_count": len(contenders),
        "contender_ids": [c["id"] for c in contenders],
        "mean_pairwise_diversity": diversity,
        "created_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    }
    (gdir / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return {
        "generation": gen,
        "gen_dir": str(gdir),
        "contender_count": len(contenders),
        "contender_ids": manifest["contender_ids"],
        "mean_pairwise_diversity": diversity,
        "files": written_files,
    }


def load_generation_contenders(council_dir: Path | str, gen: int) -> list[dict[str, Any]]:
    """Load all contender `ai.json` v2 profiles from `gen_NNN/` in deterministic order."""
    gdir = gen_dir_path(Path(council_dir), gen)
    if not gdir.is_dir():
        raise FileNotFoundError(f"Generation directory not found: {gdir}")

    manifest_path = gdir / "manifest.json"
    ordered_paths: list[Path] = []
    if manifest_path.is_file():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        for cid in manifest.get("contender_ids") or ():
            cand = gdir / f"{cid}.json"
            if cand.is_file():
                ordered_paths.append(cand)
    if not ordered_paths:
        skip = {"manifest.json", "summary.json", "survivors.json", "results.json"}
        ordered_paths = sorted(p for p in gdir.glob("*.json") if p.name not in skip)

    contenders: list[dict[str, Any]] = []
    for path in ordered_paths:
        doc = json.loads(path.read_text(encoding="utf-8"))
        clamped, _ = clamp_profile_knobs(doc)
        contenders.append(clamped)
    return contenders


def mutate_contender(
    parent_profile: Mapping[str, Any],
    *,
    child_id: str,
    rng: random.Random,
    generation: int,
    sigma: float = 0.16,
    mutation_prob: float = 0.45,
    sibling_vectors: Sequence[tuple[float, ...]] = (),
) -> dict[str, Any]:
    """Produce one competence-floor-safe mutated child validated by Rust `decide_json`."""
    parent_clean, _ = clamp_profile_knobs(parent_profile)
    parent_vec = profile_knob_vector(parent_clean)
    reference_vecs = [parent_vec, *sibling_vectors]

    for attempt in range(8):
        cand = copy.deepcopy(parent_clean)
        eff_sigma = sigma * (1.0 + 0.25 * attempt)
        mutated_count = 0

        for key, (lo, hi) in FLOAT_KNOB_BOUNDS.items():
            if rng.random() <= mutation_prob:
                delta = rng.gauss(0.0, eff_sigma * (hi - lo))
                cand[key] = round(max(lo, min(hi, float(cand[key]) + delta)), 4)
                mutated_count += 1

        for key, (lo, hi) in INT_KNOB_BOUNDS.items():
            if rng.random() <= mutation_prob * 0.7:
                delta = rng.gauss(0.0, eff_sigma * float(hi - lo))
                cand[key] = max(lo, min(hi, int(round(int(cand[key]) + delta))))
                mutated_count += 1

        if rng.random() <= 0.12:
            cand["retool_fletchers"] = not bool(cand["retool_fletchers"])
            mutated_count += 1

        if rng.random() <= 0.15:
            cand["primary_strategy"] = rng.choice(PRIMARY_STRATEGIES)

        ra = dict(cand["role_affinity"])
        for rkey, (lo, hi) in ROLE_AFFINITY_BOUNDS.items():
            if rng.random() <= mutation_prob:
                delta = rng.gauss(0.0, eff_sigma * (hi - lo))
                ra[rkey] = round(max(lo, min(hi, float(ra[rkey]) + delta)), 4)
                mutated_count += 1
        cand["role_affinity"] = ra

        if mutated_count == 0:
            # Guarantee at least one measurable knob mutation within safe competence bounds.
            nudge_key = rng.choice(tuple(FLOAT_KNOB_BOUNDS))
            lo, hi = FLOAT_KNOB_BOUNDS[nudge_key]
            step = 0.10 * (hi - lo) * rng.choice((-1.0, 1.0))
            nxt = float(cand[nudge_key]) + step
            if not (lo <= nxt <= hi):
                nxt = float(cand[nudge_key]) - step
            cand[nudge_key] = round(max(lo, min(hi, nxt)), 4)

        cand["id"] = child_id
        cand["name"] = child_id.replace("_", " ").title()
        cand["generation"] = generation
        cand["parent_id"] = parent_clean["id"]
        cand["lineage"] = [*list(parent_clean.get("lineage") or [parent_clean["id"]]), child_id]

        clamped, _ = clamp_profile_knobs(cand)
        cvec = profile_knob_vector(clamped)
        min_dist = min(knob_distance(cvec, rv) for rv in reference_vecs)
        if min_dist >= MIN_MUTATION_DISTANCE or attempt == 7:
            verdict = validate_profile_with_rust(clamped)
            return verdict["profile"]

    raise RuntimeError("Unexpected fallthrough in mutate_contender")


def _evaluate_contender_offline_proxy(profile: Mapping[str, Any]) -> dict[str, Any]:
    """Deterministic Rust `decide_json` proxy evaluation for `--dry-run` evolution tests only."""
    from ai import _native

    per_gold_scores: list[float] = []
    metric_accum: dict[str, list[float]] = {k: [] for k in SCORECARD_WEIGHTS}

    for gold in GOLD_TIERS:
        probe = _validation_probe_snapshot(gold)
        probe["profile"] = dict(profile)
        dec = _native.decide_json(probe)
        if dec is None:
            raise RuntimeError("Native Rust samurai_core DLL unavailable during offline dry-run")
        eco = dec["eco"]
        castle = dec["castle"]
        mil = dec["military"]
        siege = dec["siege"]

        win_p = float(mil.get("win_prob_vs_target", 0.5)) * 100.0
        army_cap = min(100.0, float(mil.get("dynamic_army_cap", 40.0)) * 0.9)
        euro_recruits = sum(
            int(o.get("count", 0))
            for o in (mil.get("recruit_orders") or ())
            if str(o.get("source", "")).lower() == "barracks"
        )
        euro_s = min(100.0, 45.0 + euro_recruits * 4.5 + (10.0 if eco.get("want_barracks") else 0))
        shops_s = min(100.0, float(eco.get("target_weapon_shops", 0)) * 11.0 + 25.0)
        towers_s = min(
            100.0,
            float(castle.get("target_defense_turrets", 0)) * 12.0
            + float(castle.get("target_heavy_towers", 0)) * 18.0
            + (float(castle.get("target_ballistas", 0)) + float(castle.get("target_mangonels", 0)))
            * 14.0,
        )
        siege_s = min(
            100.0,
            (
                float(siege.get("target_catapults", 0))
                + float(siege.get("target_trebuchets", 0))
                + float(siege.get("target_battering_rams", 0))
            )
            * 15.0
            + float(siege.get("target_portable_shields", 0)) * 5.0
            + float(siege.get("target_engineers", 0)) * 3.0,
        )
        chest_cov = float(profile.get("defence_chest_coverage", 0.85))
        idle_s = max(20.0, min(100.0, 100.0 - abs(chest_cov - 0.95) * 30.0))
        wall_s = min(
            100.0,
            35.0
            + float(profile.get("moat_roi_multiplier", 1.0)) * 18.0
            + float(profile.get("granary_ring_priority", 1.0)) * 14.0
            + (float(profile.get("enclose_perimeter_max_tiles", 120)) / 260.0) * 20.0,
        )

        tier_metrics = {
            "win_survival": round(win_p, 2),
            "peak_army": round(army_cap, 2),
            "euro_barracks_troops": round(euro_s, 2),
            "weapon_workshops": round(shops_s, 2),
            "towers_and_emplacements": round(towers_s, 2),
            "field_siege_engines": round(siege_s, 2),
            "idle_gold_discipline": round(idle_s, 2),
            "wall_moat_integrity": round(wall_s, 2),
        }
        for key, val in tier_metrics.items():
            metric_accum[key].append(val)
        composite = sum(tier_metrics[k] * SCORECARD_WEIGHTS[k] for k in SCORECARD_WEIGHTS)
        per_gold_scores.append(composite)

    avg_metrics = {k: round(sum(vs) / len(vs), 2) for k, vs in metric_accum.items()}
    composite_avg = round(sum(per_gold_scores) / len(per_gold_scores), 2)
    proxy_win_rate = round(min(1.0, max(0.0, composite_avg / 100.0)), 4)
    return {
        "matches": len(GOLD_TIERS),
        "wins": sum(1 for sc in per_gold_scores if sc >= 65.0),
        "win_rate": proxy_win_rate,
        "elo": round(1400.0 + composite_avg * 2.5, 1),
        "scorecard_avg": composite_avg,
        "metric_avgs": avg_metrics,
    }


def _load_generation_results(gdir: Path) -> list[dict[str, Any]]:
    """Read live match result rows from `results.jsonl` or `results.json` if present."""
    rows: list[dict[str, Any]] = []
    jsonl_path = gdir / "results.jsonl"
    json_path = gdir / "results.json"
    if jsonl_path.is_file():
        for line in jsonl_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            obj = json.loads(line)
            if isinstance(obj, dict):
                rows.append(obj)
    elif json_path.is_file():
        doc = json.loads(json_path.read_text(encoding="utf-8"))
        if isinstance(doc, list):
            rows.extend(r for r in doc if isinstance(r, dict))
        elif isinstance(doc, dict) and isinstance(doc.get("results"), list):
            rows.extend(r for r in doc["results"] if isinstance(r, dict))
    return rows


def compute_elo_ratings(
    contender_ids: Sequence[str],
    result_rows: Sequence[Mapping[str, Any]],
    *,
    base_elo: float = 1500.0,
    k_factor: float = 32.0,
) -> dict[str, float]:
    """Compute Elo ratings for contenders from recorded council match outcomes."""
    elos: dict[str, float] = {cid: float(base_elo) for cid in contender_ids}
    for row in result_rows:
        cid = str(row.get("contender_id") or "")
        if cid not in elos:
            continue
        setup_id = row.get("setup_id")
        fmt = str(row.get("match_format") or "")
        if not fmt and isinstance(setup_id, int) and setup_id in _SETUPS_BY_ID:
            fmt = _SETUPS_BY_ID[setup_id].match_format
        opp_elo = FORMAT_OPPONENT_ELO.get(fmt, base_elo)
        outcome = str(row.get("outcome") or "").upper()
        if row.get("won") is True or outcome == "WIN":
            actual = 1.0
        elif outcome in ("SURVIVED", "DRAW"):
            actual = 0.5
        else:
            actual = 0.0
        expected = 1.0 / (1.0 + 10.0 ** ((opp_elo - elos[cid]) / 400.0))
        elos[cid] += k_factor * (actual - expected)
    return {cid: round(val, 1) for cid, val in elos.items()}


def _aggregate_live_standings(
    contenders: Sequence[Mapping[str, Any]],
    result_rows: Sequence[Mapping[str, Any]],
) -> dict[str, dict[str, Any]]:
    ids = [str(c["id"]) for c in contenders]
    elos = compute_elo_ratings(ids, result_rows)
    by_id: dict[str, list[Mapping[str, Any]]] = {cid: [] for cid in ids}
    for row in result_rows:
        cid = str(row.get("contender_id") or "")
        if cid in by_id:
            by_id[cid].append(row)

    stats: dict[str, dict[str, Any]] = {}
    for cid in ids:
        rows = by_id[cid]
        matches = len(rows)
        wins = sum(
            1 for r in rows if r.get("won") is True or str(r.get("outcome", "")).upper() == "WIN"
        )
        win_rate = round(wins / matches, 4) if matches else 0.0
        scorecards: list[float] = []
        metric_acc: dict[str, list[float]] = {k: [] for k in SCORECARD_WEIGHTS}
        for r in rows:
            sc = r.get("scorecard")
            if isinstance(sc, Mapping):
                if isinstance(sc.get("composite_score"), (int, float)):
                    scorecards.append(float(sc["composite_score"]))
                for m in sc.get("metrics") or ():
                    if isinstance(m, Mapping) and m.get("key") in metric_acc:
                        metric_acc[str(m["key"])].append(float(m.get("score", 0.0)))
            elif isinstance(r.get("composite_score"), (int, float)):
                scorecards.append(float(r["composite_score"]))
        scorecard_avg = round(sum(scorecards) / len(scorecards), 2) if scorecards else 0.0
        metric_avgs = {
            k: round(sum(vs) / len(vs), 2) if vs else 0.0 for k, vs in metric_acc.items()
        }
        stats[cid] = {
            "matches": matches,
            "wins": wins,
            "win_rate": win_rate,
            "elo": elos[cid],
            "scorecard_avg": scorecard_avg,
            "metric_avgs": metric_avgs,
        }
    return stats


def render_leaderboard_markdown(
    *,
    gen: int,
    evaluation_mode: str,
    ranked_rows: Sequence[Mapping[str, Any]],
    next_gen: int,
    next_children: Sequence[Mapping[str, Any]],
    diversity_current: float,
    diversity_next: float,
) -> str:
    """Render a crisp Markdown leaderboard & 8-metric scorecard table."""
    lines = [
        f"# Live Council Leaderboard — Generation {gen:03d}",
        "",
        f"- **Evaluation Mode:** `{evaluation_mode}`",
        f"- **Population Size:** {len(ranked_rows)} "
        f"(Survivors: {sum(1 for r in ranked_rows if r['status'] == 'SURVIVED')}, "
        f"Dropped: {sum(1 for r in ranked_rows if r['status'] == 'DROPPED')})",
        f"- **Gen {gen:03d} Diversity (mean RMS knob dist):** `{diversity_current:.4f}`",
        f"- **Gen {next_gen:03d} Children Generated:** {len(next_children)} "
        f"(Diversity: `{diversity_next:.4f}`)",
        "",
        "## Standings & 8-Metric Scorecard Averages",
        "",
        "| Rank | Contender | Status | Matches | Wins | Win Rate | Elo | Scorecard | "
        "Win/Surv | PeakArmy | Euro | Shops | Towers | Siege | GoldDisc | Wall/Moat |",
        "|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in ranked_rows:
        ma = row["metric_avgs"]
        lines.append(
            f"| {row['rank']} | `{row['id']}` | **{row['status']}** | {row['matches']} | "
            f"{row['wins']} | {row['win_rate'] * 100.0:5.1f}% | {row['elo']:6.1f} | "
            f"**{row['scorecard_avg']:5.2f}** | "
            f"{ma.get('win_survival', 0.0):5.1f} | {ma.get('peak_army', 0.0):5.1f} | "
            f"{ma.get('euro_barracks_troops', 0.0):5.1f} | {ma.get('weapon_workshops', 0.0):5.1f} | "
            f"{ma.get('towers_and_emplacements', 0.0):5.1f} | "
            f"{ma.get('field_siege_engines', 0.0):5.1f} | "
            f"{ma.get('idle_gold_discipline', 0.0):5.1f} | "
            f"{ma.get('wall_moat_integrity', 0.0):5.1f} |"
        )
    lines.extend(
        [
            "",
            f"## Next Generation (`gen_{next_gen:03d}`) Lineage",
            "",
            "| # | Child ID | Parent ID | Strategy | TowerBias | WeaponBias | Ranged | Siege |",
            "|---:|---|---|---|---:|---:|---:|---:|",
        ]
    )
    for idx, child in enumerate(next_children, 1):
        ra = child["role_affinity"]
        lines.append(
            f"| {idx} | `{child['id']}` | `{child.get('parent_id')}` | "
            f"`{child['primary_strategy']}` | {child['tower_investment_bias']:.2f} | "
            f"{child['weapon_prod_vs_merc_bias']:.2f} | {ra['ranged_dps']:.2f} | "
            f"{ra['siege_breach']:.2f} |"
        )
    return "\n".join(lines) + "\n"


def advance_generation(
    council_dir: Path | str = DEFAULT_COUNCIL_DIR,
    *,
    gen: int,
    children_per_survivor: int = 2,
    keep_top: int = 8,
    top_elites: int | None = None,
    mutation_sigma: float = 0.16,
    rng_seed: int | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Rank generation `gen`, keep Top 8, drop Bottom 8, and spawn Rust-validated children.

    Reproduction modes:
    - Default (`children_per_survivor=2, top_elites=None`): full `8 survivors -> 16 children`
      next generation (2 mutated children per each Top-8 survivor).
    - `children_per_survivor=1, top_elites=None`: keep 8 survivors + 1 child per Top-8 survivor
      (= 16 contenders).
    - `top_elites=4, children_per_survivor=2`: keep 8 survivors + 2 children per Top-4 elite
      (= 16 contenders).
    """
    if children_per_survivor < 1:
        raise ValueError(f"children_per_survivor must be >= 1, got {children_per_survivor}")
    if keep_top < 1:
        raise ValueError(f"keep_top must be >= 1, got {keep_top}")
    if top_elites is not None and not (1 <= top_elites <= keep_top):
        raise ValueError(f"top_elites must be in 1..{keep_top}, got {top_elites}")

    base_dir = Path(council_dir)
    gdir = gen_dir_path(base_dir, gen)
    contenders = load_generation_contenders(base_dir, gen)
    if len(contenders) < keep_top:
        raise ValueError(
            f"Generation {gen:03d} has only {len(contenders)} contenders; need at least {keep_top}"
        )

    result_rows = _load_generation_results(gdir)
    if result_rows:
        evaluation_mode = "live_results"
        standings_map = _aggregate_live_standings(contenders, result_rows)
    elif dry_run:
        evaluation_mode = "dry_run_offline"
        standings_map = {c["id"]: _evaluate_contender_offline_proxy(c) for c in contenders}
    else:
        raise RuntimeError(
            f"No live match results found in {gdir / 'results.jsonl'}; run live setups first "
            "or pass --dry-run for deterministic offline Rust proxy ranking."
        )

    by_id = {c["id"]: c for c in contenders}
    ranked_ids = sorted(
        by_id.keys(),
        key=lambda cid: (
            -standings_map[cid]["win_rate"],
            -standings_map[cid]["scorecard_avg"],
            -standings_map[cid]["elo"],
            cid,
        ),
    )

    survivor_ids = ranked_ids[:keep_top]
    dropped_ids = ranked_ids[keep_top:]

    ranked_rows: list[dict[str, Any]] = []
    for idx, cid in enumerate(ranked_ids, 1):
        st = standings_map[cid]
        ranked_rows.append(
            {
                "rank": idx,
                "id": cid,
                "status": "SURVIVED" if idx <= keep_top else "DROPPED",
                **st,
            }
        )

    next_gen = gen + 1
    next_dir = gen_dir_path(base_dir, next_gen)
    next_dir.mkdir(parents=True, exist_ok=True)
    seed_val = rng_seed if rng_seed is not None else (20270102 + next_gen * 1009)
    rng = random.Random(seed_val)

    next_roster: list[dict[str, Any]] = []
    children_only: list[dict[str, Any]] = []
    breeding_parents = survivor_ids[:top_elites] if top_elites is not None else survivor_ids
    preserve_survivors = (top_elites is not None) or (children_per_survivor == 1)
    if preserve_survivors:
        # Preserve the Top-K survivors alongside their mutated offspring.
        for sid in survivor_ids:
            surv = copy.deepcopy(by_id[sid])
            surv["generation"] = next_gen
            verdict = validate_profile_with_rust(surv)
            next_roster.append(verdict["profile"])

    for sid in breeding_parents:
        parent = by_id[sid]
        sibling_vecs: list[tuple[float, ...]] = []
        base_stem = sid.split("_g")[0][:18]
        for child_idx in range(1, children_per_survivor + 1):
            child_id = f"{base_stem}_g{next_gen:02d}_c{child_idx}"
            child = mutate_contender(
                parent,
                child_id=child_id,
                rng=rng,
                generation=next_gen,
                sigma=mutation_sigma,
                sibling_vectors=sibling_vecs,
            )
            sibling_vecs.append(profile_knob_vector(child))
            children_only.append(child)
            next_roster.append(child)

    for prof in next_roster:
        (next_dir / f"{prof['id']}.json").write_text(
            json.dumps(prof, indent=2) + "\n", encoding="utf-8"
        )

    diversity_current = mean_pairwise_diversity(contenders)
    diversity_next = mean_pairwise_diversity(next_roster)

    survivors_payload = {
        "generation": gen,
        "survivors": [by_id[sid] for sid in survivor_ids],
        "dropped_ids": dropped_ids,
    }
    (gdir / "survivors.json").write_text(
        json.dumps(survivors_payload, indent=2) + "\n", encoding="utf-8"
    )

    next_manifest = {
        "schema_version": "council-generation.v1",
        "generation": next_gen,
        "parent_generation": gen,
        "rng_seed": seed_val,
        "children_per_survivor": children_per_survivor,
        "survivor_ids": survivor_ids,
        "dropped_ids": dropped_ids,
        "contender_count": len(next_roster),
        "contender_ids": [c["id"] for c in next_roster],
        "mean_pairwise_diversity": diversity_next,
        "created_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    }
    (next_dir / "manifest.json").write_text(
        json.dumps(next_manifest, indent=2) + "\n", encoding="utf-8"
    )

    summary = {
        "generation": gen,
        "next_generation": next_gen,
        "evaluation_mode": evaluation_mode,
        "children_per_survivor": children_per_survivor,
        "survivors": survivor_ids,
        "dropped": dropped_ids,
        "children_generated": [c["id"] for c in children_only],
        "next_roster_ids": [c["id"] for c in next_roster],
        "diversity_current": diversity_current,
        "diversity_next": diversity_next,
        "standings": ranked_rows,
        "leaderboard_md": str(base_dir / "leaderboard.md"),
        "leaderboard_json": str(base_dir / "leaderboard.json"),
    }
    (gdir / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    (base_dir / "leaderboard.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    md = render_leaderboard_markdown(
        gen=gen,
        evaluation_mode=evaluation_mode,
        ranked_rows=ranked_rows,
        next_gen=next_gen,
        next_children=children_only,
        diversity_current=diversity_current,
        diversity_next=diversity_next,
    )
    (base_dir / "leaderboard.md").write_text(md, encoding="utf-8")
    return summary


# ---------------------------------------------------------------------------
# 5. Safe Stronghold Crusader Launch Plan, Readiness, Auth & PID Isolation
# ---------------------------------------------------------------------------


def derive_logik_saat(seed: int) -> dict[str, int]:
    """Deterministically map an integer match seed to `logik.lua`'s 6-field `saat` table."""
    digest = hashlib.sha256(f"shc-logik-saat:{int(seed)}".encode()).digest()
    return {
        "karte": int.from_bytes(digest[0:4], "little") & 0x7FFFFFFF,
        "partie": int.from_bytes(digest[4:8], "little") & 0x7FFFFFFF,
        "wert1": int.from_bytes(digest[8:10], "little") & 0x7FFF,
        "wert2": int.from_bytes(digest[10:12], "little") & 0x7FFF,
        "zaehler1": 0,
        "zaehler2": 0,
    }


def build_startliste(
    contender_seats: Sequence[int],
    contender_corners: Sequence[int],
    opponent_seats: Sequence[int],
    opponent_corners: Sequence[int],
) -> list[int]:
    """Build the 8-byte lobby corner assignment array (`0xF6=246` for unused corners)."""
    startliste = [246] * 8
    for seat, corner in (
        *zip(contender_seats, contender_corners, strict=True),
        *zip(opponent_seats, opponent_corners, strict=True),
    ):
        if not (1 <= corner <= 8) or not (1 <= seat <= 8):
            raise ValueError(f"Seat/corner out of range 1..8: seat={seat}, corner={corner}")
        if startliste[corner - 1] != 246:
            raise ValueError(f"Duplicate start corner {corner} in startliste")
        startliste[corner - 1] = seat - 1
    return startliste


def _sha256_file_readonly(path: Path) -> str | None:
    if not path.is_file():
        return None
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def snapshot_balance_config_hashes(inst_dir: Path) -> dict[str, str | None]:
    """Read-only SHA-256 fingerprint of balance config files (proves zero mutation)."""
    asc_ai = (
        inst_dir
        / "ucp"
        / "plugins"
        / "Ascension-AI-Balance-1.2.0"
        / "resources"
        / "ascension_ai.json"
    )
    return {
        "ucp-config.yml": _sha256_file_readonly(inst_dir / "ucp-config.yml"),
        "ascension_ai.json": _sha256_file_readonly(asc_ai),
    }


def check_instance_readiness(
    setup: CouncilSetup,
    *,
    inst_dir: Path | None = None,
    map_name: str | None = None,
) -> dict[str, Any]:
    """Strictly READ-ONLY verification of a Hillclimb instance before launching a match."""
    target_dir = Path(inst_dir) if inst_dir is not None else HILLCLIMB_INSTANCES[setup.balance]
    eff_map = map_name or setup.map_name
    exe_path = target_dir / "Stronghold Crusader.exe"
    map_path = target_dir / "maps" / eff_map
    bridge_dir = target_dir / "ucp" / "villagestudio"
    logik_path = bridge_dir / "logik.lua"
    vorn_path = bridge_dir / "vorn.txt"

    errors: list[str] = []
    warnings: list[str] = []
    if not target_dir.is_dir():
        errors.append(f"instance_dir_missing:{target_dir}")
    if not exe_path.is_file():
        errors.append(f"exe_missing:{exe_path}")
    if not map_path.is_file():
        errors.append(f"map_missing:{map_path}")

    missing_logik_markers: list[str] = []
    if not logik_path.is_file():
        errors.append(f"logik_lua_missing:{logik_path}")
    else:
        logik_txt = logik_path.read_text(encoding="utf-8", errors="replace")
        for marker in REQUIRED_LOGIK_MARKERS:
            if marker not in logik_txt:
                missing_logik_markers.append(marker)
        if missing_logik_markers:
            errors.append("logik_lua_missing_handlers:" + ",".join(missing_logik_markers))

    vorn_present = vorn_path.is_file()
    if vorn_present:
        warnings.append(
            f"vorn_txt_present:{vorn_path} (must be absent during unattended runs "
            "so the game window stays in background and never steals focus)"
        )

    return {
        "ok": not errors,
        "instance_dir": str(target_dir),
        "balance": setup.balance,
        "map_name": eff_map,
        "exe_exists": exe_path.is_file(),
        "map_exists": map_path.is_file(),
        "logik_compatible": logik_path.is_file() and not missing_logik_markers,
        "missing_logik_markers": missing_logik_markers,
        "vorn_txt_present": vorn_present,
        "balance_config_hashes": snapshot_balance_config_hashes(target_dir),
        "errors": errors,
        "warnings": warnings,
    }


def check_authorization(
    *,
    permit_path: Path | None = None,
    authorized_note: str | None = None,
) -> dict[str, Any]:
    """Read-only inspection of `partie_freigabe.json` + optional explicit `--authorized` note."""
    path = Path(permit_path) if permit_path is not None else DEFAULT_PERMIT_PATH
    permit_data: dict[str, Any] | None = None
    permit_valid = False
    permit_reason = "missing"
    if path.is_file():
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                permit_data = raw
                if raw.get("verbraucht") is True:
                    permit_reason = "consumed"
                elif not raw.get("daniel"):
                    permit_reason = "missing_approver"
                elif "remaining" in raw and (
                    isinstance(raw["remaining"], bool)
                    or not isinstance(raw["remaining"], int)
                    or raw["remaining"] <= 0
                ):
                    permit_reason = "no_remaining_starts"
                else:
                    permit_valid = True
                    permit_reason = "valid"
            else:
                permit_reason = "not_json_object"
        except (OSError, ValueError):
            permit_reason = "unreadable"

    note_clean = str(authorized_note or "").strip()
    return {
        "authorized": bool(permit_valid or note_clean),
        "permit_path": str(path),
        "permit_valid": permit_valid,
        "permit_reason": permit_reason,
        "permit_weg": permit_data.get("weg") if isinstance(permit_data, dict) else None,
        "explicit_authorized_note": note_clean or None,
    }


def append_authorization_audit(council_dir: Path | str, entry: Mapping[str, Any]) -> Path:
    """Append an authorization / launch audit entry to `authorization_audit.jsonl`."""
    audit_path = Path(council_dir) / "authorization_audit.jsonl"
    audit_path.parent.mkdir(parents=True, exist_ok=True)
    record = {
        "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        **dict(entry),
    }
    with audit_path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, sort_keys=True) + "\n")
    return audit_path


def _build_noactivate_startupinfo() -> subprocess.STARTUPINFO | None:
    if os.name != "nt":
        return None
    si = subprocess.STARTUPINFO()
    si.dwFlags |= 0x00000001  # STARTF_USESHOWWINDOW
    si.wShowWindow = 4  # SW_SHOWNOACTIVATE
    return si


def safe_terminate_spawned_process(
    proc: subprocess.Popen[Any] | None,
    *,
    timeout_s: float = PROCESS_TERMINATE_TIMEOUT_S,
) -> dict[str, Any]:
    """Terminate ONLY the exact `subprocess.Popen` child handle we spawned (never by image name)."""
    if proc is None:
        return {"pid": None, "action": "none", "returncode": None}
    pid = getattr(proc, "pid", None)
    if proc.poll() is not None:
        return {"pid": pid, "action": "already_exited", "returncode": proc.returncode}
    proc.terminate()
    try:
        rc = proc.wait(timeout=timeout_s)
        return {"pid": pid, "action": "terminated", "returncode": rc}
    except subprocess.TimeoutExpired:
        proc.kill()
        rc = proc.wait(timeout=timeout_s)
        return {"pid": pid, "action": "killed", "returncode": rc}


def build_setup_launch_plan(
    setup_id: int,
    profile_path: Path | str,
    *,
    max_ticks: int = DEFAULT_MAX_TICKS,
    round_index: int = 0,
    seed: int | None = None,
    inst_dir: Path | None = None,
    permit_path: Path | None = None,
    authorized_note: str | None = None,
    remove_vorn: bool = False,
) -> dict[str, Any]:
    """Validate inputs and construct the exact deterministic launch plan for one council setup."""
    setup = get_setup(setup_id)
    prof_file = Path(profile_path).resolve()
    if not prof_file.is_file():
        raise FileNotFoundError(f"Contender profile not found: {prof_file}")
    raw_prof = json.loads(prof_file.read_text(encoding="utf-8"))
    rust_check = validate_profile_with_rust(raw_prof)

    eff_map = rotate_tournament_map(setup, round_index)
    target_dir = (
        Path(inst_dir).resolve()
        if inst_dir is not None
        else HILLCLIMB_INSTANCES[setup.balance].resolve()
    )
    readiness = check_instance_readiness(setup, inst_dir=target_dir, map_name=eff_map)
    auth = check_authorization(permit_path=permit_path, authorized_note=authorized_note)

    eff_seed = seed if seed is not None else (20270102 + setup.setup_id * 131 + round_index * 997)
    saat = derive_logik_saat(eff_seed)
    startliste = build_startliste(
        setup.contender_seats,
        setup.contender_corners,
        setup.opponent_seats,
        setup.opponent_corners,
    )

    game_cmd = [
        str(target_dir / "Stronghold Crusader.exe"),
        "--ucp-no-security",
        "--ucp-allow-multiple-instances",
        "--ucp-no-console",
    ]

    ai_cmd = [
        sys.executable,
        "-u",
        str(REPO_ROOT / "ai" / "run.py"),
        "--attach",
        "--slot",
        str(setup.contender_seats[0]),
        "--profile",
        str(prof_file),
    ]
    for seat in setup.contender_seats:
        ai_cmd.extend(["--seat-profile", f"{seat}={prof_file}"])
    for extra_seat in setup.contender_seats[1:]:
        ai_cmd.extend(["--also", str(extra_seat)])
    if setup.balance == "ascension" and ASCENSION_RULES_PRESET_PATH.is_file():
        ai_cmd.extend(["--rules-preset", str(ASCENSION_RULES_PRESET_PATH.resolve())])

    ai_env_overrides = {
        "SAMURAI_PROFILE": str(prof_file),
        "SAMURAI_REQUIRE_NATIVE": "1",
        "SHC_SPIELORDNER": str(target_dir),
        "START_CHECK_FOLDER": str(target_dir),
        "SHC_PARTNER": "ja",
    }

    baseline_opponent: dict[str, Any] | None = None
    if setup.opponent_kind == "samurai_baseline":
        opp_slot = setup.opponent_seats[0]
        base_prof = BASELINE_SAMURAI_PROFILE.resolve()
        # Run both seats inside the single `ai/run.py` controller so `only_one()` mutex never collides.
        ai_cmd.extend(["--also", str(opp_slot), "--seat-profile", f"{opp_slot}={base_prof}"])
        baseline_opponent = {
            "slot": opp_slot,
            "commit": BASELINE_SAMURAI_COMMIT,
            "profile_path": str(base_prof),
        }

    start_gold_cmd = {
        "startGold": {
            "mode": "normal",
            "balance": "noAdvantage",
            "gold": setup.start_gold,
            "human": setup.start_gold,
            "computer": setup.start_gold,
            "fair": True,
            "league": True,
        },
        "ausgleich": FAIR_AUSGLEICH_VALUE,
        "fair": True,
        "league": True,
    }
    match_cmd = {
        "eigenesGefecht": True,
        "selbstspiel": False,
        "karte": eff_map.removesuffix(".map"),
        "menschen": len(setup.contender_seats),
        "gegner": len(setup.opponents),
        "ki": setup.opponent_ai_ids[0],
        "kis": list(setup.opponent_ai_ids),
        "mensch_teams": [1] * len(setup.contender_seats),
        "teams": [2] * len(setup.opponents),
        "startliste": startliste,
        "saat": saat,
        "ausgleich": FAIR_AUSGLEICH_VALUE,
        "startgueter": 1,
        "fair": True,
        "league": True,
    }

    return {
        "setup": asdict(setup),
        "map_name": eff_map,
        "round_index": round_index,
        "seed": eff_seed,
        "max_ticks": int(max_ticks),
        "profile_id": rust_check["profile_id"],
        "profile_path": str(prof_file),
        "rust_validation": {
            "valid": rust_check["valid"],
            "abi_version": rust_check["abi_version"],
            "clamp_notes": rust_check["clamp_notes"],
            "rust_explain": rust_check["rust_explain"],
        },
        "instance_dir": str(target_dir),
        "readiness": readiness,
        "authorization": auth,
        "game_cmd": game_cmd,
        "ai_cmd": ai_cmd,
        "ai_env_overrides": ai_env_overrides,
        "baseline_opponent": baseline_opponent,
        "bridge_commands": {
            "start_gold": start_gold_cmd,
            "match_setup": match_cmd,
        },
        "safety": {
            "balance_configs_readonly": True,
            "clear_befehl_before_launch": True,
            "require_no_vorn_txt": True,
            "remove_vorn_requested": bool(remove_vorn),
            "pid_isolation": "spawned_child_only",
            "forbid_image_kill": True,
            "window_mode": "SW_SHOWNOACTIVATE",
        },
    }


def _wait_for_log_needles(
    log_path: Path,
    needles: Sequence[str],
    proc: subprocess.Popen[Any],
    *,
    timeout_s: float = BOOT_LOG_TIMEOUT_S,
) -> bool:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            return False
        if log_path.is_file():
            txt = log_path.read_text(encoding="utf-8", errors="replace")
            if all(needle in txt for needle in needles):
                return True
        time.sleep(LOG_POLL_INTERVAL_S)
    return False


def _read_eye_json_safe(eye_path: Path) -> dict[str, Any] | None:
    try:
        doc = json.loads(eye_path.read_text(encoding="utf-8"))
        return doc if isinstance(doc, dict) else None
    except (OSError, ValueError):
        return None


def run_setup(
    setup_id: int,
    profile_path: Path | str,
    *,
    dry_run: bool = False,
    max_ticks: int = DEFAULT_MAX_TICKS,
    round_index: int = 0,
    seed: int | None = None,
    inst_dir: Path | None = None,
    permit_path: Path | None = None,
    authorized_note: str | None = None,
    remove_vorn: bool = False,
    council_dir: Path | str | None = None,
    match_timeout_s: float = DEFAULT_MATCH_TIMEOUT_S,
) -> dict[str, Any]:
    """Execute one council setup live, or return the validated launch plan under `--dry-run`."""
    plan = build_setup_launch_plan(
        setup_id,
        profile_path,
        max_ticks=max_ticks,
        round_index=round_index,
        seed=seed,
        inst_dir=inst_dir,
        permit_path=permit_path,
        authorized_note=authorized_note,
        remove_vorn=remove_vorn,
    )

    if dry_run:
        return {"dry_run": True, "launched": False, "plan": plan}

    readiness = plan["readiness"]
    if not readiness["ok"]:
        raise RuntimeError(
            "Instance readiness check failed before launch: " + "; ".join(readiness["errors"])
        )

    target_dir = Path(plan["instance_dir"])
    bridge_dir = target_dir / "ucp" / "villagestudio"
    vorn_path = bridge_dir / "vorn.txt"
    if vorn_path.is_file():
        if remove_vorn:
            vorn_path.unlink()
        else:
            raise RuntimeError(
                f"Refusing unattended launch while {vorn_path} is present (would steal window "
                "focus). Remove vorn.txt or pass --remove-vorn."
            )

    auth = plan["authorization"]
    if not auth["authorized"]:
        raise RuntimeError(
            "Refusing live launch without valid partie_freigabe.json permit or explicit "
            "--authorized note."
        )

    eff_council_dir = Path(council_dir) if council_dir is not None else DEFAULT_COUNCIL_DIR
    append_authorization_audit(
        eff_council_dir,
        {
            "action": "run_setup_live",
            "setup_id": setup_id,
            "balance": plan["setup"]["balance"],
            "start_gold": plan["setup"]["start_gold"],
            "map_name": plan["map_name"],
            "profile_id": plan["profile_id"],
            "authorized_note": auth["explicit_authorized_note"],
            "permit_valid": auth["permit_valid"],
        },
    )

    hashes_before = snapshot_balance_config_hashes(target_dir)
    befehl_path = bridge_dir / "befehl.json"
    eye_path = bridge_dir / "eye.json"
    reply_log_path = bridge_dir / "antwort.log"
    log_path = target_dir / "ucp3.log"
    err_log_path = target_dir / "ucp3-error-log.log"

    # Remove stale logs/snapshots BEFORE spawning so readiness checks only inspect THIS launch.
    for stale in (log_path, err_log_path, eye_path, reply_log_path, bridge_dir / "seats.txt"):
        if stale.exists():
            try:
                stale.unlink()
            except OSError:
                pass
    # Reset befehl.json to `{}` BEFORE spawning so Stronghold Crusader never freezes on Tick 0.
    befehl_path.write_text("{}", encoding="ascii")

    run_log_dir = eff_council_dir / "live_runs" / f"setup_{setup_id:02d}_{plan['profile_id']}"
    run_log_dir.mkdir(parents=True, exist_ok=True)
    ai_stdout_path = run_log_dir / "ai_stdout.log"

    game_proc: subprocess.Popen[Any] | None = None
    ai_proc: subprocess.Popen[Any] | None = None
    ai_stdout_fp: Any = None
    channel: Any = None
    prev_env = {k: os.environ.get(k) for k in ("SHC_SPIELORDNER", "START_CHECK_FOLDER")}

    try:
        os.environ["SHC_SPIELORDNER"] = str(target_dir)
        os.environ["START_CHECK_FOLDER"] = str(target_dir)
        src_dir = str(REPO_ROOT / "src")
        if src_dir not in sys.path:
            sys.path.insert(0, src_dir)
        from selfaware.game.ucp import shc

        channel = shc.share_channel()
        # Do NOT pass SW_SHOWNOACTIVATE: DirectX11.1 + graphicsApiReplacer needs normal window
        # creation to pump renderBltAndFlip; init.lua's fensterNachHinten() pushes it to back
        # on Frame 1 because vorn.txt is absent.
        game_proc = subprocess.Popen(
            plan["game_cmd"],
            cwd=str(target_dir),
        )
        if not _wait_for_log_needles(
            log_path,
            ("villagestudio aktiv", "Applied AI Options"),
            game_proc,
            timeout_s=BOOT_LOG_TIMEOUT_S,
        ):
            raise RuntimeError(f"Stronghold Crusader did not boot bridge (rc={game_proc.poll()})")
        time.sleep(MENU_SETTLE_MEDIUM_S)

        # Wait until the game's main command loop answers PEEK (after UCP plugins finish loading)
        boot_ready_deadline = time.monotonic() + BOOT_LOG_TIMEOUT_S
        z_boot: dict[str, Any] = {}
        while time.monotonic() < boot_ready_deadline:
            if game_proc.poll() is not None:
                raise RuntimeError(
                    f"Stronghold Crusader exited during boot (rc={game_proc.poll()})"
                )
            z_boot = shc.zustand()
            if z_boot.get("antwortet"):
                break
            time.sleep(LOG_POLL_INTERVAL_S)
        if not z_boot.get("antwortet"):
            raise RuntimeError(f"Stronghold Crusader bridge did not answer PEEK: {z_boot}")
        if z_boot.get("ansicht") != shc.HAUPTMENUE:
            shc.menue()
            time.sleep(MENU_SETTLE_MEDIUM_S)

        ai_env = {
            **os.environ,
            **plan["ai_env_overrides"],
            "SAMURAI_LOGS": str(run_log_dir.resolve()),
        }
        ai_stdout_fp = ai_stdout_path.open("w", encoding="utf-8", errors="replace")
        ai_proc = subprocess.Popen(
            [*plan["ai_cmd"], "--quiet"],
            cwd=str(REPO_ROOT),
            env=ai_env,
            stdout=ai_stdout_fp,
            stderr=subprocess.STDOUT,
        )

        # If explicitly authorized via --authorized (and no valid pre-existing permit file),
        # write a single-use startsperre permit for this exact setup so startsperre.py records
        # and consumes it atomically on the match_setup command.
        if auth.get("explicit_authorized_note") and not auth.get("permit_valid"):
            permit_target = Path(auth["permit_path"])
            permit_target.parent.mkdir(parents=True, exist_ok=True)
            permit_payload = {
                "zeit": datetime.datetime.now().strftime("%d.%m.%Y %H:%M"),
                "daniel": str(auth["explicit_authorized_note"]),
                "weg": "befehl",
                "aufstellung": {
                    "setup_id": setup_id,
                    "karte": plan["map_name"],
                    "balance": plan["setup"]["balance"],
                    "start_gold": plan["setup"]["start_gold"],
                    "profile_id": plan["profile_id"],
                },
                "verbraucht": False,
            }
            permit_target.write_text(
                json.dumps(permit_payload, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )

        shc.senden([{"tempo": START_TEMPO}])
        shc.senden([{"kreuzzug": 2}])
        shc.until_screen(shc.LOBBY)
        shc.senden([{"knopf": "LobbyMenu_SkirmishTypeAndBalance", "nr": 1}])
        shc.senden([plan["bridge_commands"]["start_gold"]])
        match_reply = shc.senden([plan["bridge_commands"]["match_setup"]])
        blocked = [
            line
            for line in (match_reply or ())
            if "STARTSPERRE:" in str(line) and "jetzt verbraucht" not in str(line)
        ]
        if blocked:
            raise RuntimeError("Match launch blocked by startsperre: " + " | ".join(blocked))

        expected_seed = plan["bridge_commands"]["match_setup"]["saat"]["partie"]
        primary_slot = plan["setup"]["contender_seats"][0]
        peak_army = 0
        peak_euro = 0
        gold_samples: list[int] = []
        last_snap: dict[str, Any] | None = None
        tempo_raised = False
        deadline = time.monotonic() + match_timeout_s

        while time.monotonic() < deadline:
            if game_proc.poll() is not None:
                break
            snap = _read_eye_json_safe(eye_path)
            if (
                snap
                and snap.get("view") == 14
                and snap.get("seed") == expected_seed
                and int(snap.get("tick", 0)) >= 1
            ):
                last_snap = snap
                tick = int(snap["tick"])
                players = _index_eye_players(snap)
                if primary_slot in players:
                    prow = players[primary_slot]
                    peak_army = max(peak_army, int(prow.get("army", 0)))
                    gold_samples.append(_extract_player_gold(prow))
                u_counts = _parse_owner_type_counts(snap.get("units"))
                euro_now = sum(u_counts.get((primary_slot, ut), 0) for ut in EURO_BARRACKS_UNIT_IDS)
                peak_euro = max(peak_euro, euro_now)

                if not tempo_raised and tick >= 10:
                    shc.senden([{"tempo": DEFAULT_LIVE_TEMPO}])
                    tempo_raised = True
                if snap.get("game_over") or tick >= max_ticks:
                    break
            time.sleep(EYE_POLL_EARLY_S if last_snap is None else EYE_POLL_RUNNING_S)

        telemetry = {
            "peak_army": peak_army,
            "peak_euro_troops": peak_euro,
            "mean_idle_gold": (sum(gold_samples) / len(gold_samples)) if gold_samples else 0.0,
        }
        scorecard = (
            compute_live_scorecard(last_snap, slot=primary_slot, telemetry=telemetry).to_dict()
            if last_snap is not None
            else None
        )
        ucp_lines = (
            len(log_path.read_text(encoding="utf-8", errors="replace").splitlines())
            if log_path.is_file()
            else 0
        )
        reply_lines = (
            len(reply_log_path.read_text(encoding="utf-8", errors="replace").splitlines())
            if reply_log_path.is_file()
            else 0
        )
        if last_snap is not None:
            (run_log_dir / "final_eye.json").write_text(
                json.dumps(last_snap, indent=2), encoding="utf-8"
            )
        result_doc = {
            "dry_run": False,
            "launched": True,
            "spawned_game_pid": game_proc.pid,
            "setup_id": setup_id,
            "profile_id": plan["profile_id"],
            "scorecard": scorecard,
            "run_log_dir": str(run_log_dir),
            "ipc_metrics": {"ucp3_log_lines": ucp_lines, "antwort_log_lines": reply_lines},
            "balance_configs_unchanged": (
                snapshot_balance_config_hashes(target_dir) == hashes_before
            ),
        }
        (run_log_dir / "result.json").write_text(json.dumps(result_doc, indent=2), encoding="utf-8")
        return result_doc
    finally:
        safe_terminate_spawned_process(ai_proc, timeout_s=AI_STOP_TIMEOUT_S)
        if ai_stdout_fp is not None:
            try:
                ai_stdout_fp.close()
            except OSError:
                pass
        if game_proc is not None and game_proc.poll() is None:
            try:
                from selfaware.game.ucp import shc

                shc.menue()
                time.sleep(MENU_SETTLE_SHORT_S)
            except Exception:
                pass
        if channel is not None:
            try:
                channel.freigeben()
            except Exception:
                pass
        safe_terminate_spawned_process(game_proc, timeout_s=PROCESS_TERMINATE_TIMEOUT_S)
        try:
            befehl_path.write_text("{}", encoding="ascii")
        except OSError:
            pass
        for key, prev_val in prev_env.items():
            if prev_val is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = prev_val


# ---------------------------------------------------------------------------
# 6. CLI Entrypoint
# ---------------------------------------------------------------------------


def _format_setups_table(round_index: int = 0) -> str:
    map_check = verify_council_maps()
    lines = [
        f"20-Setup Live Test Council (round={round_index}, "
        f"tournament_pool={map_check['tournament_pool_size']} maps, "
        f"maps_verified={map_check['ok']})",
        "",
        "| ID | Format | Balance | Gold | Map | Team 1 (Contenders) | Team 2 (Opponents) |",
        "|---:|---|---|---:|---|---|---|",
    ]
    for s in COUNCIL_SETUPS:
        eff_map = rotate_tournament_map(s, round_index)
        t1 = f"{len(s.contender_seats)}x Contender (s{','.join(map(str, s.contender_seats))})"
        t2 = " + ".join(s.opponents)
        crown = " [CROWN]" if s.crown_benchmark else ""
        lines.append(
            f"| {s.setup_id:2d} | {s.match_format} | {s.balance:9s} | {s.start_gold:5d} | "
            f"{eff_map} | {t1} | {t2}{crown} |"
        )
    if not map_check["ok"]:
        lines.append("")
        lines.append(f"MISSING MAPS: {map_check['missing_by_balance']}")
    return "\n".join(lines)


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="live_council.py",
        description="20-Setup Live Council & Evolutionary 16-Contender League Tool",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_list = sub.add_parser("list-setups", help="List all 20 council setups & verify map files")
    p_list.add_argument("--round", type=int, default=0, help="Tournament map rotation round index")
    p_list.add_argument("--json", action="store_true", help="Output machine-readable JSON")

    p_seed = sub.add_parser(
        "seed-gen", help="Seed 16 diverse, Rust-validated ai.json v2 contenders"
    )
    p_seed.add_argument("--gen", type=int, default=0, help="Generation index to seed (default 0)")
    p_seed.add_argument("--council-dir", type=Path, default=DEFAULT_COUNCIL_DIR)
    p_seed.add_argument("--seed", type=int, default=20270102)
    p_seed.add_argument("--json", action="store_true")

    p_run = sub.add_parser("run-setup", help="Run one council setup (or validate with --dry-run)")
    p_run.add_argument("--setup", type=int, required=True, help="Council setup ID (1..20)")
    p_run.add_argument("--profile", type=Path, required=True, help="Path to contender ai.json v2")
    p_run.add_argument("--dry-run", action="store_true", help="Validate plan without launching exe")
    p_run.add_argument("--max-ticks", type=int, default=DEFAULT_MAX_TICKS)
    p_run.add_argument("--round", type=int, default=0)
    p_run.add_argument("--seed", type=int, default=None)
    p_run.add_argument("--authorized", type=str, default=None, help="Explicit user approval note")
    p_run.add_argument("--remove-vorn", action="store_true", help="Delete vorn.txt before live run")
    p_run.add_argument("--council-dir", type=Path, default=DEFAULT_COUNCIL_DIR)
    p_run.add_argument("--json", action="store_true")

    p_score = sub.add_parser("score-eye", help="Compute 8-Metric Live Scorecard for an eye.json")
    p_score.add_argument("--eye", type=Path, required=True, help="Path to eye.json snapshot")
    p_score.add_argument("--slot", type=int, default=None, help="Player slot (1..8)")
    p_score.add_argument("--telemetry", type=Path, default=None, help="Optional AI telemetry JSON")
    p_score.add_argument("--json", action="store_true")

    p_evolve = sub.add_parser("evolve", help="Rank gen N, keep Top 8, drop Bottom 8, spawn gen N+1")
    p_evolve.add_argument("--gen", type=int, required=True, help="Source generation index N")
    p_evolve.add_argument("--children-per-survivor", type=int, default=2)
    p_evolve.add_argument("--keep-top", type=int, default=8)
    p_evolve.add_argument(
        "--top-elites",
        type=int,
        default=None,
        help="Optional elite parent count (e.g., 4 keeps 8 survivors + 2 children per Top-4 elite)",
    )
    p_evolve.add_argument("--sigma", type=float, default=0.16)
    p_evolve.add_argument("--seed", type=int, default=None)
    p_evolve.add_argument("--council-dir", type=Path, default=DEFAULT_COUNCIL_DIR)
    p_evolve.add_argument("--dry-run", action="store_true")
    p_evolve.add_argument("--json", action="store_true")

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)

    if args.command == "list-setups":
        map_check = verify_council_maps()
        if args.json:
            payload = {
                "round": args.round,
                "maps_verified": map_check,
                "setups": [
                    {**asdict(s), "resolved_map": rotate_tournament_map(s, args.round)}
                    for s in COUNCIL_SETUPS
                ],
            }
            print(json.dumps(payload, indent=2))
        else:
            print(_format_setups_table(args.round))
        return 0 if map_check["ok"] else 1

    if args.command == "seed-gen":
        result = seed_generation(args.council_dir, gen=args.gen, seed=args.seed)
        if args.json:
            print(json.dumps(result, indent=2))
        else:
            print(
                f"Seeded Generation {result['generation']:03d}: "
                f"{result['contender_count']} contenders in {result['gen_dir']} "
                f"(diversity={result['mean_pairwise_diversity']:.4f})"
            )
        return 0

    if args.command == "run-setup":
        result = run_setup(
            args.setup,
            args.profile,
            dry_run=args.dry_run,
            max_ticks=args.max_ticks,
            round_index=args.round,
            seed=args.seed,
            authorized_note=args.authorized,
            remove_vorn=args.remove_vorn,
            council_dir=args.council_dir,
        )
        print(json.dumps(result, indent=2))
        return 0

    if args.command == "score-eye":
        card = score_eye_file(args.eye, slot=args.slot, telemetry_path=args.telemetry)
        if args.json:
            print(json.dumps(card.to_dict(), indent=2))
        else:
            print(format_scorecard_table(card))
        return 0

    if args.command == "evolve":
        summary = advance_generation(
            args.council_dir,
            gen=args.gen,
            children_per_survivor=args.children_per_survivor,
            keep_top=args.keep_top,
            top_elites=args.top_elites,
            mutation_sigma=args.sigma,
            rng_seed=args.seed,
            dry_run=args.dry_run,
        )
        if args.json:
            print(json.dumps(summary, indent=2))
        else:
            print(
                f"Evolved gen_{summary['generation']:03d} -> gen_{summary['next_generation']:03d} "
                f"({summary['evaluation_mode']}): kept {len(summary['survivors'])}, "
                f"dropped {len(summary['dropped'])}, spawned {len(summary['children_generated'])} "
                f"children. Leaderboard: {summary['leaderboard_md']}"
            )
        return 0

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
