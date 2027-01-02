"""Strictly fair multi-balance, multi-gold match schedule generators.

Enforces three strict experimental-design invariants:
1. **1v1 & 2v2 Paired Corner Swaps**: every `(matchup, map, gold, balance)` produces
   a 2-match block sharing `block_id` with corners strictly swapped (`0 <-> 1` or
   `(0, 1) <-> (2, 3)`), neutralizing map-corner asymmetry.
2. **4p FFA Cyclic Latin Squares**: every 4-player tuple produces a 4-match block
   sharing `block_id` where rotation `r in 0..3` assigns `player[(i + r) % 4]` to
   corner `i`, guaranteeing every player starts in every corner `{0, 1, 2, 3}` once.
3. **Selection vs Holdout Separation**: strictly disjoint map pools and seed ranges
   so held-out verification never reuses selection maps or seeds (Marjapussi
   EVALUATION.md & AoT fair-bench hygiene).
"""

from __future__ import annotations

import hashlib
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass

GOLD_TIERS: tuple[int, ...] = (0, 2000, 3000, 10000)
BALANCES: tuple[str, ...] = ("vanilla", "ascension")
SUPPORTED_MODES: tuple[str, ...] = ("1v1", "2v2", "ffa4")
SUPPORTED_SPLITS: tuple[str, ...] = ("selection", "holdout")

SELECTION_MAPS_1V1: tuple[str, ...] = ("Green Haven.map", "Arnon River.map")
HOLDOUT_MAPS_1V1: tuple[str, ...] = ("Great Euphrates.map", "Dunes of Nicaea.map")

SELECTION_MAPS_4P: tuple[str, ...] = ("Drawn and Quartered.map", "Lakes of Konya.map")
HOLDOUT_MAPS_4P: tuple[str, ...] = ("Flood plains of Jordan.map", "Litani and Jordan.map")


def validate_modes(modes: Sequence[str]) -> tuple[str, ...]:
    """Validate and deduplicate requested league modes, failing loudly on unsupported modes."""
    if isinstance(modes, str):
        raw_list = [m.strip() for m in modes.split(",") if m.strip()]
    else:
        raw_list = [str(m).strip() for m in modes if str(m).strip()]
    if not raw_list:
        raise ValueError(
            f"At least one league mode is required; supported modes: {SUPPORTED_MODES}"
        )
    valid: list[str] = []
    invalid: list[str] = []
    for raw_m in raw_list:
        norm = raw_m.lower()
        if norm not in SUPPORTED_MODES:
            invalid.append(raw_m)
        elif norm not in valid:
            valid.append(norm)
    if invalid:
        raise ValueError(
            f"Unsupported league mode(s): {invalid}; supported modes are {SUPPORTED_MODES}"
        )
    return tuple(valid)


def validate_split(split: str) -> str:
    """Validate evaluation split (`'selection'` or `'holdout'`)."""
    norm = str(split).strip().lower()
    if norm not in SUPPORTED_SPLITS:
        raise ValueError(f"Unsupported split {split!r}; expected one of {SUPPORTED_SPLITS}")
    return norm


@dataclass(frozen=True)
class SeatAssignment:
    slot: int
    team: int
    agent_id: str
    corner: int


@dataclass(frozen=True)
class MatchSpec:
    match_id: str
    block_id: str
    mode: str  # "1v1" | "2v2" | "ffa4"
    balance: str  # "vanilla" | "ascension"
    start_gold: int
    map_name: str
    split: str  # "selection" | "holdout"
    seed: int
    seats: tuple[SeatAssignment, ...]
    ausgleich: int = 3  # 3 == noAdvantage
    freeze_learning: bool = True
    parent_block_id: str = ""
    attempt_id: str = ""

    @property
    def effective_parent_block_id(self) -> str:
        return self.parent_block_id or self.block_id

    def agents(self) -> tuple[str, ...]:
        return tuple(s.agent_id for s in self.seats)


def _deterministic_seed(split: str, index: int, balance: str, start_gold: int) -> int:
    split_base = 100_000 if split == "selection" else 50_000_000
    bal_offset = 0 if balance == "vanilla" else 10_000_000
    return split_base + bal_offset + int(start_gold) + index * 97


def _deterministic_attempt_id(match_id: str, seed: int) -> str:
    """Derive a deterministic, unique attempt identifier per scheduled leg."""
    tag = hashlib.sha256(f"attempt:{match_id}:{int(seed)}".encode()).hexdigest()[:8]
    return f"{match_id}:{tag}"


def generate_1v1_paired_swaps(
    matchups: Sequence[tuple[str, str]],
    *,
    maps: Sequence[str] = SELECTION_MAPS_1V1,
    gold_tiers: Sequence[int] = GOLD_TIERS,
    balances: Sequence[str] = BALANCES,
    split: str = "selection",
    block_prefix: str = "1v1",
    replicates: int = 1,
) -> list[MatchSpec]:
    """Generate 2-match paired corner-swap blocks for every 1v1 `(a, b)` matchup."""
    split = validate_split(split)
    if int(replicates) < 1:
        raise ValueError(f"replicates must be >= 1, got {replicates}")
    specs: list[MatchSpec] = []
    block_idx = 0
    for rep in range(int(replicates)):
        rep_tag = "" if rep == 0 else f":rep{rep}"
        for balance in balances:
            for gold in gold_tiers:
                for map_name in maps:
                    for agent_a, agent_b in matchups:
                        block_id = (
                            f"{block_prefix}:{split}:{balance}:{gold}:{block_idx:04d}{rep_tag}"
                        )
                        seed = _deterministic_seed(split, block_idx, balance, gold)
                        # Match 0: A at corner 0, B at corner 1
                        mid0 = f"{block_id}:m0"
                        specs.append(
                            MatchSpec(
                                match_id=mid0,
                                block_id=block_id,
                                parent_block_id=block_id,
                                mode="1v1",
                                balance=balance,
                                start_gold=int(gold),
                                map_name=map_name,
                                split=split,
                                seed=seed,
                                attempt_id=_deterministic_attempt_id(mid0, seed),
                                seats=(
                                    SeatAssignment(slot=1, team=1, agent_id=agent_a, corner=0),
                                    SeatAssignment(slot=2, team=2, agent_id=agent_b, corner=1),
                                ),
                            )
                        )
                        # Match 1: B at corner 0, A at corner 1 (paired swap, same seed)
                        mid1 = f"{block_id}:m1"
                        specs.append(
                            MatchSpec(
                                match_id=mid1,
                                block_id=block_id,
                                parent_block_id=block_id,
                                mode="1v1",
                                balance=balance,
                                start_gold=int(gold),
                                map_name=map_name,
                                split=split,
                                seed=seed,
                                attempt_id=_deterministic_attempt_id(mid1, seed),
                                seats=(
                                    SeatAssignment(slot=1, team=1, agent_id=agent_b, corner=0),
                                    SeatAssignment(slot=2, team=2, agent_id=agent_a, corner=1),
                                ),
                            )
                        )
                        block_idx += 1
    return specs


