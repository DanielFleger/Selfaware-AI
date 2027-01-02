"""Invalidation-safe lazy Concept DAG with provenance tracking and epoch resets.

Modeled on Marjapussi `concept-store.md` and Age-of-Trashcan's `fact` / `derived`
dependency model:
- Every value carries an immutable `Provenance(kind, tick, age_ticks, coverage, deps)`.
- Changing an input invalidates ONLY its transitive dependents (narrow invalidation).
- Setting an input to an equal value does NOT invalidate anything.
- Calling `begin_epoch(load_epoch)` hard-resets all cached state when a match
  restarts or reloads so zero stale data crosses match boundaries.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Literal

ProvenanceKind = Literal["PROVEN", "ESTIMATE", "UNKNOWN"]
VALID_PROVENANCE_KINDS: frozenset[str] = frozenset({"PROVEN", "ESTIMATE", "UNKNOWN"})

ComputeFn = Callable[[Mapping[str, "ConceptValue"], int], Any]


class StaleIdentityError(ValueError):
    """Raised fail-closed when a read/write or cached value mismatches `(instance, session, epoch, observer)`."""


@dataclass(frozen=True)
class StoreIdentity:
    """Canonical `(instance_id, session_id, load_epoch, observer_slot)` scope key."""

    instance_id: int = 0
    session_id: str = "default"
    load_epoch: int = 0
    observer_slot: int = 0

    def as_tuple(self) -> tuple[int, str, int, int]:
        return (self.instance_id, self.session_id, self.load_epoch, self.observer_slot)


@dataclass(frozen=True)
class Provenance:
    """Explicit epistemic metadata attached to every concept value."""

    kind: ProvenanceKind
    tick: int
    age_ticks: int
    coverage: float
    deps: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if self.kind not in VALID_PROVENANCE_KINDS:
            raise ValueError(f"Invalid Provenance.kind '{self.kind}'")
        if not (0.0 <= self.coverage <= 1.0):
            raise ValueError(f"Provenance.coverage must be in [0, 1], got {self.coverage}")
        if self.age_ticks < 0:
            raise ValueError(f"Provenance.age_ticks must be >= 0, got {self.age_ticks}")

    def at_tick(self, current_tick: int) -> Provenance:
        """Return a view of this provenance with `age_ticks` updated for `current_tick`."""
        age = max(0, current_tick - self.tick)
        if age == self.age_ticks:
            return self
        return Provenance(
            kind=self.kind,
            tick=self.tick,
            age_ticks=age,
            coverage=self.coverage,
            deps=self.deps,
        )


@dataclass(frozen=True)
class ConceptValue:
    """Immutable value + provenance + monotonic version + owning identity stored in a `ConceptStore`."""

    name: str
    value: Any
    provenance: Provenance
    version: int
    identity: StoreIdentity | None = None

    def at_tick(self, current_tick: int) -> ConceptValue:
        updated = self.provenance.at_tick(current_tick)
        if updated is self.provenance:
            return self
        return ConceptValue(
            name=self.name,
            value=self.value,
            provenance=updated,
            version=self.version,
            identity=self.identity,
        )


@dataclass(frozen=True)
class _ConceptNode:
    name: str
    deps: tuple[str, ...]
    compute: ComputeFn | None
    default_kind: ProvenanceKind


def _merge_provenance_kind(
    default_kind: ProvenanceKind, dep_values: Sequence[ConceptValue]
) -> ProvenanceKind:
    kinds = {default_kind, *(d.provenance.kind for d in dep_values)}
    if "UNKNOWN" in kinds:
        return "UNKNOWN"
    if "ESTIMATE" in kinds:
        return "ESTIMATE"
    return "PROVEN"


class ConceptStore:
    """Lazy, invalidation-safe DAG of concepts scoped to `(instance, session, epoch, observer)`."""

    def __init__(
        self,
        *,
        seat: int = 0,
        load_epoch: int = 0,
        instance_id: int = 0,
        session_id: str = "default",
        observer_slot: int | None = None,
    ) -> None:
        eff_observer = int(seat) if observer_slot is None else int(observer_slot)
        self.seat = eff_observer
        self._load_epoch = int(load_epoch)
        self._identity = StoreIdentity(
            instance_id=int(instance_id),
            session_id=str(session_id),
            load_epoch=self._load_epoch,
            observer_slot=eff_observer,
        )
        self._current_tick = 0
        self._nodes: dict[str, _ConceptNode] = {}
        self._dependents: dict[str, set[str]] = {}
        self._values: dict[str, ConceptValue] = {}
        self._dirty: set[str] = set()
        self._versions: dict[str, int] = {}
        self._compute_counts: dict[str, int] = {}
        self._epoch_resets = 0

    @property
    def identity(self) -> StoreIdentity:
        return self._identity

    @property
    def instance_id(self) -> int:
        return self._identity.instance_id

    @property
    def session_id(self) -> str:
        return self._identity.session_id

    @property
    def observer_slot(self) -> int:
        return self._identity.observer_slot

    @property
    def load_epoch(self) -> int:
        return self._load_epoch

    @property
    def epoch_resets(self) -> int:
        return self._epoch_resets

    def assert_identity(
        self,
        *,
        expected_identity: StoreIdentity | tuple[int, str, int, int] | None = None,
        instance_id: int | None = None,
        session_id: str | None = None,
        load_epoch: int | None = None,
        observer_slot: int | None = None,
    ) -> None:
        """Fail closed if any provided identity coordinate disagrees with this store's active scope."""
        if expected_identity is not None:
            if isinstance(expected_identity, StoreIdentity):
                exp = expected_identity
            else:
                exp = StoreIdentity(
                    instance_id=int(expected_identity[0]),
                    session_id=str(expected_identity[1]),
                    load_epoch=int(expected_identity[2]),
                    observer_slot=int(expected_identity[3]),
                )
            if exp != self._identity:
                raise StaleIdentityError(
                    f"Stale/mismatched store identity: expected={exp}, active={self._identity}"
                )
        if instance_id is not None and int(instance_id) != self._identity.instance_id:
            raise StaleIdentityError(
                f"Mismatched instance_id={instance_id} != active={self._identity.instance_id}"
            )
        if session_id is not None and str(session_id) != self._identity.session_id:
            raise StaleIdentityError(
                f"Mismatched session_id={session_id!r} != active={self._identity.session_id!r}"
            )
        if load_epoch is not None and int(load_epoch) != self._identity.load_epoch:
            raise StaleIdentityError(
                f"Mismatched load_epoch={load_epoch} != active={self._identity.load_epoch}"
            )
        if observer_slot is not None and int(observer_slot) != self._identity.observer_slot:
            raise StaleIdentityError(
                f"Mismatched observer_slot={observer_slot} != active={self._identity.observer_slot}"
            )

    def is_current(self, value: ConceptValue) -> bool:
        """True iff `value` belongs to the active `(instance, session, epoch, observer)` and version."""
        if value.identity != self._identity:
            return False
        cur = self._values.get(value.name)
        return cur is not None and cur.version == value.version and value.name not in self._dirty

    def validate_value(self, value: ConceptValue) -> None:
        """Raise `StaleIdentityError` if `value` came from a stale session/epoch/observer or version."""
        if value.identity != self._identity:
            raise StaleIdentityError(
                f"Stale ConceptValue '{value.name}' identity={value.identity} != active={self._identity}"
            )
        if not self.is_current(value):
            raise StaleIdentityError(
                f"Stale ConceptValue '{value.name}' version={value.version} invalidated in {self._identity}"
            )

    def register_input(self, name: str, *, kind: ProvenanceKind = "PROVEN") -> None:
        """Register an L0/source input node."""
        if kind not in VALID_PROVENANCE_KINDS:
            raise ValueError(f"Invalid kind '{kind}'")
        if name in self._nodes:
            raise ValueError(f"Concept '{name}' is already registered")
        self._nodes[name] = _ConceptNode(name=name, deps=(), compute=None, default_kind=kind)
        self._dependents.setdefault(name, set())
        self._versions[name] = 0
        self._compute_counts[name] = 0

    def register_concept(
        self,
        name: str,
        deps: Sequence[str],
        compute: ComputeFn,
        *,
        kind: ProvenanceKind = "PROVEN",
    ) -> None:
        """Register a derived concept node depending strictly on `deps`."""
        if kind not in VALID_PROVENANCE_KINDS:
            raise ValueError(f"Invalid kind '{kind}'")
        if name in self._nodes:
            raise ValueError(f"Concept '{name}' is already registered")
        dep_tuple = tuple(dict.fromkeys(deps))
        for dep in dep_tuple:
            if dep == name:
                raise ValueError(f"Self-dependency cycle on concept '{name}'")
            if dep not in self._nodes:
                raise KeyError(f"Unknown dependency '{dep}' for concept '{name}'")
        # Check for cycle via reachability from `name` (impossible on new node unless mutated)
        self._nodes[name] = _ConceptNode(
            name=name,
            deps=dep_tuple,
            compute=compute,
            default_kind=kind,
        )
        self._dependents.setdefault(name, set())
        for dep in dep_tuple:
            self._dependents.setdefault(dep, set()).add(name)
        self._dirty.add(name)
        self._versions[name] = 0
        self._compute_counts[name] = 0

    def dependents_of(self, name: str) -> frozenset[str]:
        """Return all transitive dependent concept names downstream of `name`."""
        if name not in self._nodes:
            raise KeyError(f"Unknown concept '{name}'")
        visited: set[str] = set()
        stack = list(self._dependents.get(name, ()))
        while stack:
            cur = stack.pop()
            if cur in visited:
                continue
            visited.add(cur)
            stack.extend(self._dependents.get(cur, ()))
        return frozenset(visited)

    def begin_epoch(
        self,
        load_epoch: int,
        *,
        tick: int = 0,
        instance_id: int | None = None,
        session_id: str | None = None,
        observer_slot: int | None = None,
    ) -> bool:
        """Advance/reset the store when `(instance_id, session_id, load_epoch, observer_slot)` changes.

        Identical ticks and unit IDs across two sessions or reloads trigger a full cache reset
        and version bump. Returns True if a reset occurred, False if identity is unchanged.
        """
        new_identity = StoreIdentity(
            instance_id=(self._identity.instance_id if instance_id is None else int(instance_id)),
            session_id=(self._identity.session_id if session_id is None else str(session_id)),
            load_epoch=int(load_epoch),
            observer_slot=(
                self._identity.observer_slot if observer_slot is None else int(observer_slot)
            ),
        )
        if new_identity == self._identity:
            self._current_tick = int(tick)
            return False
        self._identity = new_identity
        self._load_epoch = new_identity.load_epoch
        self.seat = new_identity.observer_slot
        self._current_tick = int(tick)
        self._values.clear()
        self._dirty = {name for name, node in self._nodes.items() if node.compute is not None}
        for name in self._versions:
            self._versions[name] += 1
        self._epoch_resets += 1
        return True

    def set_input(
        self,
        name: str,
        value: Any,
        *,
        tick: int,
        coverage: float = 1.0,
        kind: ProvenanceKind | None = None,
        expected_identity: StoreIdentity | tuple[int, str, int, int] | None = None,
        instance_id: int | None = None,
        session_id: str | None = None,
        load_epoch: int | None = None,
        observer_slot: int | None = None,
    ) -> bool:
        """Update an input node. Returns True if value/kind/coverage changed and invalidated dependents."""
        self.assert_identity(
            expected_identity=expected_identity,
            instance_id=instance_id,
            session_id=session_id,
            load_epoch=load_epoch,
            observer_slot=observer_slot,
        )
        node = self._nodes.get(name)
        if node is None:
            raise KeyError(f"Unknown input '{name}'")
        if node.compute is not None:
            raise TypeError(f"Cannot set_input on derived concept '{name}'")
        self._current_tick = max(self._current_tick, int(tick))
        eff_kind = kind or node.default_kind
        existing = self._values.get(name)
        if (
            existing is not None
            and existing.identity == self._identity
            and existing.value == value
            and existing.provenance.kind == eff_kind
            and abs(existing.provenance.coverage - coverage) <= 1e-12
        ):
            # Unchanged input: preserve cached dependents without invalidating!
            return False
        next_ver = self._versions.get(name, 0) + 1
        self._versions[name] = next_ver
        self._values[name] = ConceptValue(
            name=name,
            value=value,
            provenance=Provenance(
                kind=eff_kind,
                tick=int(tick),
                age_ticks=0,
                coverage=float(coverage),
                deps=(),
            ),
            version=next_ver,
            identity=self._identity,
        )
        # Narrow invalidation: ONLY transitive dependents of `name` become dirty.
        for dep_name in self.dependents_of(name):
            self._dirty.add(dep_name)
        return True

    def invalidate(self, name: str) -> frozenset[str]:
        """Explicitly invalidate `name` (if derived) and all its transitive dependents."""
        if name not in self._nodes:
            raise KeyError(f"Unknown concept '{name}'")
        affected = set(self.dependents_of(name))
        if self._nodes[name].compute is not None:
            affected.add(name)
        self._dirty.update(affected)
        return frozenset(affected)

    def get(
        self,
        name: str,
        *,
        current_tick: int | None = None,
        expected_identity: StoreIdentity | tuple[int, str, int, int] | None = None,
        instance_id: int | None = None,
        session_id: str | None = None,
        load_epoch: int | None = None,
        observer_slot: int | None = None,
    ) -> ConceptValue:
        """Lazily evaluate `name` if missing or dirty, otherwise return the cached value."""
        self.assert_identity(
            expected_identity=expected_identity,
            instance_id=instance_id,
            session_id=session_id,
            load_epoch=load_epoch,
            observer_slot=observer_slot,
        )
        node = self._nodes.get(name)
        if node is None:
            raise KeyError(f"Unknown concept '{name}'")
        tick_now = self._current_tick if current_tick is None else int(current_tick)
        if tick_now > self._current_tick:
            self._current_tick = tick_now

        if node.compute is None:
            val = self._values.get(name)
            if val is None or val.identity != self._identity:
                return ConceptValue(
                    name=name,
                    value=None,
                    provenance=Provenance(
                        kind="UNKNOWN",
                        tick=tick_now,
                        age_ticks=0,
                        coverage=0.0,
                        deps=(),
                    ),
                    version=self._versions.get(name, 0),
                    identity=self._identity,
                )
            return val.at_tick(tick_now)

        cached = self._values.get(name)
        if name not in self._dirty and cached is not None and cached.identity == self._identity:
            return cached.at_tick(tick_now)

        dep_map: dict[str, ConceptValue] = {
            dep: self.get(dep, current_tick=tick_now) for dep in node.deps
        }
        result = node.compute(dep_map, tick_now)
        self._compute_counts[name] = self._compute_counts.get(name, 0) + 1
        next_ver = self._versions.get(name, 0) + 1
        self._versions[name] = next_ver

        if isinstance(result, tuple) and len(result) == 2 and isinstance(result[1], Provenance):
            val_obj, prov = result
        else:
            val_obj = result
            dep_vals = tuple(dep_map.values())
            merged_kind = _merge_provenance_kind(node.default_kind, dep_vals)
            min_cov = min((d.provenance.coverage for d in dep_vals), default=1.0)
            newest_tick = max((d.provenance.tick for d in dep_vals), default=tick_now)
            prov = Provenance(
                kind=merged_kind,
                tick=newest_tick,
                age_ticks=max(0, tick_now - newest_tick),
                coverage=min_cov,
                deps=node.deps,
            )

        cv = ConceptValue(
            name=name,
            value=val_obj,
            provenance=prov,
            version=next_ver,
            identity=self._identity,
        )
        self._values[name] = cv
        self._dirty.discard(name)
        return cv.at_tick(tick_now)

    def compute_count(self, name: str) -> int:
        """How many times derived concept `name` has been recomputed."""
        return self._compute_counts.get(name, 0)

    def is_dirty(self, name: str) -> bool:
        return name in self._dirty

    def stats(self) -> dict[str, Any]:
        return {
            "seat": self.seat,
            "instance_id": self._identity.instance_id,
            "session_id": self._identity.session_id,
            "load_epoch": self._load_epoch,
            "observer_slot": self._identity.observer_slot,
            "identity": self._identity.as_tuple(),
            "epoch_resets": self._epoch_resets,
            "registered": len(self._nodes),
            "cached": len(self._values),
            "dirty": sorted(self._dirty),
            "compute_counts": dict(self._compute_counts),
        }
