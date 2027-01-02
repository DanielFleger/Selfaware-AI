"""Balance-agnostic log-by-log woodcutter evaluator.

Models OpenSHC woodcutter harvesting (`findTree` 0x004F3B90: nearest tree with logs left by
Chebyshev distance, first tree in list order among equals; 3 logs felled and sawn per delivery
round). Replaces hardcoded Vanilla `WOOD_A_ROUND = 18` with OpenSHC's live
`effective_delivery(rules, RT_WOOD, fear_level)` (defaulting cleanly to Vanilla 18 when
`rules=None` and `fear_level=0`).

Provides:
  wood_per_round(rules=None, fear_level=0, skirmish=True)
      Balance- & fear-aware delivered wood per completed round.
  Forest(trees, stores, cutters, ticks, *, rules=None, fear_level=0, skirmish=True, accessible=None)
      Log-by-log simulation guarding empty stores, non-positive logs, and inaccessible trees.
  Forest.marginal_estimates()
      O(H) single-pass marginal wood lower/upper estimates across all H cutters (no re-simulation).
  Forest.marginal_losses(*, max_evals=8, exact=True)
      Bounded / capped marginal demolition evaluator avoiding O(H^2 * T) full scans per tick.
  Season(*, rules=None, fear_level=0, skirmish=True)
      Load-by-load expected wood tracker from each hut's build tick.

Pure evaluator only — ZERO game I/O, ZERO command dispatch.
"""

from __future__ import annotations

import heapq
import math
import os
import sys

LOGS_A_ROUND = 3  # OpenSHC helper_1_woodcutter: saws once 3 logs lie in hut
WOOD_A_ROUND = 18  # Vanilla F0 skirmish default: 12 base * 1.5 skirmish = 18 wood/round
CUT = 701 / 3  # Mean ticks per log felled across six recorded matches
SAWN = 1347 + 49  # Mean sawing + break ticks per round
TILE = 48  # Woodcutter round-trip ticks per tile (24 each way)
DEFAULT_MAX_MARGINAL_EVALS = 8
DEFAULT_MAX_BEST_EVALS = 64


def _physics():
    """Load `ai.corpus.openshc_physics` & `ai.corpus.schema` cleanly even under standalone import."""
    phys = sys.modules.get("ai.corpus.openshc_physics")
    schema = sys.modules.get("ai.corpus.schema")
    if phys is not None and schema is not None:
        return phys, schema
    root = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
    if root not in sys.path:
        sys.path.insert(0, root)
    from ai.corpus import openshc_physics as phys_mod
    from ai.corpus import schema as schema_mod

    return phys_mod, schema_mod


def wood_per_round(rules=None, fear_level: int = 0, skirmish: bool = True) -> float:
    """Delivered `RT_WOOD` per completed woodcutter round via `openshc_physics.effective_delivery`.

    Defaults cleanly to Vanilla 18.0 when `rules=None`, `fear_level=0`, `skirmish=True`.
    """
    phys, schema = _physics()
    active_rules = schema.VANILLA if rules is None else rules
    return float(phys.effective_delivery(active_rules, schema.RT_WOOD, fear_level, skirmish))


def side(a: tuple[int, int], b: tuple[int, int]) -> int:
    """Chebyshev distance between two tiles."""
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


def walk(a: tuple[int, int], tree: tuple[int, int]) -> int:
    """Tiles walked to a tree (woodcutter stops adjacent to it)."""
    return max(0, side(a, tree) - 1)


def _is_accessible(tile: tuple[int, int], accessible) -> bool:
    if accessible is None:
        return True
    if callable(accessible):
        return bool(accessible(tile))
    return tile in accessible