def generate_2v2_paired_swaps(
    team_matchups: Sequence[tuple[tuple[str, str], tuple[str, str]]],
    *,
    maps: Sequence[str] = SELECTION_MAPS_4P,
    gold_tiers: Sequence[int] = GOLD_TIERS,
    balances: Sequence[str] = BALANCES,
    split: str = "selection",
    block_prefix: str = "2v2",
) -> list[MatchSpec]:
    """Generate 2-match paired corner-swap blocks for 2v2 `((a1, a2), (b1, b2))` matchups."""
    specs: list[MatchSpec] = []
    block_idx = 0
    for balance in balances:
        for gold in gold_tiers:
            for map_name in maps:
                for (a1, a2), (b1, b2) in team_matchups:
                    block_id = f"{block_prefix}:{split}:{balance}:{gold}:{block_idx:04d}"
                    seed = _deterministic_seed(split, block_idx + 10_000, balance, gold)
                    # Match 0: Team A at corners (0, 1), Team B at corners (2, 3)
                    specs.append(
                        MatchSpec(
                            match_id=f"{block_id}:m0",
                            block_id=block_id,
                            mode="2v2",
                            balance=balance,
                            start_gold=int(gold),
                            map_name=map_name,
                            split=split,
                            seed=seed,
                            seats=(
                                SeatAssignment(slot=1, team=1, agent_id=a1, corner=0),
                                SeatAssignment(slot=2, team=1, agent_id=a2, corner=1),
                                SeatAssignment(slot=3, team=2, agent_id=b1, corner=2),
                                SeatAssignment(slot=4, team=2, agent_id=b2, corner=3),
                            ),
                        )
                    )
                    # Match 1: Team B at corners (0, 1), Team A at corners (2, 3)
                    specs.append(
                        MatchSpec(
                            match_id=f"{block_id}:m1",
                            block_id=block_id,
                            mode="2v2",
                            balance=balance,
                            start_gold=int(gold),
                            map_name=map_name,
                            split=split,
                            seed=seed,
                            seats=(
                                SeatAssignment(slot=1, team=1, agent_id=b1, corner=0),
                                SeatAssignment(slot=2, team=1, agent_id=b2, corner=1),
                                SeatAssignment(slot=3, team=2, agent_id=a1, corner=2),
                                SeatAssignment(slot=4, team=2, agent_id=a2, corner=3),
                            ),
                        )
                    )
                    block_idx += 1
    return specs


def generate_2v2_mirrored_blocks(
    team_matchups: Sequence[tuple[tuple[str, str], tuple[str, str]]],
    *,
    maps: Sequence[str] = SELECTION_MAPS_4P,
    gold_tiers: Sequence[int] = GOLD_TIERS,
    balances: Sequence[str] = BALANCES,
    split: str = "selection",
    block_prefix: str = "2v2m",
    replicates: int = 1,
) -> list[MatchSpec]:
    """Generate complete 4-game 2v2 mirrored parent blocks.

    Combines the standard 2-game team-side swap (`(a1, a2) vs (b1, b2)` and
    `(b1, b2) vs (a1, a2)`) with the mirrored within-team seating (`(a2, a1) vs
    (b2, b1)` and `(b2, b1) vs (a2, a1)`) under one shared `parent_block_id` and
    shared `seed`, guaranteeing every player starts in all 4 corners `{0, 1, 2, 3}`
    once while preserving 2-game corner-swap subblocks (`:sub0`, `:sub1`).
    """
    split = validate_split(split)
    if int(replicates) < 1:
        raise ValueError(f"replicates must be >= 1, got {replicates}")
    specs: list[MatchSpec] = []
    block_idx = 0
    for rep in range(int(replicates)):
        rep_tag = "" if rep == 0 else f":rep{rep}"
        for balance in balances:
            for gold in gold_tiers:
                for map_name in maps:
                    for (a1, a2), (b1, b2) in team_matchups:
                        parent_block_id = (
                            f"{block_prefix}:{split}:{balance}:{gold}:{block_idx:04d}{rep_tag}"
                        )
                        seed = _deterministic_seed(split, block_idx + 15_000, balance, gold)
                        seatings: tuple[tuple[str, str, tuple[str, str], tuple[str, str]], ...] = (
                            (f"{parent_block_id}:sub0", "m0", (a1, a2), (b1, b2)),
                            (f"{parent_block_id}:sub0", "m1", (b1, b2), (a1, a2)),
                            (f"{parent_block_id}:sub1", "m2", (a2, a1), (b2, b1)),
                            (f"{parent_block_id}:sub1", "m3", (b2, b1), (a2, a1)),
                        )
                        for sub_bid, m_tag, (t1_c0, t1_c1), (t2_c2, t2_c3) in seatings:
                            mid = f"{parent_block_id}:{m_tag}"
                            specs.append(
                                MatchSpec(
                                    match_id=mid,
                                    block_id=sub_bid,
                                    parent_block_id=parent_block_id,
                                    mode="2v2",
                                    balance=balance,
                                    start_gold=int(gold),
                                    map_name=map_name,
                                    split=split,
                                    seed=seed,
                                    attempt_id=_deterministic_attempt_id(mid, seed),
                                    seats=(
                                        SeatAssignment(slot=1, team=1, agent_id=t1_c0, corner=0),
                                        SeatAssignment(slot=2, team=1, agent_id=t1_c1, corner=1),
                                        SeatAssignment(slot=3, team=2, agent_id=t2_c2, corner=2),
                                        SeatAssignment(slot=4, team=2, agent_id=t2_c3, corner=3),
                                    ),
                                )
                            )
                        block_idx += 1
    return specs


