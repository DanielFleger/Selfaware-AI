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

SELECTION_MAPS_1V1: tuple[str, ...] = ("Green Haven.map", "Arnon River.map")
HOLDOUT_MAPS_1V1: tuple[str, ...] = ("Great Euphrates.map", "Dunes of Nicaea.map")

SELECTION_MAPS_4P: tuple[str, ...] = ("Drawn and Quartered.map", "Lakes of Konya.map")
HOLDOUT_MAPS_4P: tuple[str, ...] = ("Flood plains of Jordan.map", "Litani and Jordan.map")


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
) -> list[MatchSpec]:
    """Generate 2-match paired corner-swap blocks for every 1v1 `(a, b)` matchup."""
    specs: list[MatchSpec] = []
    block_idx = 0
    for balance in balances:
        for gold in gold_tiers:
            for map_name in maps:
                for agent_a, agent_b in matchups:
                    block_id = f"{block_prefix}:{split}:{balance}:{gold}:{block_idx:04d}"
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
) -> list[MatchSpec]:
    """Generate complete 4-game 2v2 mirrored parent blocks.

    Combines the standard 2-game team-side swap (`(a1, a2) vs (b1, b2)` and
    `(b1, b2) vs (a1, a2)`) with the mirrored within-team seating (`(a2, a1) vs
    (b2, b1)` and `(b2, b1) vs (a2, a1)`) under one shared `parent_block_id` and
    shared `seed`, guaranteeing every player starts in all 4 corners `{0, 1, 2, 3}`
    once while preserving 2-game corner-swap subblocks (`:sub0`, `:sub1`).
    """
    specs: list[MatchSpec] = []
    block_idx = 0
    for balance in balances:
        for gold in gold_tiers:
            for map_name in maps:
                for (a1, a2), (b1, b2) in team_matchups:
                    parent_block_id = f"{block_prefix}:{split}:{balance}:{gold}:{block_idx:04d}"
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
) -> list[MatchSpec]:
    """Generate complete 12-game 3-order FFA4 parent blocks (`ABCD`, `ACBD`, `ABDC` x 4 rotations).

    A single 4-match cyclic rotation equalizes starting corners but freezes the
    opposite-corner rival pairing. Running all three base orders x 4 cyclic
    rotations under one shared `parent_block_id` and `seed` ensures every player
    occupies every corner `{0, 1, 2, 3}` 3 times AND every unordered rival pair
    is opposite-corner in exactly 4 of the 12 games (adjacent in 8 of 12).
    """
    specs: list[MatchSpec] = []
    block_idx = 0
    for balance in balances:
        for gold in gold_tiers:
            for map_name in maps:
                for players in quartets:
                    if len(players) != 4 or len(set(players)) != 4:
                        raise ValueError(f"FFA4 quartet must contain 4 distinct agents: {players}")
                    parent_block_id = f"{block_prefix}:{split}:{balance}:{gold}:{block_idx:04d}"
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
    """Build balanced 2v2 team pairs and 4p FFA quartets covering EVERY entrant for N >= 4."""
    n = len(agent_list)
    if n < 4:
        return [], []
    if n == 4:
        q0 = (agent_list[0], agent_list[1], agent_list[2], agent_list[3])
        return [((q0[0], q0[1]), (q0[2], q0[3]))], [q0]
    if n == 5:
        q0 = (agent_list[0], agent_list[1], agent_list[2], agent_list[3])
        q1 = (agent_list[0], agent_list[2], agent_list[3], agent_list[4])
        tp0 = ((agent_list[0], agent_list[1]), (agent_list[2], agent_list[3]))
        tp1 = ((agent_list[0], agent_list[4]), (agent_list[1], agent_list[2]))
        return [tp0, tp1], [q0, q1]
    if n == 6:
        # Every entrant A..F appears in exactly 2 quartets and 2 2v2 team matchups!
        a0, a1, a2, a3, a4, a5 = agent_list
        quartets = [
            (a0, a1, a2, a3),
            (a0, a1, a4, a5),
            (a2, a3, a4, a5),
        ]
        team_pairs = [
            ((a0, a1), (a2, a3)),
            ((a0, a4), (a1, a5)),
            ((a2, a4), (a3, a5)),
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

    team_pairs = [((q[0], q[1]), (q[2], q[3])) for q in quartets]
    return team_pairs, quartets


def generate_league_schedule(
    agents: Sequence[str],
    *,
    include_2v2: bool = True,
    include_ffa4: bool = True,
    gold_tiers: Sequence[int] = GOLD_TIERS,
    balances: Sequence[str] = BALANCES,
) -> dict[str, list[MatchSpec]]:
    """Build disjoint `selection` and `holdout` league schedules across 1v1, 2v2, and 4p FFA.

    Uses strict mirrored parent-block generators (`generate_1v1_paired_swaps`,
    `generate_2v2_mirrored_blocks`, `generate_ffa4_three_order_latin_squares`) with matching
    sibling seeds per parent block, independent per-leg `attempt_id`s, full entrant coverage
    for 4, 5, 6+ candidates, and full `(balance, start_gold, mode)` 24-cell coverage.
    """
    agent_list = list(dict.fromkeys(str(a) for a in agents))
    if len(agent_list) < 2:
        raise ValueError("Need at least 2 distinct agents to build a league schedule")

    pairs = [
        (agent_list[i], agent_list[j])
        for i in range(len(agent_list))
        for j in range(i + 1, len(agent_list))
    ]
    team_pairs, quartets = _build_full_coverage_4p_groups(agent_list)

    selection: list[MatchSpec] = generate_1v1_paired_swaps(
        pairs, maps=SELECTION_MAPS_1V1, gold_tiers=gold_tiers, balances=balances, split="selection"
    )
    holdout: list[MatchSpec] = generate_1v1_paired_swaps(
        pairs, maps=HOLDOUT_MAPS_1V1, gold_tiers=gold_tiers, balances=balances, split="holdout"
    )

    if include_2v2 and team_pairs:
        selection.extend(
            generate_2v2_mirrored_blocks(
                team_pairs,
                maps=SELECTION_MAPS_4P,
                gold_tiers=gold_tiers,
                balances=balances,
                split="selection",
            )
        )
        holdout.extend(
            generate_2v2_mirrored_blocks(
                team_pairs,
                maps=HOLDOUT_MAPS_4P,
                gold_tiers=gold_tiers,
                balances=balances,
                split="holdout",
            )
        )

    if include_ffa4 and quartets:
        selection.extend(
            generate_ffa4_three_order_latin_squares(
                quartets,
                maps=SELECTION_MAPS_4P,
                gold_tiers=gold_tiers,
                balances=balances,
                split="selection",
            )
        )
        holdout.extend(
            generate_ffa4_three_order_latin_squares(
                quartets,
                maps=HOLDOUT_MAPS_4P,
                gold_tiers=gold_tiers,
                balances=balances,
                split="holdout",
            )
        )

    return {"selection": selection, "holdout": holdout}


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