class _Man:
    """A woodcutter harvesting logs in order of nearest remaining tree."""

    __slots__ = ("entrance", "store", "near", "held", "began", "wood", "wood_a_round", "taken")

    def __init__(self, entrance, store, trees, wood_a_round, *, near=None):
        self.entrance = entrance
        self.store = store
        self.wood_a_round = wood_a_round
        if near is None:
            heap = [(side(entrance, tree), number) for number, tree in enumerate(trees)]
            heapq.heapify(heap)
            self.near = heap
        else:
            self.near = list(near)
        self.held = 0
        self.began = 0.0
        self.wood = 0.0
        self.taken: dict[int, int] = {}

    def nearest(self, logs):
        """Index of the nearest tree with logs left, or None when exhausted."""
        near = self.near
        while near and logs[near[0][1]] <= 0:
            heapq.heappop(near)
        return near[0][1] if near else None

    def fetch(self, now, trees, logs, until):
        """Take one log at `now`; return next ready tick or None if no tree remains."""
        number = self.nearest(logs)
        if number is None:
            return None
        logs[number] -= 1
        self.taken[number] = self.taken.get(number, 0) + 1
        a_log = CUT + TILE * walk(self.entrance, trees[number])
        ready = now + a_log
        self.held += 1
        if self.held == LOGS_A_ROUND or ready >= until:
            ready += (LOGS_A_ROUND - self.held) * a_log + SAWN + TILE * self.store
            denom = ready - self.began
            share = min(1.0, (until - self.began) / denom) if denom > 0 else 0.0
            self.wood += self.wood_a_round * max(0.0, share)
            self.held = 0
            self.began = ready
        return ready