def generate_ffa4_latin_squares(
    quartets: Sequence[tuple[str, str, str, str]],
    *,
    maps: Sequence[str] = SELECTION_MAPS_4P,
    gold_tiers: Sequence[int] = GOLD_TIERS,
    balances: Sequence[str] = BALANCES,
    split: str = "selection",
    block_prefix: str = "ffa4",
) -> list[MatchSpec]:
    """Generate 4-match cyclic Latin square blocks for 4-player FFA."""
    specs: list[MatchSpec] = []
    block_idx = 0
    for balance in balances:
        for gold in gold_tiers:
            for map_name in maps:
                for players in quartets:
                    if len(players) != 4 or len(set(players)) != 4:
                        raise ValueError(f"FFA4 quartet must contain 4 distinct agents: {players}")
                    block_id = f"{block_prefix}:{split}:{balance}:{gold}:{block_idx:04d}"
                    seed = _deterministic_seed(split, block_idx + 20_000, balance, gold)
                    for rot in range(4):
                        seats = tuple(
                            SeatAssignment(
                                slot=corner + 1,
                                team=corner + 1,
                                agent_id=players[(corner + rot) % 4],
                                corner=corner,
                            )
                            for corner in range(4)
                        )
                        specs.append(
                            MatchSpec(
                                match_id=f"{block_id}:r{rot}",
                                block_id=block_id,
                                mode="ffa4",
                                balance=balance,
                                start_gold=int(gold),
                                map_name=map_name,
                                split=split,
                                seed=seed,
                                seats=seats,
                            )
                        )
                    block_idx += 1
    return specs


# Three canonical base orders so every unordered pair of the 4 players occupies
# opposite corners `(0, 2)` / `(1, 3)` equally often across the 12-game parent block.
FFA4_THREE_ORDER_PERMS: tuple[tuple[int, int, int, int], ...] = (
    (0, 1, 2, 3),  # ABCD -> opposites {A,C}, {B,D}
    (0, 2, 1, 3),  # ACBD -> opposites {A,B}, {C,D}
    (0, 1, 3, 2),  # ABDC -> opposites {A,D}, {B,C}
)


def generate_ffa4_three_order_latin_squares(
    quartets: Sequence[tuple[str, str, str, str]],
    *,
    maps: Sequence[str] = SELECTION_MAPS_4P,
    gold_tiers: Sequence[int] = GOLD_TIERS,
    balances: Sequence[str] = BALANCES,
    split: str = "selection",
    block_prefix: str = "ffa4_3ord",
    replicates: int = 1,
) -> list[MatchSpec]:
    """Generate complete 12-game 3-order FFA4 parent blocks (`ABCD`, `ACBD`, `ABDC` x 4 rotations).

    A single 4-match cyclic rotation equalizes starting corners but freezes the
    opposite-corner rival pairing. Running all three base orders x 4 cyclic
    rotations under one shared `parent_block_id` and `seed` ensures every player
    occupies every corner `{0, 1, 2, 3}` 3 times AND every unordered rival pair
    is opposite-corner in exactly 4 of the 12 games (adjacent in 8 of 12).
    """
    split = validate_split(split)
    if int(replicates) < 1:
        raise ValueError(f"replicates must be >= 1, got {replicates}")
    specs: list[MatchSpec] = []
    block_idx = 0
    for rep in range(int(replicates)):
        rep_tag = "" if rep == 0 else f":rep{rep}"
        for balance in balances:
            for gold in gold_tiers:
                for map_name in maps:
                    for players in quartets:
                        if len(players) != 4 or len(set(players)) != 4:
                            raise ValueError(
                                f"FFA4 quartet must contain 4 distinct agents: {players}"
                            )
                        parent_block_id = (
                            f"{block_prefix}:{split}:{balance}:{gold}:{block_idx:04d}{rep_tag}"
                        )
                        seed = _deterministic_seed(split, block_idx + 25_000, balance, gold)
                        for ord_idx, perm in enumerate(FFA4_THREE_ORDER_PERMS):
                            ordered = tuple(players[i] for i in perm)
                            sub_bid = f"{parent_block_id}:ord{ord_idx}"
                            for rot in range(4):
                                seats = tuple(
                                    SeatAssignment(
                                        slot=corner + 1,
                                        team=corner + 1,
                                        agent_id=ordered[(corner + rot) % 4],
                                        corner=corner,
                                    )
                                    for corner in range(4)
                                )
                                mid = f"{parent_block_id}:o{ord_idx}:r{rot}"
                                specs.append(
                                    MatchSpec(
                                        match_id=mid,
                                        block_id=sub_bid,
                                        parent_block_id=parent_block_id,
                                        mode="ffa4",
                                        balance=balance,
                                        start_gold=int(gold),
                                        map_name=map_name,
                                        split=split,
                                        seed=seed,
                                        attempt_id=_deterministic_attempt_id(mid, seed),
                                        seats=seats,
                                    )
                                )
                        block_idx += 1
    return specs


EXPECTED_PARENT_BLOCK_SIZE: dict[str, int] = {
    "1v1": 2,
    "2v2": 4,
    "ffa4": 12,
}


