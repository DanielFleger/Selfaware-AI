"""4-Track Strategy Fingerprint, Jensen-Shannon Divergence & QD Diversity Gates.

Grounded in Age-of-Trashcan `evolve_ai.ts` adapted to Stronghold Crusader:
- 4 visible behavioral tracks (summing to weight 1.0):
    * `units`:          0.40 (recruited unit role distribution)
    * `economy_chains`: 0.20 (wood/apple/bread/ale/iron/workshops/mercs share)
    * `fortification`:  0.20 (granary_ring/moat/towers/walls/gates/traps share)
    * `tempo_posture`:  0.20 (raid/boom/turtle/siege/multi_front/ally_support)
- Inter-personality clone gate: `INTER_JSD_HARD = 0.14`, `INTER_JSD_SOFT = 0.22`
- Intra-lineage QD archive: `INTRA_JSD_MIN = 0.015`
- Entropy-collapse mutation surge: `1.75x sigma` when within-lineage entropy drops
  below `H_WITHIN_SURGE_BITS`.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any

TRACK_WEIGHTS: Mapping[str, float] = MappingProxyType(
    {
        "units": 0.40,
        "economy_chains": 0.20,
        "fortification": 0.20,
        "tempo_posture": 0.20,
    }
)

INTER_JSD_HARD = 0.14
INTER_JSD_SOFT = 0.22
INTRA_JSD_MIN = 0.015
INTRA_GENOME_DIST_MIN = 0.030
H_WITHIN_SURGE_BITS = 0.018
MUTATION_SURGE_MULTIPLIER = 1.75
MIN_TRACK_OBSERVED_MASS = 0.25

UNIT_TRACK_KEYS: tuple[str, ...] = (
    "stealth_strike",
    "fire_raider",
    "ranged_dps",
    "heavy_melee",
    "siege_breach",
    "mobile_skirmish",
)
ECO_TRACK_KEYS: tuple[str, ...] = (
    "apple_orchards",
    "bread_chain",
    "ale_inns",
    "weapon_workshops",
    "mercenary_gold",
    "resource_extraction",
)
FORT_TRACK_KEYS: tuple[str, ...] = (
    "granary_ring",
    "moat",
    "towers",
    "full_enclosure",
    "front_wall",
    "minimal_keep",
)
TEMPO_TRACK_KEYS: tuple[str, ...] = (
    "early_raid",
    "eco_boom",
    "turtle_scale",
    "siege_push",
    "multi_front",
    "ally_support",
)

TRACK_SPECS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("units", UNIT_TRACK_KEYS),
    ("economy_chains", ECO_TRACK_KEYS),
    ("fortification", FORT_TRACK_KEYS),
    ("tempo_posture", TEMPO_TRACK_KEYS),
)


def _coerce_nonneg_finite(x: Any, *, context: str) -> float:
    if isinstance(x, bool) or not isinstance(x, (int, float)):
        raise ValueError(f"{context} must be a finite non-negative number, got {type(x).__name__}")
    try:
        fv = float(x)
    except OverflowError as exc:
        raise ValueError(f"{context} overflowed finite float range") from exc
    if not math.isfinite(fv):
        raise ValueError(f"{context} must be finite, got {x!r}")
    if fv < 0.0:
        raise ValueError(f"{context} must be non-negative, got {fv!r}")
    return fv


def normalize_distribution(
    counts: Sequence[float], *, add_none_slot: bool = True
) -> tuple[float, ...]:
    """Normalize finite non-negative counts into a probability distribution.

    Raises `ValueError` on booleans, non-numeric values, non-finite (`NaN`/`Inf`),
    overflowing numeric weights, or negative counts.
    """
    if isinstance(counts, (str, bytes, bytearray)) or not isinstance(counts, Sequence):
        raise ValueError("Distribution counts must be a numeric sequence")
    vals = [_coerce_nonneg_finite(x, context="distribution count") for x in counts]
    try:
        total = math.fsum(vals)
    except OverflowError as exc:
        raise ValueError("Distribution counts overflowed to non-finite total") from exc
    if not math.isfinite(total):
        raise ValueError("Distribution counts overflowed to non-finite total")
    if total <= 1e-12:
        if add_none_slot:
            return tuple([0.0] * len(vals) + [1.0])
        u = 1.0 / max(1, len(vals))
        return tuple([u] * len(vals))
    norm = [v / total for v in vals]
    if add_none_slot:
        norm.append(0.0)
    return tuple(norm)


def shannon_entropy_bits(p: Sequence[float]) -> float:
    """Shannon entropy H(P) in bits (base-2 log)."""
    h = 0.0
    for v in p:
        if v > 1e-12:
            h -= v * math.log2(v)
    return max(0.0, h)


def _validate_prob_vector(p: Sequence[float], *, name: str) -> list[float]:
    if isinstance(p, (str, bytes, bytearray)) or not isinstance(p, Sequence):
        raise ValueError(f"{name} must be a numeric sequence")
    if len(p) == 0:
        raise ValueError(f"{name} must be non-empty")
    vals = [_coerce_nonneg_finite(x, context=name) for x in p]
    total = sum(vals)
    if not math.isfinite(total) or total <= 1e-12:
        raise ValueError(f"{name} must have positive finite mass, got total={total!r}")
    if abs(total - 1.0) > 1e-3:
        raise ValueError(f"{name} must sum to 1.0 (+-1e-3), got {total:.6f}")
    return vals


def jsd_pair_bits(p: Sequence[float], q: Sequence[float]) -> float:
    """Pairwise Jensen-Shannon Divergence in bits in [0.0, 1.0].

    Rejects empty, mismatched, negative, non-finite, zero-mass, or unnormalized vectors.
    """
    pv = _validate_prob_vector(p, name="p")
    qv = _validate_prob_vector(q, name="q")
    if len(pv) != len(qv):
        raise ValueError(f"Distribution lengths must match: {len(pv)} vs {len(qv)}")
    d = 0.0
    for pi, qi in zip(pv, qv, strict=True):
        mi = 0.5 * (pi + qi)
        if mi <= 1e-12:
            continue
        if pi > 1e-12:
            d += 0.5 * pi * math.log2(pi / mi)
        if qi > 1e-12:
            d += 0.5 * qi * math.log2(qi / mi)
    return max(0.0, min(1.0, d))


def multi_jsd_bits(dists: Sequence[Sequence[float]]) -> float:
    """Generalized multi-distribution JSD: H(mean(P_i)) - mean(H(P_i)) in bits."""
    k = len(dists)
    if k <= 1:
        return 0.0
    dim = len(dists[0])
    mean = [0.0] * dim
    avg_h = 0.0
    for dist in dists:
        avg_h += shannon_entropy_bits(dist) / k
        for j, v in enumerate(dist):
            mean[j] += v / k
    return max(0.0, shannon_entropy_bits(mean) - avg_h)


@dataclass(frozen=True)
class StrategyFingerprint:
    """Immutable 4-track visible strategy fingerprint for one AI candidate or personality."""

    units: tuple[float, ...]
    economy_chains: tuple[float, ...]
    fortification: tuple[float, ...]
    tempo_posture: tuple[float, ...]

    @classmethod
    def from_counts(
        cls,
        *,
        units: Mapping[str, float],
        economy_chains: Mapping[str, float],
        fortification: Mapping[str, float],
        tempo_posture: Mapping[str, float],
    ) -> StrategyFingerprint:
        return cls(
            units=normalize_distribution(
                [units.get(k, 0.0) for k in UNIT_TRACK_KEYS], add_none_slot=True
            ),
            economy_chains=normalize_distribution(
                [economy_chains.get(k, 0.0) for k in ECO_TRACK_KEYS], add_none_slot=True
            ),
            fortification=normalize_distribution(
                [fortification.get(k, 0.0) for k in FORT_TRACK_KEYS], add_none_slot=True
            ),
            tempo_posture=normalize_distribution(
                [tempo_posture.get(k, 0.0) for k in TEMPO_TRACK_KEYS], add_none_slot=True
            ),
        )


@dataclass(frozen=True)
class FingerprintValidationResult:
    """Structured result of strict `StrategyFingerprint` validation."""

    valid: bool
    reasons: tuple[str, ...]
    observed_track_masses: Mapping[str, float]
    total_observed_mass: float

    def __bool__(self) -> bool:
        return self.valid


def validate_fingerprint(
    fp: Any,
    *,
    require_all_tracks: bool = True,
    min_track_observed_mass: float = MIN_TRACK_OBSERVED_MASS,
) -> FingerprintValidationResult:
    """Strictly validate that `fp` is a non-empty, finite, non-negative, normalized
    `StrategyFingerprint` backed by sufficient per-track observed behavioral mass
    (default `min_track_observed_mass = 0.25`, rejecting sparse `99.9999% none`
    padded clones with `insufficient_observed_mass:<track>`)."""
    if not isinstance(fp, StrategyFingerprint):
        return FingerprintValidationResult(
            valid=False,
            reasons=(f"not_strategy_fingerprint:{type(fp).__name__}",),
            observed_track_masses=MappingProxyType({}),
            total_observed_mass=0.0,
        )

    try:
        min_obs = float(min_track_observed_mass)
    except (TypeError, ValueError, OverflowError):
        min_obs = MIN_TRACK_OBSERVED_MASS
    if not math.isfinite(min_obs) or min_obs < 0.0:
        min_obs = MIN_TRACK_OBSERVED_MASS

    reasons: list[str] = []
    obs_masses: dict[str, float] = {}
    for track_name, track_keys in TRACK_SPECS:
        vec = getattr(fp, track_name, None)
        if isinstance(vec, (str, bytes, bytearray)) or not isinstance(vec, Sequence):
            reasons.append(f"invalid_track_type:{track_name}")
            obs_masses[track_name] = 0.0
            continue
        n_keys = len(track_keys)
        if len(vec) == 0:
            reasons.append(f"empty_track:{track_name}")
            obs_masses[track_name] = 0.0
            continue
        if len(vec) != n_keys + 1:
            reasons.append(f"invalid_track_length:{track_name}({len(vec)}!={n_keys + 1})")
            obs_masses[track_name] = 0.0
            continue

        floats: list[float] = []
        track_bad = False
        for elem in vec:
            if isinstance(elem, bool) or not isinstance(elem, (int, float)):
                reasons.append(f"invalid_value_type:{track_name}")
                track_bad = True
                break
            try:
                fv = float(elem)
            except OverflowError:
                reasons.append(f"non_finite_value:{track_name}")
                track_bad = True
                break
            if not math.isfinite(fv):
                reasons.append(f"non_finite_value:{track_name}")
                track_bad = True
                break
            if fv < 0.0:
                reasons.append(f"negative_value:{track_name}")
                track_bad = True
                break
            floats.append(fv)

        if track_bad:
            obs_masses[track_name] = 0.0
            continue

        try:
            total = math.fsum(floats)
        except OverflowError:
            reasons.append(f"non_finite_value:{track_name}")
            obs_masses[track_name] = 0.0
            continue
        if not math.isfinite(total) or total <= 1e-12:
            reasons.append(f"zero_mass_track:{track_name}")
            obs_masses[track_name] = 0.0
            continue
        if abs(total - 1.0) > 1e-3:
            reasons.append(f"unnormalized_track:{track_name}({total:.6f})")
            obs_masses[track_name] = 0.0
            continue

        # Observed mass excludes the trailing synthetic `none` slot (index `n_keys`).
        obs_mass = math.fsum(floats[:n_keys])
        obs_masses[track_name] = round(obs_mass, 6)
        if obs_mass <= 1e-12:
            if require_all_tracks:
                reasons.append(f"empty_evidence_track:{track_name}")
        elif obs_mass + 1e-9 < min_obs and require_all_tracks:
            reasons.append(f"insufficient_observed_mass:{track_name}")

    total_obs = round(sum(obs_masses.values()), 6)
    if total_obs <= 1e-12:
        reasons.append("empty_fingerprint_no_evidence")
    elif not require_all_tracks and total_obs + 1e-9 < min_obs:
        reasons.append("insufficient_observed_mass:total")

    dedup = tuple(dict.fromkeys(reasons))
    return FingerprintValidationResult(
        valid=(len(dedup) == 0),
        reasons=dedup,
        observed_track_masses=MappingProxyType(obs_masses),
        total_observed_mass=total_obs,
    )


def _normalized_observed_track(
    vec: Sequence[float], n_keys: int, *, track_name: str
) -> list[float]:
    """Extract and re-normalize observed behavior slots `[:n_keys]` to sum to `1.0`.

    Excludes the trailing synthetic `none` slot (`vec[n_keys]`) so `none`-slot padding
    can NEVER inflate pairwise Jensen-Shannon Divergence between identical behaviors.
    """
    obs = [_coerce_nonneg_finite(x, context=f"{track_name} observed slot") for x in vec[:n_keys]]
    total = math.fsum(obs)
    if not math.isfinite(total) or total <= 1e-12:
        raise ValueError(f"Track '{track_name}' has no positive observed mass")
    return [v / total for v in obs]


@dataclass(frozen=True)
class JsdBreakdown:
    composite: float
    units: float
    economy_chains: float
    fortification: float
    tempo_posture: float


def composite_jsd(
    a: StrategyFingerprint,
    b: StrategyFingerprint,
    *,
    min_track_observed_mass: float = MIN_TRACK_OBSERVED_MASS,
) -> JsdBreakdown:
    """Weighted 4-track composite Jensen-Shannon Divergence in bits over observed behavior.

    1. Validates both fingerprints strictly (including per-track evidence coverage
       `>= min_track_observed_mass`).
    2. Re-normalizes each track's observed behavior slots `[:n_keys]` to sum to `1.0`
       (excluding the synthetic `none` slot), guaranteeing that identical observed
       behavioral proportions ALWAYS score JSD `0.00` regardless of `none` padding.
    """
    va = validate_fingerprint(a, min_track_observed_mass=min_track_observed_mass)
    if not va.valid:
        raise ValueError(f"Invalid StrategyFingerprint 'a': {', '.join(va.reasons)}")
    vb = validate_fingerprint(b, min_track_observed_mass=min_track_observed_mass)
    if not vb.valid:
        raise ValueError(f"Invalid StrategyFingerprint 'b': {', '.join(vb.reasons)}")
    track_jsds: dict[str, float] = {}
    for track_name, keys in TRACK_SPECS:
        va_vec = getattr(a, track_name)
        vb_vec = getattr(b, track_name)
        if len(va_vec) != len(vb_vec):
            raise ValueError(
                f"Mismatched track length for '{track_name}': {len(va_vec)} vs {len(vb_vec)}"
            )
        n_keys = len(keys)
        obs_a = _normalized_observed_track(va_vec, n_keys, track_name=track_name)
        obs_b = _normalized_observed_track(vb_vec, n_keys, track_name=track_name)
        track_jsds[track_name] = jsd_pair_bits(obs_a, obs_b)
    u = track_jsds["units"]
    e = track_jsds["economy_chains"]
    f = track_jsds["fortification"]
    t = track_jsds["tempo_posture"]
    comp = (
        TRACK_WEIGHTS["units"] * u
        + TRACK_WEIGHTS["economy_chains"] * e
        + TRACK_WEIGHTS["fortification"] * f
        + TRACK_WEIGHTS["tempo_posture"] * t
    )
    return JsdBreakdown(
        composite=round(comp, 6),
        units=round(u, 6),
        economy_chains=round(e, 6),
        fortification=round(f, 6),
        tempo_posture=round(t, 6),
    )


def average_fingerprints(fps: Sequence[StrategyFingerprint]) -> StrategyFingerprint:
    """Compute the centroid fingerprint across multiple matches or elites."""
    if not fps:
        raise ValueError("Cannot average an empty sequence of StrategyFingerprints")
    k = float(len(fps))

    def _avg(vecs: Sequence[tuple[float, ...]]) -> tuple[float, ...]:
        dim = len(vecs[0])
        out = [0.0] * dim
        for v in vecs:
            for j, x in enumerate(v):
                out[j] += x / k
        return tuple(out)

    return StrategyFingerprint(
        units=_avg([f.units for f in fps]),
        economy_chains=_avg([f.economy_chains for f in fps]),
        fortification=_avg([f.fortification for f in fps]),
        tempo_posture=_avg([f.tempo_posture for f in fps]),
    )


def multi_fingerprint_entropy_bits(fps: Sequence[StrategyFingerprint]) -> float:
    """Composite multi-JSD population entropy (in bits) across a set of fingerprints."""
    if len(fps) <= 1:
        return 0.0
    return (
        TRACK_WEIGHTS["units"] * multi_jsd_bits([f.units for f in fps])
        + TRACK_WEIGHTS["economy_chains"] * multi_jsd_bits([f.economy_chains for f in fps])
        + TRACK_WEIGHTS["fortification"] * multi_jsd_bits([f.fortification for f in fps])
        + TRACK_WEIGHTS["tempo_posture"] * multi_jsd_bits([f.tempo_posture for f in fps])
    )


def jsd_matrix(
    named_fps: Mapping[str, StrategyFingerprint],
    *,
    min_track_observed_mass: float = MIN_TRACK_OBSERVED_MASS,
) -> dict[str, dict[str, JsdBreakdown]]:
    """Compute full pairwise JSD breakdown matrix across named personalities.

    Validates every key and entry up front so mixed/non-string IDs or invalid/sparse
    fingerprints always raise `ValueError` (never uncaught `TypeError` or `OverflowError`).
    """
    if not isinstance(named_fps, Mapping):
        raise ValueError(f"named_fps must be a Mapping, got {type(named_fps).__name__}")
    raw_keys = list(named_fps.keys())
    bad_keys = [k for k in raw_keys if not isinstance(k, str) or not k]
    if bad_keys:
        raise ValueError(
            "Invalid personality/champion ID(s) in named_fps: "
            + ", ".join(f"{k!r} ({type(k).__name__})" for k in bad_keys)
        )
    names = sorted(raw_keys)
    for name in names:
        vres = validate_fingerprint(
            named_fps[name], min_track_observed_mass=min_track_observed_mass
        )
        if not vres.valid:
            raise ValueError(f"Invalid StrategyFingerprint for '{name}': {', '.join(vres.reasons)}")
    matrix: dict[str, dict[str, JsdBreakdown]] = {n: {} for n in names}
    for a in names:
        for b in names:
            if a == b:
                matrix[a][b] = JsdBreakdown(0.0, 0.0, 0.0, 0.0, 0.0)
            else:
                matrix[a][b] = composite_jsd(
                    named_fps[a],
                    named_fps[b],
                    min_track_observed_mass=min_track_observed_mass,
                )
    return matrix


# ---------------------------------------------------------------------------
# Inter-Personality Clone Gate, Intra-Lineage QD Archive & Entropy Surge
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class InterCloneDecision:
    rejected: bool
    penalty: float
    min_jsd: float
    closest_personality: str | None
    status: str  # "OK" | "SOFT_WARN" | "HARD_REJECT" | "INVALID_FINGERPRINT"


def evaluate_inter_clone_gate(
    candidate_fp: StrategyFingerprint,
    other_personality_elites: Mapping[str, Sequence[StrategyFingerprint]],
    *,
    hard_threshold: float = INTER_JSD_HARD,
    soft_threshold: float = INTER_JSD_SOFT,
    min_track_observed_mass: float = MIN_TRACK_OBSERVED_MASS,
) -> InterCloneDecision:
    """Evaluate inter-personality anti-clone gate (`HARD = 0.14`, `SOFT = 0.22`).

    Fails closed (`rejected=True`, `status='INVALID_FINGERPRINT'`) if `candidate_fp`,
    `other_personality_elites`, or any compared elite fingerprint is empty, sparse
    (`observed_mass < min_track_observed_mass`), negative, non-finite, overflowing,
    unnormalized, or carries malformed champion IDs.
    """
    try:
        cand_valid = validate_fingerprint(
            candidate_fp, min_track_observed_mass=min_track_observed_mass
        ).valid
    except (TypeError, ValueError, OverflowError):
        cand_valid = False
    if not cand_valid:
        return InterCloneDecision(True, 1.0, 0.0, None, "INVALID_FINGERPRINT")
    if not isinstance(other_personality_elites, Mapping):
        return InterCloneDecision(True, 1.0, 0.0, None, "INVALID_FINGERPRINT")
    min_jsd = float("inf")
    closest: str | None = None
    for other_id, elites in other_personality_elites.items():
        if not isinstance(other_id, str) or not other_id:
            return InterCloneDecision(True, 1.0, 0.0, None, "INVALID_FINGERPRINT")
        if isinstance(elites, (str, bytes, bytearray)) or not isinstance(elites, Sequence):
            return InterCloneDecision(True, 1.0, 0.0, other_id, "INVALID_FINGERPRINT")
        for fp in elites:
            try:
                if not validate_fingerprint(
                    fp, min_track_observed_mass=min_track_observed_mass
                ).valid:
                    return InterCloneDecision(True, 1.0, 0.0, other_id, "INVALID_FINGERPRINT")
                d = composite_jsd(
                    candidate_fp,
                    fp,
                    min_track_observed_mass=min_track_observed_mass,
                ).composite
            except (TypeError, ValueError, OverflowError):
                return InterCloneDecision(True, 1.0, 0.0, other_id, "INVALID_FINGERPRINT")
            if d < min_jsd:
                min_jsd = d
                closest = other_id

    if not math.isfinite(min_jsd):
        return InterCloneDecision(False, 0.0, 0.5, None, "OK")

    if min_jsd < hard_threshold:
        penalty = 0.60 + (hard_threshold - min_jsd) * 2.0
        return InterCloneDecision(
            True, round(penalty, 6), round(min_jsd, 6), closest, "HARD_REJECT"
        )
    if min_jsd < soft_threshold:
        frac = (soft_threshold - min_jsd) / max(1e-9, soft_threshold - hard_threshold)
        penalty = 0.32 * frac * frac
        return InterCloneDecision(False, round(penalty, 6), round(min_jsd, 6), closest, "SOFT_WARN")
    return InterCloneDecision(False, 0.0, round(min_jsd, 6), closest, "OK")


@dataclass(frozen=True)
class ArchiveCandidate:
    candidate_id: str
    fitness: float
    fingerprint: StrategyFingerprint
    genome_vector: tuple[float, ...]
    inter_clone_rejected: bool = False
    payload: Any = None


def _euclidean_rms(a: Sequence[float], b: Sequence[float]) -> float:
    if not a or len(a) != len(b):
        return 0.0
    return math.sqrt(sum((x - y) ** 2 for x, y in zip(a, b, strict=True)) / len(a))


def select_intra_lineage_archive(
    candidates: Sequence[ArchiveCandidate],
    *,
    mu: int = 3,
    intra_jsd_min: float = INTRA_JSD_MIN,
    intra_genome_min: float = INTRA_GENOME_DIST_MIN,
) -> list[ArchiveCandidate]:
    """Greedy Quality-Diversity selection keeping up to `mu` diverse non-clone lineages.

    Hard-rejected clones (`inter_clone_rejected=True`, JSD < `INTER_JSD_HARD`) are NEVER
    re-admitted even when fewer than `mu` candidates survive; callers should trigger a
    mutation surge on the next generation when `len(selected) < mu`.
    """
    non_clones = [c for c in candidates if not c.inter_clone_rejected]
    pool = sorted(
        non_clones,
        key=lambda c: (-c.fitness, c.candidate_id),
    )
    if not pool:
        return []

    selected: list[ArchiveCandidate] = [pool.pop(0)]
    while len(selected) < mu and pool:
        rank_weight = 0.35 if len(selected) == 1 else 0.45
        best_idx = -1
        best_score = -float("inf")

        # Pass 1: strictly satisfy behavioral JSD >= INTRA_JSD_MIN & genotype distance
        for idx, cand in enumerate(pool):
            min_jsd = min(
                composite_jsd(cand.fingerprint, s.fingerprint).composite for s in selected
            )
            min_gen = min(_euclidean_rms(cand.genome_vector, s.genome_vector) for s in selected)
            if min_jsd >= intra_jsd_min and min_gen >= intra_genome_min:
                qd_score = cand.fitness + rank_weight * min(0.15, min_jsd)
                if qd_score > best_score:
                    best_score = qd_score
                    best_idx = idx

        # Pass 2 fallback: reward diversity strongly while penalizing exact genotype duplicates
        if best_idx < 0:
            for idx, cand in enumerate(pool):
                min_jsd = min(
                    composite_jsd(cand.fingerprint, s.fingerprint).composite for s in selected
                )
                min_gen = min(_euclidean_rms(cand.genome_vector, s.genome_vector) for s in selected)
                dup_pen = -2.0 if min_gen < 1e-4 else 0.0
                qd_score = cand.fitness + 2.2 * min_jsd + 0.25 * min_gen + dup_pen
                if qd_score > best_score:
                    best_score = qd_score
                    best_idx = idx

        selected.append(pool.pop(max(0, best_idx)))

    return selected


def compute_mutation_sigma(
    base_sigma: float,
    within_entropy_bits: float,
    *,
    surge_threshold_bits: float = H_WITHIN_SURGE_BITS,
    surge_multiplier: float = MUTATION_SURGE_MULTIPLIER,
) -> tuple[float, bool]:
    """Return `(effective_sigma, surge_triggered)`: applies `1.75x` surge on entropy collapse."""
    if within_entropy_bits < surge_threshold_bits:
        return round(base_sigma * surge_multiplier, 6), True
    return round(base_sigma, 6), False
