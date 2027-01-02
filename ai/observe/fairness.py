"""Executable fairness profiles compiling catalog rules F1-F12.

Grounded in `ai/catalog/fairness.json`:
- F1: Human-triggerable actions at arbitrary cadence (capped in `handicap_human_apm`).
- F2: Everything a human player can see may be read every tick.
- F3: Game mechanics knowledge (ranges, damage, walk times, placement) is allowed.
- F4: Human-legal orders including unit stacking & watchtower overfill (>5 men).
- F5: Game mutation (setting prices, spawning gold/units, free buildings) is forbidden.
- F6: Hidden opponent state (foreign goods/gold/taxes/popularity/unit targets) is forbidden.
- F7: Hidden mechanics may be researched; enabling each is an explicit per-AI switch.
- F8: Computer-AI internal rules are allowed ONLY against `shc_ai` seats, NEVER humans or SamurAI.
- F9: Enemy assassins are visible ONLY within 20 tiles of an own soldier/lord or while fighting.
- F10: RNG pointer reading for shot foresight (legacy SamurAI switch; OFF in fair profiles).
- F11: Mouse-only limits (apart from F4 watchtower) are respected unless explicitly allowed.
- F12: Any lord's remaining health may be read at every look (visible by hovering in-game).
"""

from __future__ import annotations

import json
import os
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from types import MappingProxyType

FAIRNESS_CATALOG_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "catalog",
    "fairness.json",
)

ALL_RULE_IDS: tuple[str, ...] = (
    "F1",
    "F2",
    "F3",
    "F4",
    "F5",
    "F6",
    "F7",
    "F8",
    "F9",
    "F10",
    "F11",
    "F12",
)

# Seat kinds recognized by the L0 fairness gate.
SEAT_KIND_HUMAN = "human"
SEAT_KIND_SAMURAI = "samurai"
SEAT_KIND_SHC_AI = "shc_ai"
VALID_SEAT_KINDS: frozenset[str] = frozenset({SEAT_KIND_HUMAN, SEAT_KIND_SAMURAI, SEAT_KIND_SHC_AI})

# Abilities / tactics gated by F8 (computer-AI rules only) or F10 (RNG pointer).
COMPUTER_AI_GATED_ABILITIES: frozenset[str] = frozenset(
    {
        "mil.freeze_ai",
        "mil.read_opponent_raids",
        "mis.waves",
        "opp.computer_ai",
    }
)
COMPUTER_AI_GATED_TACTICS: frozenset[str] = frozenset(
    {
        "mil.freeze_computer",
        "mil.ambush_ai_raid",
        "mis.read_waves",
        "odd.use_computer_rules",
    }
)
RNG_GATED_ABILITIES: frozenset[str] = frozenset({"odd.chance"})
RNG_GATED_TACTICS: frozenset[str] = frozenset({"odd.shots_as_range_rng"})

_CATALOG_CACHE: dict[str, Mapping[str, dict[str, object]]] = {}


def load_fairness_catalog(path: str | None = None) -> Mapping[str, dict[str, object]]:
    """Load `ai/catalog/fairness.json` once and return an immutable rule_id -> entry map."""
    resolved = os.path.abspath(path or FAIRNESS_CATALOG_PATH)
    cached = _CATALOG_CACHE.get(resolved)
    if cached is not None:
        return cached
    with open(resolved, encoding="utf-8") as handle:
        raw = json.load(handle)
    by_id = {entry["id"]: dict(entry) for entry in raw.get("rules", ())}
    frozen = MappingProxyType(by_id)
    _CATALOG_CACHE[resolved] = frozen
    return frozen