def validate_parent_block_fairness(
    matches: Sequence[MatchSpec],
    *,
    require_mirrored_2v2: bool = True,
    require_three_order_ffa4: bool = True,
) -> tuple[bool, tuple[str, ...]]:
    """Validate complete matched parent blocks (1v1 swaps, 4-game 2v2 mirrored, 12-game FFA4).

    Enforces exact expected parent block sizes (`1v1: 2`, `2v2: 4` mirrored, `ffa4: 12` 3-order),
    unique `match_id`s, exact scheduled membership, corner coverage, and opposite-corner rival
    balance — never accepting truncated 2-game 2v2 or 4-game FFA4 parents when strict parent
    fairness is required.
    """
    ok_sub, sub_errors = validate_schedule_fairness(matches)
    errors = list(sub_errors)

    seen_match_ids: set[str] = set()
    dup_match_ids: set[str] = set()
    seen_attempt_ids: set[str] = set()
    dup_attempt_ids: set[str] = set()
    by_parent: dict[str, list[MatchSpec]] = defaultdict(list)
    for m in matches:
        if m.match_id in seen_match_ids:
            dup_match_ids.add(m.match_id)
        seen_match_ids.add(m.match_id)
        if m.attempt_id:
            if m.attempt_id in seen_attempt_ids:
                dup_attempt_ids.add(m.attempt_id)
            seen_attempt_ids.add(m.attempt_id)
        by_parent[m.effective_parent_block_id].append(m)
    if dup_match_ids:
        errors.append(f"Duplicate match_ids in parent blocks: {sorted(dup_match_ids)}")
    if dup_attempt_ids:
        errors.append(f"Duplicate attempt_ids in parent blocks: {sorted(dup_attempt_ids)}")

    for pid, pblock in by_parent.items():
        modes = {m.mode for m in pblock}
        if len(modes) != 1:
            errors.append(f"Parent block {pid} mixes modes: {modes}")
            continue
        mode = next(iter(modes))
        if len({m.seed for m in pblock}) != 1:
            errors.append(f"Parent block {pid} has mismatched seeds across sibling matches")
        if len({(m.balance, m.start_gold, m.map_name, m.split) for m in pblock}) != 1:
            errors.append(f"Parent block {pid} mixes balance/gold/map/split across sibling matches")

        if mode == "1v1":
            expected_size = EXPECTED_PARENT_BLOCK_SIZE["1v1"]
            if len(pblock) != expected_size:
                errors.append(
                    f"1v1 parent block {pid} has {len(pblock)} matches (expected {expected_size})"
                )
        elif mode == "2v2":
            expected_size = EXPECTED_PARENT_BLOCK_SIZE["2v2"] if require_mirrored_2v2 else 2
            if len(pblock) != expected_size:
                errors.append(
                    f"2v2 parent block {pid} has {len(pblock)} matches (expected {expected_size})"
                )
                continue
            if len(pblock) == 4:
                if len({m.block_id for m in pblock}) != 2:
                    errors.append(
                        f"2v2 mirrored parent block {pid}: expected 2 swap subblocks, "
                        f"got {len({m.block_id for m in pblock})}"
                    )
                # Verify all 4 corners covered once per seat when all 4 agents are distinct,
                # and verify both original and mirrored within-team corner orderings exist.
                corner_counts: dict[str, dict[int, int]] = defaultdict(lambda: defaultdict(int))
                team_orderings: set[tuple[tuple[str, str], tuple[str, str]]] = set()
                for m in pblock:
                    by_c = {s.corner: s.agent_id for s in m.seats}
                    for c, aid in by_c.items():
                        corner_counts[aid][c] += 1
                    team_orderings.add(((by_c[0], by_c[1]), (by_c[2], by_c[3])))
                if len(corner_counts) == 4:
                    for aid, cmap in corner_counts.items():
                        if {c: cmap[c] for c in range(4)} != {0: 1, 1: 1, 2: 1, 3: 1}:
                            errors.append(
                                f"2v2 mirrored parent block {pid}: agent '{aid}' corners={dict(cmap)}"
                            )
                    if len(team_orderings) != 4:
                        errors.append(
                            f"2v2 mirrored parent block {pid}: expected 4 distinct seatings, got {len(team_orderings)}"
                        )
        elif mode == "ffa4":
            expected_size = EXPECTED_PARENT_BLOCK_SIZE["ffa4"] if require_three_order_ffa4 else 4
            if len(pblock) != expected_size:
                errors.append(
                    f"FFA4 parent block {pid} has {len(pblock)} matches (expected {expected_size})"
                )
                continue
            if len(pblock) == 12:
                if len({m.block_id for m in pblock}) != 3:
                    errors.append(
                        f"FFA4 3-order parent block {pid}: expected 3 order subblocks, "
                        f"got {len({m.block_id for m in pblock})}"
                    )
                corner_counts = defaultdict(lambda: defaultdict(int))
                opposite_pair_counts: dict[tuple[str, str], int] = defaultdict(int)
                for m in pblock:
                    by_c = {s.corner: s.agent_id for s in m.seats}
                    for c, aid in by_c.items():
                        corner_counts[aid][c] += 1
                    for c0, c2 in ((0, 2), (1, 3)):
                        pair = (by_c[c0], by_c[c2])
                        canon = (pair[0], pair[1]) if pair[0] < pair[1] else (pair[1], pair[0])
                        opposite_pair_counts[canon] += 1
                if len(corner_counts) != 4:
                    errors.append(f"FFA4 3-order parent block {pid}: expected 4 agents")
                else:
                    for aid, cmap in corner_counts.items():
                        if {c: cmap[c] for c in range(4)} != {0: 3, 1: 3, 2: 3, 3: 3}:
                            errors.append(
                                f"FFA4 3-order parent block {pid}: agent '{aid}' corners={dict(cmap)}"
                            )
                    if len(opposite_pair_counts) != 6 or any(
                        cnt != 4 for cnt in opposite_pair_counts.values()
                    ):
                        errors.append(
                            f"FFA4 3-order parent block {pid}: unbalanced opposite pairs "
                            f"{dict(opposite_pair_counts)}"
                        )
        else:
            errors.append(f"Parent block {pid} has unsupported mode: {mode}")

    return (ok_sub and not errors), tuple(errors)


