"""Balance-fingerprinted Empirical-Bayes yield memory with OpenSHC physics priors.

Keyed strictly by `(physics_fingerprint, balance_fingerprint, chain, distance_bucket)`:
  - Vanilla Steam 1.41 == Vanilla GOG 1.41 -> seamless cross-install transfer!
  - Vanilla 1.41 != Ascension (or any mod) -> 100% cross-balance isolation!
  - Empirical-Bayes shrinkage toward `openshc_physics.worker_cycle_prior` with `k0 = 4.0`.
  - Fear normalization: observations at any fear level are normalized back to F0 before
    updating the posterior, and re-scaled to query fear level on read.
  - Contamination gating: months with enemy raids or storage blockages are rejected.
  - Atomic persistence: writes temp file + fsync + `os.replace()` on match end.

100% Python stdlib-only.
"""

from __future__ import annotations

import json
import math
import os
import sys
import tempfile
from dataclasses import dataclass


def _corpus():
    module = sys.modules.get("ai.corpus")
    if module is not None:
        return module
    root = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
    if root not in sys.path:
        sys.path.insert(0, root)
    import ai.corpus as corpus

    return corpus


_CORPUS = _corpus()
_FINGERPRINT = _CORPUS.fingerprint
_PHYS = _CORPUS.openshc_physics
VANILLA = _CORPUS.schema.VANILLA

SCHEMA_VERSION = 1
DEFAULT_K0 = 4.0
BUCKET_TILES = 10
MAX_BUCKET = 5