@dataclass(frozen=True)
class FairnessProfile:
    """Compiled, immutable executable fairness contract for one seat."""

    name: str
    rules: frozenset[str]
    allow_every_tick_micro: bool
    max_actions_per_second: float | None
    decision_interval_ticks: int
    allow_screen_reads: bool
    allow_mechanics_knowledge: bool
    allow_tower_overfill_watchtower: bool
    forbid_game_mutation: bool
    forbid_hidden_opponent_state: bool
    allow_computer_ai_rules: bool
    enforce_assassin_sight_rule: bool
    allow_rng_pointer_read: bool
    respect_mouse_limits_by_default: bool
    allow_enemy_lord_health: bool

    def has_rule(self, rule_id: str) -> bool:
        """Return whether rule `rule_id` (e.g. 'F8') is active in this profile."""
        return rule_id in self.rules

    def allows_computer_rules_against(self, seat_kind: str) -> bool:
        """F8: computer-AI internal rules are ONLY allowed against `shc_ai` seats.

        Against `human` and `samurai` seats this MUST ALWAYS return False even when
        F8 is enabled in the profile.
        """
        if seat_kind not in VALID_SEAT_KINDS:
            return False
        return self.allow_computer_ai_rules and seat_kind == SEAT_KIND_SHC_AI

    def allows_ability(self, ability_id: str, opponent_seat_kind: str | None = None) -> bool:
        """Check whether an ability is permitted under this fairness profile."""
        if ability_id in RNG_GATED_ABILITIES and not self.allow_rng_pointer_read:
            return False
        if ability_id in COMPUTER_AI_GATED_ABILITIES:
            if opponent_seat_kind is None:
                return self.allow_computer_ai_rules
            return self.allows_computer_rules_against(opponent_seat_kind)
        return True

    def allows_tactic(self, tactic_id: str, opponent_seat_kind: str | None = None) -> bool:
        """Check whether a tactic is permitted under this fairness profile."""
        if tactic_id in RNG_GATED_TACTICS and not self.allow_rng_pointer_read:
            return False
        if tactic_id in COMPUTER_AI_GATED_TACTICS:
            if opponent_seat_kind is None:
                return self.allow_computer_ai_rules
            return self.allows_computer_rules_against(opponent_seat_kind)
        return True

    def check_conflicts(
        self,
        *,
        abilities: Iterable[str] | str = "all",
        tactics: Iterable[str] = (),
        opponent_seat_kinds: Mapping[int, str] | None = None,
    ) -> tuple[str, ...]:
        """Return human-readable conflict diagnostics between fairness and requested abilities/tactics.

        Note: `abilities == "all"` means "all abilities permitted by the active fairness profile"
        and does not raise conflicts on its own; explicitly naming a forbidden ability or tactic
        produces a conflict entry.
        """
        conflicts: list[str] = []
        if not self.forbid_game_mutation:
            conflicts.append("F5 violated: game mutation cannot be enabled in fair play")
        if not self.forbid_hidden_opponent_state:
            conflicts.append("F6 violated: hidden opponent state cannot be enabled in fair play")

        explicit_abilities = () if abilities == "all" else tuple(abilities)
        for ability in explicit_abilities:
            if ability in RNG_GATED_ABILITIES and not self.allow_rng_pointer_read:
                conflicts.append(
                    f"Ability '{ability}' requires F10 (RNG pointer), forbidden by profile '{self.name}'"
                )
            if ability in COMPUTER_AI_GATED_ABILITIES and not self.allow_computer_ai_rules:
                conflicts.append(
                    f"Ability '{ability}' requires F8 (computer-AI rules), forbidden by profile '{self.name}'"
                )
            elif (
                ability in COMPUTER_AI_GATED_ABILITIES
                and opponent_seat_kinds
                and not any(
                    self.allows_computer_rules_against(kind)
                    for kind in opponent_seat_kinds.values()
                )
            ):
                conflicts.append(f"Ability '{ability}' (F8) has no eligible shc_ai opponent seats")

        for tactic in tactics:
            if tactic in RNG_GATED_TACTICS and not self.allow_rng_pointer_read:
                conflicts.append(
                    f"Tactic '{tactic}' requires F10 (RNG pointer), forbidden by profile '{self.name}'"
                )
            if tactic in COMPUTER_AI_GATED_TACTICS and not self.allow_computer_ai_rules:
                conflicts.append(
                    f"Tactic '{tactic}' requires F8 (computer-AI rules), forbidden by profile '{self.name}'"
                )
            elif (
                tactic in COMPUTER_AI_GATED_TACTICS
                and opponent_seat_kinds
                and not any(
                    self.allows_computer_rules_against(kind)
                    for kind in opponent_seat_kinds.values()
                )
            ):
                conflicts.append(
                    f"Tactic '{tactic}' (F8) is disabled because no opponent is an shc_ai seat"
                )

        return tuple(conflicts)