def _build_full_coverage_4p_groups(
    agent_list: Sequence[str],
) -> tuple[list[tuple[tuple[str, str], tuple[str, str]]], list[tuple[str, str, str, str]]]:
    """Build rotated 2v2 team pairs (guaranteeing opposing exposure for EVERY pair of agents,
    never locking teammates permanently) and balanced 4p FFA quartets for N >= 4."""
    n = len(agent_list)
    if n < 4:
        return [], []
    if n == 4:
        a0, a1, a2, a3 = agent_list
        q0 = (a0, a1, a2, a3)
        # All 3 distinct 2v2 partitions of 4 players: every unordered pair is teammates 1x
        # and opponents 2x (never permanently locked as teammates!).
        team_pairs = [
            ((a0, a1), (a2, a3)),
            ((a0, a2), (a1, a3)),
            ((a0, a3), (a1, a2)),
        ]
        return team_pairs, [q0]
    if n == 5:
        q0 = (agent_list[0], agent_list[1], agent_list[2], agent_list[3])
        q1 = (agent_list[0], agent_list[2], agent_list[3], agent_list[4])
        # Symmetric cyclic 5-design: every one of the 10 unordered pairs is teammates
        # exactly 1x and opponents exactly 2x, and every agent plays 4 of 5 blocks.
        team_pairs = [
            (
                (agent_list[k], agent_list[(k + 1) % 5]),
                (agent_list[(k + 2) % 5], agent_list[(k + 4) % 5]),
            )
            for k in range(5)
        ]
        return team_pairs, [q0, q1]
    if n == 6:
        # Every entrant A..F appears in 2 quartets, AND rotated 2v2 partitions guarantee
        # opposing exposure for ALL 15 unordered pairs of {A..F}.
        a0, a1, a2, a3, a4, a5 = agent_list
        quartets = [
            (a0, a1, a2, a3),
            (a0, a1, a4, a5),
            (a2, a3, a4, a5),
        ]
        team_pairs = [
            ((a0, a1), (a2, a3)),
            ((a0, a2), (a1, a3)),
            ((a0, a4), (a1, a5)),
            ((a0, a5), (a1, a4)),
            ((a2, a4), (a3, a5)),
            ((a2, a5), (a3, a4)),
        ]
        return team_pairs, quartets

    quartets = []
    seen_q: set[frozenset[str]] = set()
    for start in range(0, n, 2):
        q = (
            agent_list[start % n],
            agent_list[(start + 1) % n],
            agent_list[(start + 2) % n],
            agent_list[(start + 3) % n],
        )
        key = frozenset(q)
        if len(key) == 4 and key not in seen_q:
            seen_q.add(key)
            quartets.append(q)
    # Guarantee 100% entrant coverage even for odd N >= 7
    covered = {a for q in quartets for a in q}
    for idx, agent in enumerate(agent_list):
        if agent not in covered:
            q = (
                agent,
                agent_list[(idx + 1) % n],
                agent_list[(idx + 2) % n],
                agent_list[(idx + 3) % n],
            )
            key = frozenset(q)
            if len(key) == 4 and key not in seen_q:
                seen_q.add(key)
                quartets.append(q)
                covered.update(q)

    # Rotate 2v2 partnerships across every quartet AND ensure EVERY unordered pair of agents
    # has opposing 2v2 exposure.
    team_pairs: list[tuple[tuple[str, str], tuple[str, str]]] = []
    opposed_pairs: set[tuple[str, str]] = set()

    def _add_team_pair(t1: tuple[str, str], t2: tuple[str, str]) -> None:
        team_pairs.append((t1, t2))
        for x in t1:
            for y in t2:
                opposed_pairs.add((x, y) if x < y else (y, x))

    for q in quartets:
        _add_team_pair((q[0], q[1]), (q[2], q[3]))
        _add_team_pair((q[0], q[2]), (q[1], q[3]))

    for i in range(n):
        for j in range(i + 1, n):
            a, b = agent_list[i], agent_list[j]
            canon = (a, b) if a < b else (b, a)
            if canon not in opposed_pairs:
                others = [x for x in agent_list if x != a and x != b]
                _add_team_pair((a, others[0]), (b, others[1]))

    return team_pairs, quartets


def spec_has_opposing_pair(spec: MatchSpec, agent_a: str, agent_b: str) -> bool:
    """Return True iff `agent_a` and `agent_b` appear on DIFFERENT teams in `spec.seats`."""
    teams_a = {int(s.team) for s in spec.seats if s.agent_id == agent_a}
    teams_b = {int(s.team) for s in spec.seats if s.agent_id == agent_b}
    return bool(teams_a and teams_b and any(ta != tb for ta in teams_a for tb in teams_b))