class Forest:
    """Simulated wood harvesting around a castle over `ticks`.

    `trees`: `{(x, y): logs_left}` in game list order (inaccessible or `<= 0`-log trees are
    filtered out cleanly).
    `stores`: stockpile entrance tiles (empty stores safely yield 0 wood without raising).
    `cutters`: hut entrance tiles currently standing or ordered.
    `rules` / `fear_level` / `skirmish`: live balance & fear inputs for `effective_delivery`.
    `accessible`: optional set/collection of reachable tiles or predicate `tile -> bool`.
    """

    def __init__(
        self,
        trees,
        stores,
        cutters,
        ticks,
        *,
        rules=None,
        fear_level: int = 0,
        skirmish: bool = True,
        accessible=None,
    ):
        self.rules = rules
        self.fear_level = fear_level
        self.skirmish = skirmish
        self.accessible = accessible
        self.wood_a_round = wood_per_round(rules=rules, fear_level=fear_level, skirmish=skirmish)

        filtered = [
            (tile, int(count))
            for tile, count in trees.items()
            if count > 0 and _is_accessible(tile, accessible)
        ]
        self.trees = [tile for tile, _ in filtered]
        self.logs = [count for _, count in filtered]
        self.whole = dict(filtered)
        self.stores = list(stores)
        self.ticks = float(ticks)
        self.cutters = list(cutters)
        self._base_near: list[list[tuple[int, int]]] = []
        self._store_dists: list[int] = []

        if not self.stores or self.ticks <= 0:
            self.men = [
                _Man(entrance, 0, (), self.wood_a_round, near=[]) for entrance in self.cutters
            ]
            self._base_near = [[] for _ in self.cutters]
            self._store_dists = [0 for _ in self.cutters]
        else:
            self.men = []
            for entrance in self.cutters:
                st_dist = min(side(entrance, store) for store in self.stores)
                near = [(side(entrance, tree), number) for number, tree in enumerate(self.trees)]
                heapq.heapify(near)
                self._store_dists.append(st_dist)
                self._base_near.append(near)
                self.men.append(_Man(entrance, st_dist, self.trees, self.wood_a_round, near=near))
            if self.trees:
                self.run(self.men, self.logs)

    def man(self, entrance):
        """Construct a fresh `_Man` at `entrance` against `self.trees` and `self.stores`."""
        if not self.stores:
            return _Man(entrance, 0, (), self.wood_a_round, near=[])
        st_dist = min(side(entrance, store) for store in self.stores)
        return _Man(entrance, st_dist, self.trees, self.wood_a_round)

    def run(self, men, logs):
        """Simulate `men` harvesting from mutable `logs` until `self.ticks`."""
        if not self.stores or self.ticks <= 0 or not self.trees or not men:
            return
        due = [(0.0, number) for number in range(len(men))]
        while due:
            now, number = heapq.heappop(due)
            ready = men[number].fetch(now, self.trees, logs, self.ticks)
            if ready is not None and ready < self.ticks:
                heapq.heappush(due, (ready, number))

    @property
    def brought(self) -> list[float]:
        """Wood brought by each cutter in `self.cutters` order."""
        return [man.wood for man in self.men]

    def brings(self, entrance) -> float:
        """Marginal wood one additional hut at `entrance` would bring from leftover `self.logs`."""
        if not self.stores or self.ticks <= 0 or not self.trees:
            return 0.0
        man = self.man(entrance)
        self.run([man], list(self.logs))
        return man.wood

    def loses(self, number: int) -> float:
        """Exact leave-one-out wood lost if cutter `number` is removed (reuses cached heaps)."""
        n = len(self.cutters)
        if number < -n or number >= n:
            raise IndexError(f"cutter index {number} out of range for {n} cutters")
        if number < 0:
            number += n
        if not self.stores or self.ticks <= 0 or not self.trees:
            return 0.0
        others_men = [
            _Man(
                self.cutters[i],
                self._store_dists[i],
                self.trees,
                self.wood_a_round,
                near=self._base_near[i],
            )
            for i in range(n)
            if i != number
        ]
        self.run(others_men, list(self.whole.values()))
        return sum(self.brought) - sum(m.wood for m in others_men)

    def marginal_estimates(self) -> list[float]:
        """O(H) single-pass marginal wood estimate for every cutter without re-simulation.

        Uses per-tree contention recorded during the initial simulation:
        - Logs taken from trees that still have remaining logs at `self.ticks` (`self.logs[t] > 0`)
          were never exhausted by another cutter, so their wood contribution is uncontested.
        - Logs taken from exhausted trees shared by `k > 1` cutters are discounted by `1 / k`
          since co-harvesting huts absorb freed logs when one hut is removed.
        - Single-sharer exhausted trees retain full weight (conservative upper estimate).
        """
        if not self.men or not self.stores or self.ticks <= 0:
            return [0.0] * len(self.men)
        sharers: dict[int, int] = {}
        for man in self.men:
            for tree_idx in man.taken:
                sharers[tree_idx] = sharers.get(tree_idx, 0) + 1

        estimates: list[float] = []
        for man in self.men:
            if man.wood <= 0.0 or not man.taken:
                estimates.append(0.0)
                continue
            total_logs = sum(man.taken.values())
            if total_logs <= 0:
                estimates.append(0.0)
                continue
            weighted_logs = 0.0
            for tree_idx, count in man.taken.items():
                if self.logs[tree_idx] > 0:
                    weighted_logs += count
                else:
                    k = sharers.get(tree_idx, 1)
                    weighted_logs += count / k if k > 1 else count
            estimates.append(man.wood * (weighted_logs / total_logs))
        return estimates

    def marginal_losses(
        self,
        *,
        max_evals: int = DEFAULT_MAX_MARGINAL_EVALS,
        exact: bool = True,
    ) -> list[tuple[float, int]]:
        """Bounded demolition candidate evaluator returning `[(marginal_loss, cutter_index)]`,
        lowest-value cutters first, without O(H^2 * T) full leave-one-out scans.

        Runs the O(H) `marginal_estimates()` pre-screen across all cutters, then evaluates at most
        `max_evals` lowest-ranked candidates (with exact `loses(i)` when `exact=True`).
        """
        if not self.men or max_evals <= 0:
            return []
        estimates = self.marginal_estimates()
        ranked = sorted(range(len(estimates)), key=lambda idx: (estimates[idx], idx))
        selected = ranked[:max_evals]
        if not exact:
            return [(estimates[idx], idx) for idx in selected]
        results = [(self.loses(idx), idx) for idx in selected]
        return sorted(results, key=lambda pair: (pair[0], pair[1]))

    def at_most(self, tree: tuple[int, int]) -> float:
        """Upper bound on wood a hut at `tree` can bring (all logs adjacent; store walk only)."""
        if not self.stores or self.ticks <= 0:
            return 0.0
        way = max(0, min(side(tree, store) for store in self.stores) - 1)
        return self.wood_a_round * self.ticks / (LOGS_A_ROUND * CUT + SAWN + TILE * way)

    def best(
        self,
        trees,
        sure: int = 1,
        *,
        max_evals: int | None = DEFAULT_MAX_BEST_EVALS,
    ) -> list[tuple[float, tuple[int, int]]]:
        """`[(wood, tree)]` for candidate `trees`, best site first, branch-and-bound pruned by
        `at_most()` with an explicit hard evaluation budget (`max_evals`, default 64) so tied scores
        or loose upper bounds never run unbounded. Skips inaccessible candidates when `self.accessible` is set."""
        if (
            sure <= 0
            or (max_evals is not None and max_evals <= 0)
            or not self.stores
            or self.ticks <= 0
            or not trees
            or not self.trees
        ):
            return []
        candidates = [tree for tree in trees if _is_accessible(tree, self.accessible)]
        if not candidates:
            return []
        order = sorted(
            (-self.at_most(tree), number, tree) for number, tree in enumerate(candidates)
        )
        found: list[tuple[float, tuple[int, int]]] = []
        tops = [0.0] * sure
        evals = 0
        for most, _number, tree in order:
            if -most < tops[0]:
                break
            if max_evals is not None and evals >= max_evals:
                break
            evals += 1
            wood = self.brings(tree)
            if wood > 0:
                found.append((wood, tree))
                heapq.heappushpop(tops, wood)
        return sorted(found, key=lambda pair: (-pair[0], pair[1]))