def _compile_profile(
    name: str,
    rules: Iterable[str],
    *,
    allow_every_tick_micro: bool,
    max_actions_per_second: float | None,
    decision_interval_ticks: int,
    allow_computer_ai_rules: bool,
    allow_rng_pointer_read: bool,
) -> FairnessProfile:
    rule_set = frozenset(rules)
    unknown = rule_set - frozenset(ALL_RULE_IDS)
    if unknown:
        raise ValueError(f"Unknown fairness rules for '{name}': {sorted(unknown)}")
    return FairnessProfile(
        name=name,
        rules=rule_set,
        allow_every_tick_micro=allow_every_tick_micro,
        max_actions_per_second=max_actions_per_second,
        decision_interval_ticks=decision_interval_ticks,
        allow_screen_reads="F2" in rule_set,
        allow_mechanics_knowledge="F3" in rule_set,
        allow_tower_overfill_watchtower="F4" in rule_set,
        forbid_game_mutation="F5" in rule_set,
        forbid_hidden_opponent_state="F6" in rule_set,
        allow_computer_ai_rules=allow_computer_ai_rules and ("F8" in rule_set),
        enforce_assassin_sight_rule="F9" in rule_set,
        allow_rng_pointer_read=allow_rng_pointer_read and ("F10" in rule_set),
        respect_mouse_limits_by_default="F11" in rule_set,
        allow_enemy_lord_health="F12" in rule_set,
    )


FAIRNESS_PROFILES: Mapping[str, FairnessProfile] = MappingProxyType(
    {
        # Strict human parity: no F8 computer-AI rules, no F10 RNG pointer, full F6/F9 stripping.
        "fair_human_strict": _compile_profile(
            "fair_human_strict",
            ("F1", "F2", "F3", "F4", "F5", "F6", "F7", "F9", "F11", "F12"),
            allow_every_tick_micro=True,
            max_actions_per_second=None,
            decision_interval_ticks=1,
            allow_computer_ai_rules=False,
            allow_rng_pointer_read=False,
        ),
        # Fair vs vanilla/modded SHC AI: enables F8 strictly against `shc_ai` seats; no F10 RNG.
        "fair_vs_shc_ai": _compile_profile(
            "fair_vs_shc_ai",
            ("F1", "F2", "F3", "F4", "F5", "F6", "F7", "F8", "F9", "F11", "F12"),
            allow_every_tick_micro=True,
            max_actions_per_second=None,
            decision_interval_ticks=1,
            allow_computer_ai_rules=True,
            allow_rng_pointer_read=False,
        ),
        # Daniel's legacy SamurAI contract: F1-F12 including F8 (vs SHC AI only) and F10 RNG foresight.
        "samurai_daniel_legacy": _compile_profile(
            "samurai_daniel_legacy",
            ALL_RULE_IDS,
            allow_every_tick_micro=True,
            max_actions_per_second=None,
            decision_interval_ticks=1,
            allow_computer_ai_rules=True,
            allow_rng_pointer_read=True,
        ),
        # Human-paced APM handicap: same strict information boundary as `fair_human_strict`,
        # plus explicit action-rate and decision-interval caps.
        "handicap_human_apm": _compile_profile(
            "handicap_human_apm",
            ("F2", "F3", "F4", "F5", "F6", "F7", "F9", "F11", "F12"),
            allow_every_tick_micro=False,
            max_actions_per_second=4.0,
            decision_interval_ticks=20,
            allow_computer_ai_rules=False,
            allow_rng_pointer_read=False,
        ),
    }
)


def get_fairness_profile(name: str) -> FairnessProfile:
    """Look up a compiled `FairnessProfile` by canonical name."""
    try:
        return FAIRNESS_PROFILES[name]
    except KeyError as exc:
        raise ValueError(
            f"Unknown fairness_profile '{name}'; expected one of {sorted(FAIRNESS_PROFILES)}"
        ) from exc