def check_promotion_schedule_feasibility(
    schedule: Sequence[MatchSpec],
    *,
    candidate_id: str | None = None,
    incumbent_id: str | None = None,
    required_cells: Sequence[tuple[str, int, str]] | None = None,
    required_balances: Sequence[str] | None = None,
    min_parent_blocks: int | None = None,
    min_blocks_per_cell: int = 2,
    require_holdout: bool = True,
    require_mirrored_2v2: bool = True,
    require_three_order_ffa4: bool = True,
) -> dict[str, object]:
    """Pre-execution promotion-coverage feasibility check (Astra P0 #3).

    Fails fast BEFORE launching matches if a holdout/promotion schedule cannot satisfy
    parent-block fairness, holdout split discipline, required-cell coverage (`>= min_blocks_per_cell`
    independent opposing parent blocks per cell), and `>= min_parent_blocks` total matched blocks.
    Defaults to BOTH balances (`vanilla` + `ascension`, 24 cells, 48 matched blocks) unless
    `required_balances` or `required_cells` explicitly scopes the check (e.g. a single-balance
    holdout panel of 12 cells / 24 blocks).
    In 2v2, teammate-only blocks where `candidate_id` and `incumbent_id` share a team NEVER count
    as opposing matched exposure.
    """
    errors: list[str] = []
    specs = list(schedule)
    if not specs:
        errors.append("empty_schedule")

    if required_balances is None:
        eff_balances: tuple[str, ...] = BALANCES
    else:
        eff_balances = tuple(dict.fromkeys(str(b).strip().lower() for b in required_balances))
        if not eff_balances:
            raise ValueError("required_balances must not be empty")
        bad_bals = [b for b in eff_balances if b not in BALANCES]
        if bad_bals:
            raise ValueError(f"Unsupported required_balances: {bad_bals} (allowed: {BALANCES})")

    duplicate_required_cells: tuple[tuple[str, int, str], ...] = ()
    if required_cells is None:
        req_cells = tuple(
            (bal, int(gold), mode)
            for bal in eff_balances
            for gold in GOLD_TIERS
            for mode in SUPPORTED_MODES
        )
    else:
        raw_req_cells = tuple(
            (str(b).strip().lower(), int(g), str(m).strip().lower()) for b, g, m in required_cells
        )
        seen_req: set[tuple[str, int, str]] = set()
        dup_req_list: list[tuple[str, int, str]] = []
        unique_req_list: list[tuple[str, int, str]] = []
        for cell in raw_req_cells:
            if cell in seen_req:
                dup_req_list.append(cell)
            else:
                seen_req.add(cell)
                unique_req_list.append(cell)
        req_cells = tuple(unique_req_list)
        duplicate_required_cells = tuple(dict.fromkeys(dup_req_list))
        if not req_cells:
            errors.append("empty_required_cells")
        if duplicate_required_cells:
            errors.append(
                f"duplicate_required_cells:{len(dup_req_list)}:{list(duplicate_required_cells[:5])}"
            )
        invalid_cell_balances = sorted({c[0] for c in req_cells if c[0] not in BALANCES})
        if invalid_cell_balances:
            errors.append(f"invalid_required_cell_balances:{invalid_cell_balances}")
        invalid_cell_modes = sorted({c[2] for c in req_cells if c[2] not in SUPPORTED_MODES})
        if invalid_cell_modes:
            errors.append(f"invalid_required_cell_modes:{invalid_cell_modes}")

    eff_cell_balances = {c[0] for c in req_cells if c[0] in BALANCES}
    if required_balances is None and required_cells is not None:
        # When `required_cells` explicitly scopes the check without `required_balances`,
        # derive the expected balance count from the scoped balances in `required_cells`
        # (matching the documented scoping contract, while `cross_balance_promotion_ready`
        # still strictly requires BOTH balances and >= 24 distinct cells).
        expected_balance_count = max(1, len(eff_cell_balances))
    else:
        expected_balance_count = max(len(eff_balances), len(eff_cell_balances))
    cells_per_balance = len(GOLD_TIERS) * len(SUPPORTED_MODES)
    min_distinct_required_cells = expected_balance_count * cells_per_balance
    if len(req_cells) < min_distinct_required_cells:
        errors.append(
            f"insufficient_distinct_required_cells:{len(req_cells)}<{min_distinct_required_cells}"
        )

    min_per_cell = max(1, int(min_blocks_per_cell))
    eff_min_blocks = (
        int(min_parent_blocks)
        if min_parent_blocks is not None
        else max(1, max(len(req_cells), min_distinct_required_cells) * min_per_cell)
    )

    fair_ok, fair_errs = validate_parent_block_fairness(
        specs,
        require_mirrored_2v2=require_mirrored_2v2,
        require_three_order_ffa4=require_three_order_ffa4,
    )
    if not fair_ok:
        errors.extend(fair_errs)

    if require_holdout:
        non_holdout = sorted({sp.split for sp in specs if sp.split != "holdout"})
        if non_holdout:
            errors.append(
                f"non_holdout_split_in_promotion_schedule:{non_holdout} (expected 'holdout' only)"
            )

    by_parent: dict[str, list[MatchSpec]] = defaultdict(list)
    for sp in specs:
        by_parent[sp.effective_parent_block_id].append(sp)

    # Verify independent parent seeds across distinct parent blocks in the same cell
    cell_seeds: dict[tuple[str, int, str], set[int]] = defaultdict(set)
    matched_by_cell: dict[tuple[str, int, str], int] = defaultdict(int)
    matched_parent_blocks = 0

    for _pid, pblock in sorted(by_parent.items()):
        first = pblock[0]
        cell = (str(first.balance), int(first.start_gold), str(first.mode))
        if candidate_id is not None and incumbent_id is not None:
            has_cand_non_mate = any(
                any(
                    s.agent_id == candidate_id
                    and not any(
                        o.agent_id == incumbent_id and int(o.team) == int(s.team) for o in sp.seats
                    )
                    for s in sp.seats
                )
                for sp in pblock
            )
            has_inc_non_mate = any(
                any(
                    s.agent_id == incumbent_id
                    and not any(
                        o.agent_id == candidate_id and int(o.team) == int(s.team) for o in sp.seats
                    )
                    for s in sp.seats
                )
                for sp in pblock
            )
            if not (has_cand_non_mate and has_inc_non_mate):
                continue
        matched_parent_blocks += 1
        matched_by_cell[cell] += 1
        cell_seeds[cell].add(int(first.seed))

    missing_cells = tuple(c for c in req_cells if matched_by_cell.get(c, 0) == 0)
    underexposed_cells = tuple(c for c in req_cells if matched_by_cell.get(c, 0) < min_per_cell)
    reused_seed_cells = tuple(
        c
        for c in req_cells
        if matched_by_cell.get(c, 0) >= min_per_cell and len(cell_seeds.get(c, ())) < min_per_cell
    )

    if matched_parent_blocks < eff_min_blocks:
        errors.append(
            f"insufficient_matched_parent_blocks:{matched_parent_blocks}<{eff_min_blocks}"
        )
    if missing_cells:
        errors.append(f"missing_required_cells:{len(missing_cells)}:{list(missing_cells[:5])}")
    if underexposed_cells:
        errors.append(
            f"underexposed_required_cells:{len(underexposed_cells)} (need>={min_per_cell}):"
            f"{list(underexposed_cells[:5])}"
        )
    if reused_seed_cells:
        errors.append(
            f"duplicate_parent_seeds_in_cells:{len(reused_seed_cells)}:{list(reused_seed_cells[:5])}"
        )

    observed_distinct_cells = tuple(sorted(c for c, cnt in matched_by_cell.items() if cnt > 0))
    covered_required_cells = tuple(
        c
        for c in req_cells
        if matched_by_cell.get(c, 0) >= min_per_cell and len(cell_seeds.get(c, ())) >= min_per_cell
    )
    full_cross_balance_cells = {
        (bal, int(gold), mode)
        for bal in BALANCES
        for gold in GOLD_TIERS
        for mode in SUPPORTED_MODES
    }
    is_cross_balance = set(BALANCES).issubset(eff_cell_balances)
    cross_balance_ready = bool(
        not errors
        and is_cross_balance
        and len(req_cells) >= 24
        and len(covered_required_cells) >= 24
        and len(observed_distinct_cells) >= 24
        and full_cross_balance_cells.issubset(set(covered_required_cells))
        and matched_parent_blocks >= 48
    )
    return {
        "feasible": not errors,
        "errors": tuple(dict.fromkeys(errors)),
        "scope": "cross_balance" if is_cross_balance else "single_balance",
        "required_balances": tuple(sorted(eff_cell_balances)),
        "required_cell_count": len(req_cells),
        "observed_distinct_cell_count": len(observed_distinct_cells),
        "covered_required_cell_count": len(covered_required_cells),
        "duplicate_required_cells": duplicate_required_cells,
        "cross_balance_promotion_ready": cross_balance_ready,
        "matched_parent_blocks": matched_parent_blocks,
        "required_min_parent_blocks": eff_min_blocks,
        "required_min_blocks_per_cell": min_per_cell,
        "matched_blocks_by_cell": {
            f"{b}:{g}:{m}": cnt for (b, g, m), cnt in sorted(matched_by_cell.items())
        },
        "missing_cells": missing_cells,
        "underexposed_cells": underexposed_cells,
    }