def distance_bucket(dist: float, bucket_width: int = BUCKET_TILES) -> int:
    """Discretize worker-to-depot Chebyshev distance into compact buckets [0..MAX_BUCKET]."""
    d = max(0.0, float(dist))
    return min(MAX_BUCKET, int(d // max(1, int(bucket_width))))


def bucket_midpoint(bucket: int, bucket_width: int = BUCKET_TILES) -> float:
    """Representative distance (tiles) for a distance bucket."""
    return bucket * bucket_width + bucket_width * 0.5


def _canonical_chain(chain: int | str) -> int:
    return _PHYS._resolve_chain_ware(chain)


@dataclass
class YieldCell:
    """Accumulated fear-normalized (F0) clean monthly observations for one memory key."""

    weight_sum: float = 0.0
    weighted_yield_sum: float = 0.0
    clean_months: int = 0
    rejected_months: int = 0

    @property
    def sample_mean(self) -> float | None:
        if self.weight_sum <= 0.0:
            return None
        return self.weighted_yield_sum / self.weight_sum

    def to_dict(self) -> dict:
        return {
            "weight_sum": round(self.weight_sum, 6),
            "weighted_yield_sum": round(self.weighted_yield_sum, 6),
            "clean_months": int(self.clean_months),
            "rejected_months": int(self.rejected_months),
        }

    @classmethod
    def from_dict(cls, raw: dict) -> "YieldCell":
        return cls(
            weight_sum=float(raw.get("weight_sum", 0.0)),
            weighted_yield_sum=float(raw.get("weighted_yield_sum", 0.0)),
            clean_months=int(raw.get("clean_months", 0)),
            rejected_months=int(raw.get("rejected_months", 0)),
        )


def _chain_fear_scale(
    rules,
    ware: int,
    dist: float,
    fear_level: int,
    skirmish: bool,
) -> float:
    """Exact chain-specific fear ratio `prior(fear) / prior(0)` for consistent normalization.

    Avoids bias on chains with nonlinear fear response (stone quarry cap + ox load, mill
    mutex without negative-fear scaling, fixed-input workshops).
    """
    if fear_level == 0:
        return 1.0
    p0 = _PHYS.worker_cycle_prior(ware, dist, rules, fear_level=0, skirmish=skirmish)
    pf = _PHYS.worker_cycle_prior(ware, dist, rules, fear_level=fear_level, skirmish=skirmish)
    if p0 > 0.0 and pf >= 0.0:
        return pf / p0
    return _PHYS.fear_throughput_multiplier(rules, ware, fear_level, skirmish=skirmish)


class YieldMemory:
    """Empirical-Bayes worker yield store isolated by `(physics_fp, balance_fp, chain, dist_bucket)`."""

    def __init__(self, k0: float = DEFAULT_K0, bucket_width: int = BUCKET_TILES) -> None:
        self.k0 = max(0.0, float(k0))
        self.bucket_width = max(1, int(bucket_width))
        self._cells: dict[tuple[str, str, int, int], YieldCell] = {}

    def key_for(
        self,
        rules,
        chain: int | str,
        dist: float,
    ) -> tuple[str, str, int, int]:
        """Canonical 4-tuple memory key `(physics_fp, balance_fp, ware_id, distance_bucket)`."""
        active = VANILLA if rules is None else rules
        return (
            _FINGERPRINT.physics_fingerprint(active),
            _FINGERPRINT.balance_fingerprint(active),
            _canonical_chain(chain),
            distance_bucket(dist, self.bucket_width),
        )

    def prior(
        self,
        rules,
        chain: int | str,
        dist: float,
        fear_level: int = 0,
        skirmish: bool = True,
    ) -> float:
        """OpenSHC worker-cycle physics prior (gold / worker / game-month)."""
        active = VANILLA if rules is None else rules
        ware = _canonical_chain(chain)
        return _PHYS.worker_cycle_prior(
            ware, dist, active, fear_level=fear_level, skirmish=skirmish
        )

    def observe(
        self,
        rules,
        chain: int | str,
        dist: float,
        observed_yield: float,
        *,
        workers: float = 1.0,
        fear_level: int = 0,
        raided: bool = False,
        storage_blocked: bool = False,
        skirmish: bool = True,
    ) -> bool:
        """Record one month's observed gold/worker yield.

        Returns `True` if accepted into the posterior, `False` if rejected by contamination
        gating (`raided`, `storage_blocked`, non-positive `workers`, or invalid yield).
        """
        active = VANILLA if rules is None else rules
        key = self.key_for(active, chain, dist)
        cell = self._cells.setdefault(key, YieldCell())
        if (
            raided
            or storage_blocked
            or workers <= 0.0
            or not math.isfinite(observed_yield)
            or not math.isfinite(workers)
            or observed_yield < 0.0
        ):
            cell.rejected_months += 1
            return False

        ware = key[2]
        scale = _chain_fear_scale(active, ware, dist, fear_level, skirmish)
        normalized = observed_yield / max(0.1, scale)
        weight = float(workers)
        cell.weight_sum += weight
        cell.weighted_yield_sum += weight * normalized
        cell.clean_months += 1
        return True

    def estimate(
        self,
        rules,
        chain: int | str,
        dist: float,
        *,
        fear_level: int = 0,
        skirmish: bool = True,
    ) -> float:
        """Empirical-Bayes posterior yield (gold / worker / month) scaled to `fear_level`.

        With zero observations returns the exact OpenSHC physics `prior()` directly so
        `abs(estimate - prior) < 1e-9` holds for every chain and fear level. With
        observations, shrinks toward `prior_f0` at neutral fear F0 and scales via the
        exact chain fear ratio `_chain_fear_scale`.
        """
        active = VANILLA if rules is None else rules
        key = self.key_for(active, chain, dist)
        ware = key[2]
        cell = self._cells.get(key)
        if cell is None or cell.weight_sum <= 0.0:
            return _PHYS.worker_cycle_prior(
                ware, dist, active, fear_level=fear_level, skirmish=skirmish
            )
        prior_f0 = _PHYS.worker_cycle_prior(ware, dist, active, fear_level=0, skirmish=skirmish)
        est_f0 = (self.k0 * prior_f0 + cell.weighted_yield_sum) / (self.k0 + cell.weight_sum)
        scale = _chain_fear_scale(active, ware, dist, fear_level, skirmish)
        return est_f0 * scale

    def cell(self, rules, chain: int | str, dist: float) -> YieldCell | None:
        return self._cells.get(self.key_for(rules, chain, dist))

    def cell_count(self) -> int:
        return len(self._cells)

    def to_dict(self) -> dict:
        entries = []
        for (phys_fp, bal_fp, ware, bucket), cell in sorted(self._cells.items()):
            entries.append(
                {
                    "physics_fp": phys_fp,
                    "balance_fp": bal_fp,
                    "chain": ware,
                    "distance_bucket": bucket,
                    **cell.to_dict(),
                }
            )
        return {
            "version": SCHEMA_VERSION,
            "k0": self.k0,
            "bucket_width": self.bucket_width,
            "entries": entries,
        }

    @classmethod
    def from_dict(cls, raw: dict) -> "YieldMemory":
        mem = cls(
            k0=float(raw.get("k0", DEFAULT_K0)),
            bucket_width=int(raw.get("bucket_width", BUCKET_TILES)),
        )
        for entry in raw.get("entries", ()):
            key = (
                str(entry["physics_fp"]),
                str(entry["balance_fp"]),
                int(entry["chain"]),
                int(entry["distance_bucket"]),
            )
            mem._cells[key] = YieldCell.from_dict(entry)
        return mem

    def save(self, path: str) -> None:
        """Atomically persist yield memory to `path` via temp file + fsync + `os.replace()`."""
        target = os.path.abspath(path)
        parent = os.path.dirname(target)
        if parent:
            os.makedirs(parent, exist_ok=True)
        payload = json.dumps(self.to_dict(), ensure_ascii=True, indent=2, sort_keys=True) + "\n"
        fd, tmp_path = tempfile.mkstemp(prefix=".yield_mem_", suffix=".tmp", dir=parent or ".")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                handle.write(payload)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(tmp_path, target)
        except BaseException:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
            raise

    @classmethod
    def load(cls, path: str, *, k0: float = DEFAULT_K0) -> "YieldMemory":
        """Load persisted yield memory from `path`, returning an empty store if absent/corrupt."""
        if not os.path.exists(path):
            return cls(k0=k0)
        try:
            with open(path, encoding="utf-8") as handle:
                raw = json.load(handle)
            if not isinstance(raw, dict):
                return cls(k0=k0)
            return cls.from_dict(raw)
        except (OSError, ValueError, KeyError, TypeError):
            return cls(k0=k0)