class Season:
    """Expected wood arrived by `tick`, tracked load by load from each hut's build tick."""

    def __init__(self, *, rules=None, fear_level: int = 0, skirmish: bool = True):
        self.rules = rules
        self.fear_level = fear_level
        self.skirmish = skirmish
        self.men = {}
        self.trees = None

    def until(
        self,
        tick,
        trees,
        stores,
        huts,
        *,
        rules=None,
        fear_level: int | None = None,
        skirmish: bool | None = None,
        accessible=None,
    ) -> float:
        """Wood whose loads should have arrived since the previous call."""
        active_rules = self.rules if rules is None else rules
        active_fear = self.fear_level if fear_level is None else fear_level
        active_skirmish = self.skirmish if skirmish is None else skirmish
        per_round = wood_per_round(
            rules=active_rules, fear_level=active_fear, skirmish=active_skirmish
        )

        before = trees if self.trees is None else self.trees
        filtered_before = [
            (tile, int(count))
            for tile, count in before.items()
            if count > 0 and _is_accessible(tile, accessible)
        ]
        spots = [tile for tile, _ in filtered_before]
        logs = [count for _, count in filtered_before]
        self.trees = {
            tile: int(count)
            for tile, count in trees.items()
            if count > 0 and _is_accessible(tile, accessible)
        }
        came = 0.0
        if not stores or not huts:
            self.men = {}
            return came

        men = {}
        for entrance, since in huts.items():
            st_dist = min(side(entrance, store) for store in stores)
            man = _Man(entrance, st_dist, spots, per_round)
            old, ready = self.men.get(entrance, (None, since))
            man.began = since
            if old is not None:
                man.held, man.began, man.wood = old.held, old.began, old.wood
            men[entrance] = (man, ready)
        due = [(ready, number) for number, (_man, ready) in enumerate(men.values())]
        heapq.heapify(due)
        cutters = list(men)
        while due and due[0][0] < tick:
            now, number = heapq.heappop(due)
            man = men[cutters[number]][0]
            came, man.wood = came + man.wood, 0.0
            ready = man.fetch(now, spots, logs, math.inf)
            men[cutters[number]] = (man, tick if ready is None else ready)
            if ready is not None:
                heapq.heappush(due, (ready, number))
        self.men = men
        return came