def generate_split_schedule(
    agents: Sequence[str],
    *,
    split: str,
    modes: Sequence[str] = SUPPORTED_MODES,
    gold_tiers: Sequence[int] = GOLD_TIERS,
    balances: Sequence[str] = BALANCES,
    replicates: int = 1,
    maps_1v1: Sequence[str] | None = None,
    maps_4p: Sequence[str] | None = None,
) -> list[MatchSpec]:
    """Generate an explicit `'selection'` or `'holdout'` schedule with validated modes,
    rotated 2v2 partnerships (opposing exposure for every pair), and optional independent
    parent-seed replication."""
    split_norm = validate_split(split)
    eff_modes = validate_modes(modes)
    if int(replicates) < 1:
        raise ValueError(f"replicates must be >= 1, got {replicates}")
    agent_list = list(dict.fromkeys(str(a) for a in agents))
    if len(agent_list) < 2:
        raise ValueError("Need at least 2 distinct agents to build a league schedule")
    if ("2v2" in eff_modes or "ffa4" in eff_modes) and len(agent_list) < 4:
        raise ValueError(
            f"Modes {eff_modes} require at least 4 distinct agents, got {len(agent_list)}"
        )

    eff_maps_1v1 = (
        tuple(maps_1v1)
        if maps_1v1 is not None
        else (SELECTION_MAPS_1V1 if split_norm == "selection" else HOLDOUT_MAPS_1V1)
    )
    eff_maps_4p = (
        tuple(maps_4p)
        if maps_4p is not None
        else (SELECTION_MAPS_4P if split_norm == "selection" else HOLDOUT_MAPS_4P)
    )

    pairs = [
        (agent_list[i], agent_list[j])
        for i in range(len(agent_list))
        for j in range(i + 1, len(agent_list))
    ]
    team_pairs, quartets = _build_full_coverage_4p_groups(agent_list)

    out: list[MatchSpec] = []
    if "1v1" in eff_modes:
        out.extend(
            generate_1v1_paired_swaps(
                pairs,
                maps=eff_maps_1v1,
                gold_tiers=gold_tiers,
                balances=balances,
                split=split_norm,
                replicates=replicates,
            )
        )
    if "2v2" in eff_modes and team_pairs:
        out.extend(
            generate_2v2_mirrored_blocks(
                team_pairs,
                maps=eff_maps_4p,
                gold_tiers=gold_tiers,
                balances=balances,
                split=split_norm,
                replicates=replicates,
            )
        )
    if "ffa4" in eff_modes and quartets:
        out.extend(
            generate_ffa4_three_order_latin_squares(
                quartets,
                maps=eff_maps_4p,
                gold_tiers=gold_tiers,
                balances=balances,
                split=split_norm,
                replicates=replicates,
            )
        )
    return out


def generate_selection_schedule(
    agents: Sequence[str],
    *,
    modes: Sequence[str] = SUPPORTED_MODES,
    gold_tiers: Sequence[int] = GOLD_TIERS,
    balances: Sequence[str] = BALANCES,
    replicates: int = 1,
    maps_1v1: Sequence[str] | None = None,
    maps_4p: Sequence[str] | None = None,
) -> list[MatchSpec]:
    """Generate an explicit `'selection'` split schedule."""
    return generate_split_schedule(
        agents,
        split="selection",
        modes=modes,
        gold_tiers=gold_tiers,
        balances=balances,
        replicates=replicates,
        maps_1v1=maps_1v1,
        maps_4p=maps_4p,
    )


def generate_holdout_schedule(
    agents: Sequence[str],
    *,
    modes: Sequence[str] = SUPPORTED_MODES,
    gold_tiers: Sequence[int] = GOLD_TIERS,
    balances: Sequence[str] = BALANCES,
    replicates: int = 1,
    maps_1v1: Sequence[str] | None = None,
    maps_4p: Sequence[str] | None = None,
) -> list[MatchSpec]:
    """Generate an explicit `'holdout'` split schedule satisfying 24-cell promotion coverage
    (`>= 48` independent matched opposing parent blocks, `>= 2` blocks per cell).

    Automatically guarantees `>= 2` independent parent blocks per cell even if a single
    holdout map is supplied by replicating with independent parent seeds when needed.
    """
    eff_maps_1v1 = tuple(maps_1v1) if maps_1v1 is not None else HOLDOUT_MAPS_1V1
    eff_maps_4p = tuple(maps_4p) if maps_4p is not None else HOLDOUT_MAPS_4P
    min_reps = max(int(replicates), 2 if (len(eff_maps_1v1) < 2 or len(eff_maps_4p) < 2) else 1)
    return generate_split_schedule(
        agents,
        split="holdout",
        modes=modes,
        gold_tiers=gold_tiers,
        balances=balances,
        replicates=min_reps,
        maps_1v1=eff_maps_1v1,
        maps_4p=eff_maps_4p,
    )


def generate_league_schedule(
    agents: Sequence[str],
    *,
    include_2v2: bool = True,
    include_ffa4: bool = True,
    modes: Sequence[str] | None = None,
    gold_tiers: Sequence[int] = GOLD_TIERS,
    balances: Sequence[str] = BALANCES,
    replicates: int = 1,
) -> dict[str, list[MatchSpec]]:
    """Build disjoint `selection` and `holdout` league schedules across 1v1, 2v2, and 4p FFA.

    Uses strict mirrored parent-block generators (`generate_1v1_paired_swaps`,
    `generate_2v2_mirrored_blocks`, `generate_ffa4_three_order_latin_squares`) with matching
    sibling seeds per parent block, independent per-leg `attempt_id`s, rotated 2v2 partnerships
    (opposing exposure for every pair), full entrant coverage for 4, 5, 6+ candidates, and full
    `(balance, start_gold, mode)` 24-cell coverage.
    """
    agent_list = list(dict.fromkeys(str(a) for a in agents))
    if len(agent_list) < 2:
        raise ValueError("Need at least 2 distinct agents to build a league schedule")
    if modes is not None:
        eff_modes = validate_modes(modes)
    else:
        built_modes: list[str] = ["1v1"]
        if include_2v2 and len(agent_list) >= 4:
            built_modes.append("2v2")
        if include_ffa4 and len(agent_list) >= 4:
            built_modes.append("ffa4")
        eff_modes = tuple(built_modes)

    return {
        "selection": generate_split_schedule(
            agent_list,
            split="selection",
            modes=eff_modes,
            gold_tiers=gold_tiers,
            balances=balances,
            replicates=replicates,
        ),
        "holdout": generate_split_schedule(
            agent_list,
            split="holdout",
            modes=eff_modes,
            gold_tiers=gold_tiers,
            balances=balances,
            replicates=replicates,
        ),
    }


def validate_schedule_fairness(matches: Sequence[MatchSpec]) -> tuple[bool, tuple[str, ...]]:
    """Verify paired-swap symmetry, FFA4 Latin squares, ausgleich==3, and split disjointness."""
    errors: list[str] = []
    by_block: dict[str, list[MatchSpec]] = defaultdict(list)
    maps_by_split: dict[str, set[str]] = defaultdict(set)
    seeds_by_split: dict[str, set[int]] = defaultdict(set)

    for m in matches:
        by_block[m.block_id].append(m)
        maps_by_split[m.split].add(m.map_name)
        seeds_by_split[m.split].add(m.seed)
        if m.ausgleich != 3:
            errors.append(f"{m.match_id}: ausgleich={m.ausgleich} != 3 (noAdvantage)")
        if not m.freeze_learning:
            errors.append(f"{m.match_id}: freeze_learning must be True during evaluation")

    if "selection" in maps_by_split and "holdout" in maps_by_split:
        map_overlap = maps_by_split["selection"] & maps_by_split["holdout"]
        if map_overlap:
            errors.append(f"Selection and holdout share maps: {sorted(map_overlap)}")
        seed_overlap = seeds_by_split["selection"] & seeds_by_split["holdout"]
        if seed_overlap:
            errors.append(f"Selection and holdout share {len(seed_overlap)} seeds")

    for block_id, block in by_block.items():
        modes = {m.mode for m in block}
        if len(modes) != 1:
            errors.append(f"Block {block_id} mixes modes: {modes}")
            continue
        mode = next(iter(modes))
        if mode == "1v1":
            if len(block) != 2:
                errors.append(f"1v1 block {block_id} has {len(block)} matches (expected 2)")
                continue
            m0, m1 = block
            if (m0.seats[0].agent_id, m0.seats[1].agent_id) != (
                m1.seats[1].agent_id,
                m1.seats[0].agent_id,
            ):
                errors.append(f"1v1 block {block_id} is not a corner swap")
        elif mode == "2v2":
            if len(block) != 2:
                errors.append(f"2v2 block {block_id} has {len(block)} matches (expected 2)")
                continue
            m0, m1 = block
            t0_a = tuple(s.agent_id for s in m0.seats if s.corner in (0, 1))
            t0_b = tuple(s.agent_id for s in m0.seats if s.corner in (2, 3))
            t1_a = tuple(s.agent_id for s in m1.seats if s.corner in (0, 1))
            t1_b = tuple(s.agent_id for s in m1.seats if s.corner in (2, 3))
            if (t0_a, t0_b) != (t1_b, t1_a):
                errors.append(f"2v2 block {block_id} is not a corner swap")
        elif mode == "ffa4":
            if len(block) != 4:
                errors.append(f"FFA4 block {block_id} has {len(block)} matches (expected 4)")
                continue
            corners_by_agent: dict[str, set[int]] = defaultdict(set)
            agents_by_corner: dict[int, set[str]] = defaultdict(set)
            for m in block:
                for s in m.seats:
                    corners_by_agent[s.agent_id].add(s.corner)
                    agents_by_corner[s.corner].add(s.agent_id)
            if len(corners_by_agent) != 4:
                errors.append(
                    f"FFA4 block {block_id} expected 4 agents, got {len(corners_by_agent)}"
                )
            for agent, corners in corners_by_agent.items():
                if corners != {0, 1, 2, 3}:
                    errors.append(f"FFA4 block {block_id}: agent '{agent}' corners={corners}")
            for corner, agent_set in agents_by_corner.items():
                if len(agent_set) != 4:
                    errors.append(f"FFA4 block {block_id}: corner {corner} missing unique agents")

    return (not errors), tuple(errors)
