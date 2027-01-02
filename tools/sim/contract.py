"""Single-source-of-truth DRY contract between SamurAI and any fast simulator backend (#439).

The data structures here match:
- ``ai/eye/eye.lua`` (``eye.json`` snapshot emitted every game tick)
- ``ai/hands/hands.py`` (``COMMANDS`` command words & bridge log reply format)
- ``src/selfaware/game/ucp/shc.py`` (``IN_PARTIE = 14``, ``START_GOLD`` table)

Every simulator backend — Phase 1 accelerated UCP3 (``fast_ucp_backend.py``) and Phase 2
native headless OpenSHC C++ (``openshc_headless_shim.cpp``) — implements ``SimBackend`` so
SamurAI's brain, match recorder, and benchmark harnesses never care which engine runs beneath.
"""

from __future__ import annotations

import json
import re
from abc import ABC, abstractmethod
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from types import TracebackType
from typing import Any, Self

# Exact constants mirrored from ai/eye/eye.lua, ai/hands/hands.py, and selfaware/game/ucp/shc.py.
IN_MATCH_VIEW = 14
MAIN_MENU_VIEW = 41
END_SCREEN_VIEW = 30
EYE_PLAYER_SLOTS = 8
EYE_GOODS_COUNT = 24  # PlayerData.currentResources[1..24] (index 0 unused in eye.lua)
EYE_GOLD_GOODS_INDEX = 14  # 0-based index into eye.json's 24-element goods[] == RT_GOLD (15)
EYE_WOOD_GOODS_INDEX = 1  # 0-based index into goods[] == RT_WOOD (2)
EYE_RING_DEFAULT = 32
COMPUTER_AI_RANGE = range(1, 17)  # 1 (Rat) .. 16 (Abbot / SamurAI slot)

# Exact command words accepted by ai/hands/hands.py (COMMANDS tuple).
BRIDGE_COMMANDS: tuple[str, ...] = (
    "poke",
    "gebaeude",
    "kosten",
    "rohstoffkarte",
    "platzsuche",
    "baue",
    "lagebild",
    "werbe",
    "aufloesen",
    "spielbefehl",
    "angriff",
    "laufDirekt",
    "halten",
    "wegtest",
    "peek",
    "wegkarte",
    "platzkarte",
    "abreissen",
)
_BRIDGE_COMMAND_SET = frozenset(BRIDGE_COMMANDS)
_META_KEYS = frozenset({"id", "player", "kurz", "befehle"})
_SIBLING_PARAM_KEYS: Mapping[str, frozenset[str]] = {
    "poke": frozenset({"wert"}),
    "peek": frozenset({"worte"}),
}
_COUNT_KEY_RE = re.compile(r"^[0-8]:\d+$")


@dataclass(frozen=True)
class SeatSpec:
    """One lobby seat (1..8) in a simulated skirmish match.

    Attributes:
        slot: 1-based player slot (1..8).
        controller: ``"samurai"`` (human_entry=1, ai_type=0), ``"human"`` (human_entry=1,
            current_ai=0, ai_type=0), ``"ai"`` (built-in skirmish AI: human_entry=-1,
            current_ai in 1..16, ai_type=current_ai+1), or ``"empty"``.
        ai_lord: Built-in AI lord id (1..16; 16 = Abbot/SamurAI slot) when ``controller`` is
            ``"ai"`` or ``"samurai"``. ``0`` for pure human/empty seats.
        team: Team number (``1..8``; equal numbers are allies, distinct numbers are enemies).
        start_position: Optional map keep shield index (1..8).
    """

    slot: int
    controller: str = "ai"
    ai_lord: int = 1
    team: int = 0
    start_position: int | None = None

    def __post_init__(self) -> None:
        if not 1 <= self.slot <= EYE_PLAYER_SLOTS:
            raise ValueError(f"slot must be in 1..{EYE_PLAYER_SLOTS}, got {self.slot}")
        if self.controller not in ("samurai", "human", "ai", "empty"):
            raise ValueError(f"invalid controller {self.controller!r}")
        if self.controller == "ai" and self.ai_lord not in COMPUTER_AI_RANGE:
            raise ValueError(f"ai seat requires ai_lord in 1..16, got {self.ai_lord}")
        if self.controller == "samurai" and self.ai_lord not in (0, *COMPUTER_AI_RANGE):
            raise ValueError(f"samurai seat ai_lord must be 0..16, got {self.ai_lord}")
        if self.start_position is not None and not 1 <= self.start_position <= EYE_PLAYER_SLOTS:
            raise ValueError(f"start_position must be in 1..8, got {self.start_position}")

    @property
    def human_entry(self) -> int:
        return 1 if self.controller in ("samurai", "human") else -1

    @property
    def current_ai(self) -> int:
        if self.controller == "ai":
            return self.ai_lord
        if self.controller == "samurai":
            return self.ai_lord or 16
        return 0

    @property
    def ai_type(self) -> int:
        if self.controller == "ai":
            return self.ai_lord + 1
        return 0


@dataclass(frozen=True)
class MatchRules:
    """Explicit skirmish rules matching ``SkirmishLobbySetupStructure`` & UCP3 balance config."""

    game_intensity: int = 1  # 1=Normal, 2=Crusader, 3=Deathmatch (shc.py SPIELART)
    advantage_balance: int = 3  # 1..5 slider (3 = balanced; shc.py VORTEIL)
    seed: int = 1
    fog_of_war: bool = False
    no_rush_ticks: int = 0
    auto_save_minutes: int = 0
    balance_profile: str = "vanilla-1.41"
    max_ticks: int = 200_000

    def __post_init__(self) -> None:
        if self.game_intensity not in (1, 2, 3):
            raise ValueError(f"game_intensity must be 1, 2, or 3; got {self.game_intensity}")
        if not 1 <= self.advantage_balance <= 5:
            raise ValueError(f"advantage_balance must be in 1..5; got {self.advantage_balance}")
        if self.no_rush_ticks < 0 or self.max_ticks < 1:
            raise ValueError("no_rush_ticks must be >= 0 and max_ticks >= 1")


@dataclass(frozen=True)
class MatchConfig:
    """Complete deterministic specification for launching a simulated match."""

    map_name: str
    gold: int
    seats: tuple[SeatSpec, ...]
    rules: MatchRules = field(default_factory=MatchRules)

    def __post_init__(self) -> None:
        if not self.map_name or not self.map_name.strip():
            raise ValueError("map_name must be non-empty")
        if self.gold < 0:
            raise ValueError(f"gold must be >= 0, got {self.gold}")
        if len(self.seats) < 2:
            raise ValueError("a skirmish match requires at least 2 occupied seats")
        slots = [s.slot for s in self.seats]
        if len(set(slots)) != len(slots):
            raise ValueError(f"duplicate seat slots in {slots}")


@dataclass(frozen=True)
class EyeCost:
    """Microsecond instrumentation block matching ``eye.json`` ``cost`` object."""

    n: int = 0
    last: int = 0
    max: int = 0
    sum: int = 0
    read: int = 0
    reflex: int = 0
    track: int = 0

    def to_dict(self) -> dict[str, int]:
        return {
            "n": self.n,
            "last": self.last,
            "max": self.max,
            "sum": self.sum,
            "read": self.read,
            "reflex": self.reflex,
            "track": self.track,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> EyeCost:
        return cls(
            n=int(data.get("n", 0)),
            last=int(data.get("last", 0)),
            max=int(data.get("max", 0)),
            sum=int(data.get("sum", 0)),
            read=int(data.get("read", 0)),
            reflex=int(data.get("reflex", 0)),
            track=int(data.get("track", 0)),
        )


@dataclass(frozen=True)
class EyeWhole:
    """Binary dump instrumentation block matching ``eye.json`` ``whole`` object."""

    n: int = 0
    last: int = 0
    max: int = 0
    sum: int = 0
    failed: int = 0

    def to_dict(self) -> dict[str, int]:
        return {
            "n": self.n,
            "last": self.last,
            "max": self.max,
            "sum": self.sum,
            "failed": self.failed,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> EyeWhole:
        return cls(
            n=int(data.get("n", 0)),
            last=int(data.get("last", 0)),
            max=int(data.get("max", 0)),
            sum=int(data.get("sum", 0)),
            failed=int(data.get("failed", 0)),
        )


@dataclass(frozen=True)
class PlayerSnapshot:
    """Exact per-slot player record emitted by ``ai/eye/eye.lua`` ``player()``."""

    slot: int
    human_entry: int = -1
    current_ai: int = 0
    team: int = 0
    popularity: int = 5000
    peasant_clock: int = 0
    housing: int = 8
    goods: tuple[int, ...] = field(default_factory=lambda: (0,) * EYE_GOODS_COUNT)
    army: int = 0
    weeks_without_food: int = 0
    pop_ale: int = 0
    pop_religion: int = 0
    pop_fear: int = 0
    fear_level: int = 0
    pop_tax: int = 0
    pop_food: int = 0
    pop_crowding: int = 0
    population: int = 0
    tax_level: int = 3
    rations: int = 4
    pop_fair: int = 0
    ai_type: int = 0

    def __post_init__(self) -> None:
        if not 1 <= self.slot <= EYE_PLAYER_SLOTS:
            raise ValueError(f"slot must be 1..{EYE_PLAYER_SLOTS}, got {self.slot}")
        if len(self.goods) != EYE_GOODS_COUNT:
            raise ValueError(f"goods must have {EYE_GOODS_COUNT} entries, got {len(self.goods)}")

    @property
    def gold(self) -> int:
        return self.goods[EYE_GOLD_GOODS_INDEX]

    def to_dict(self) -> dict[str, Any]:
        return {
            "slot": self.slot,
            "human_entry": self.human_entry,
            "current_ai": self.current_ai,
            "team": self.team,
            "popularity": self.popularity,
            "peasant_clock": self.peasant_clock,
            "housing": self.housing,
            "goods": list(self.goods),
            "army": self.army,
            "weeks_without_food": self.weeks_without_food,
            "pop_ale": self.pop_ale,
            "pop_religion": self.pop_religion,
            "pop_fear": self.pop_fear,
            "fear_level": self.fear_level,
            "pop_tax": self.pop_tax,
            "pop_food": self.pop_food,
            "pop_crowding": self.pop_crowding,
            "population": self.population,
            "tax_level": self.tax_level,
            "rations": self.rations,
            "pop_fair": self.pop_fair,
            "ai_type": self.ai_type,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> PlayerSnapshot:
        raw_goods = tuple(int(v) for v in data["goods"])
        return cls(
            slot=int(data["slot"]),
            human_entry=int(data["human_entry"]),
            current_ai=int(data["current_ai"]),
            team=int(data["team"]),
            popularity=int(data["popularity"]),
            peasant_clock=int(data["peasant_clock"]),
            housing=int(data["housing"]),
            goods=raw_goods,
            army=int(data["army"]),
            weeks_without_food=int(data["weeks_without_food"]),
            pop_ale=int(data["pop_ale"]),
            pop_religion=int(data["pop_religion"]),
            pop_fear=int(data["pop_fear"]),
            fear_level=int(data["fear_level"]),
            pop_tax=int(data["pop_tax"]),
            pop_food=int(data["pop_food"]),
            pop_crowding=int(data["pop_crowding"]),
            population=int(data["population"]),
            tax_level=int(data["tax_level"]),
            rations=int(data["rations"]),
            pop_fair=int(data["pop_fair"]),
            ai_type=int(data["ai_type"]),
        )


@dataclass(frozen=True)
class ViewSnapshot:
    """Exact tick snapshot matching ``ucp/villagestudio/eye.json`` produced by ``ai/eye/eye.lua``.

    SamurAI's ``ai/run.py`` validates ``write == written`` to ensure atomic reads, checks
    ``view == 14`` (``IN_MATCH_VIEW``), and indexes ``units`` / ``buildings`` as ``"owner:type"``.
    """

    write: int
    tick: int
    view: int
    map: str
    seed: int
    week: int
    month: int
    year: int
    max_units: int
    building_slots: int
    players: tuple[PlayerSnapshot, ...]
    units: Mapping[str, int]
    buildings: Mapping[str, int]
    ring: int = EYE_RING_DEFAULT
    seats_kept: int = 0
    dodged: int = 0
    dodge_failed: int = 0
    cleared: int = 0
    clear_failed: int = 0
    fell_back: int = 0
    split: int = 0
    pushed: int = 0
    track_failed: int = 0
    cost: EyeCost = field(default_factory=EyeCost)
    whole: EyeWhole = field(default_factory=EyeWhole)
    written: int | None = None

    def __post_init__(self) -> None:
        if self.written is None:
            object.__setattr__(self, "written", self.write)
        if self.written != self.write:
            raise ValueError(f"torn snapshot: write ({self.write}) != written ({self.written})")
        if len(self.players) != EYE_PLAYER_SLOTS:
            raise ValueError(
                f"eye.json requires exactly {EYE_PLAYER_SLOTS} players, got {len(self.players)}"
            )
        for idx, p in enumerate(self.players, start=1):
            if p.slot != idx:
                raise ValueError(f"players[{idx - 1}] has slot {p.slot}, expected {idx}")
        for table_name, mapping in (("units", self.units), ("buildings", self.buildings)):
            for key, count in mapping.items():
                if not _COUNT_KEY_RE.match(key):
                    raise ValueError(f"{table_name} key {key!r} does not match 'owner:type'")
                if int(count) < 0:
                    raise ValueError(f"{table_name}[{key!r}] count must be >= 0, got {count}")
        object.__setattr__(self, "units", dict(self.units))
        object.__setattr__(self, "buildings", dict(self.buildings))

    def to_eye_dict(self) -> dict[str, Any]:
        """Serialize to the exact dict layout of ``ucp/villagestudio/eye.json``."""
        return {
            "write": self.write,
            "ring": self.ring,
            "cost": self.cost.to_dict(),
            "whole": self.whole.to_dict(),
            "tick": self.tick,
            "view": self.view,
            "map": self.map,
            "seed": self.seed,
            "week": self.week,
            "month": self.month,
            "year": self.year,
            "max_units": self.max_units,
            "building_slots": self.building_slots,
            "seats_kept": self.seats_kept,
            "dodged": self.dodged,
            "dodge_failed": self.dodge_failed,
            "cleared": self.cleared,
            "clear_failed": self.clear_failed,
            "fell_back": self.fell_back,
            "split": self.split,
            "pushed": self.pushed,
            "track_failed": self.track_failed,
            "players": [p.to_dict() for p in self.players],
            "units": dict(self.units),
            "buildings": dict(self.buildings),
            "written": self.write,
        }

    def to_eye_json(self) -> str:
        return json.dumps(self.to_eye_dict(), separators=(",", ":"))

    @classmethod
    def from_eye_dict(cls, data: Mapping[str, Any]) -> ViewSnapshot:
        return cls(
            write=int(data["write"]),
            ring=int(data.get("ring", EYE_RING_DEFAULT)),
            cost=EyeCost.from_dict(data.get("cost", {})),
            whole=EyeWhole.from_dict(data.get("whole", {})),
            tick=int(data["tick"]),
            view=int(data["view"]),
            map=str(data["map"]),
            seed=int(data["seed"]),
            week=int(data["week"]),
            month=int(data["month"]),
            year=int(data["year"]),
            max_units=int(data["max_units"]),
            building_slots=int(data["building_slots"]),
            seats_kept=int(data.get("seats_kept", 0)),
            dodged=int(data.get("dodged", 0)),
            dodge_failed=int(data.get("dodge_failed", 0)),
            cleared=int(data.get("cleared", 0)),
            clear_failed=int(data.get("clear_failed", 0)),
            fell_back=int(data.get("fell_back", 0)),
            split=int(data.get("split", 0)),
            pushed=int(data.get("pushed", 0)),
            track_failed=int(data.get("track_failed", 0)),
            players=tuple(PlayerSnapshot.from_dict(p) for p in data["players"]),
            units={str(k): int(v) for k, v in data["units"].items()},
            buildings={str(k): int(v) for k, v in data["buildings"].items()},
            written=int(data["written"]),
        )

    @classmethod
    def from_eye_json(cls, payload: str) -> ViewSnapshot:
        return cls.from_eye_dict(json.loads(payload))


@dataclass(frozen=True)
class BackendCapabilities:
    """Honest capability declaration for a ``SimBackend`` implementation."""

    name: str
    is_real_engine: bool
    headless_no_render: bool
    headless_no_audio: bool
    uncapped_tick_rate: bool
    supports_parallel_instances: bool
    supported_commands: tuple[str, ...] = BRIDGE_COMMANDS
    notes: str = ""


def validate_bridge_commands(cmds: Sequence[Mapping[str, Any]]) -> list[str]:
    """Validate that every command dict uses a known ``hands.py`` bridge command word.

    Supports top-level sibling parameters used by ``hands.py`` (``poke`` + ``wert``,
    ``peek`` + ``worte``/``kurz``) while rejecting unknown command keys and invalid slots.
    Returns the list of resolved primary command words in submission order.
    """
    words: list[str] = []
    for index, cmd in enumerate(cmds):
        if not isinstance(cmd, Mapping):
            raise ValueError(f"command[{index}] must be a mapping, got {type(cmd).__name__}")
        non_meta = [k for k in cmd if k not in _META_KEYS]
        matched_words = [k for k in non_meta if k in _BRIDGE_COMMAND_SET]
        if len(matched_words) != 1:
            raise ValueError(
                f"command[{index}] must contain exactly 1 known bridge command word, "
                f"got keys {non_meta!r}; expected one of {BRIDGE_COMMANDS}"
            )
        word = matched_words[0]
        allowed_siblings = _SIBLING_PARAM_KEYS.get(word, frozenset())
        extra = [k for k in non_meta if k != word and k not in allowed_siblings]
        if extra:
            raise ValueError(f"command[{index}] ({word!r}) has unexpected top-level keys {extra!r}")
        if "player" in cmd:
            player = cmd["player"]
            if not isinstance(player, int) or not 1 <= player <= EYE_PLAYER_SLOTS:
                raise ValueError(f"command[{index}] invalid player slot {player!r}")
        words.append(word)
    return words


class SimBackend(ABC):
    """Unified interface for running Stronghold Crusader matches without UI/speed caps (#439).

    Concrete backends:
    - ``FastUcpSimBackend`` (Phase 1: real ``Stronghold Crusader.exe`` + UCP3 ``timeprovider``
      ``noLimiter`` + ``graphicsApiReplacer`` zero-vsync/out-of-focus + optional headless DLL)
    - Future ``OpenShcHeadlessBackend`` (Phase 2: standalone ``OpenSHC-Headless.exe`` over IPC)
    - ``DryRunSimBackend`` (offline contract/harness test double; ``is_real_engine=False``)
    """

    @abstractmethod
    def capabilities(self) -> BackendCapabilities:
        """Describe what this backend actually executes (real engine vs dry-run)."""

    @abstractmethod
    def start_match(
        self,
        map_name: str,
        gold: int,
        seats: Sequence[SeatSpec],
        rules: MatchRules | None = None,
    ) -> ViewSnapshot:
        """Initialize a skirmish match and return the initial ``eye.json``-compatible snapshot."""

    @abstractmethod
    def step_ticks(self, n: int) -> ViewSnapshot:
        """Advance simulation by exactly ``n`` engine ticks without wall-clock sleeps."""

    @abstractmethod
    def submit_commands(self, cmds: Sequence[Mapping[str, Any]]) -> list[str]:
        """Inject ``hands.py`` bridge command dicts and return bridge-formatted reply lines."""

    @abstractmethod
    def close(self) -> None:
        """Release IPC handles, temp state, and terminate any owned worker process."""

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        self.close()


@dataclass(frozen=True)
class ParallelWorkerLayout:
    """Isolated per-worker filesystem and IPC namespace for parallel match execution.

    Eliminates single-file collisions on ``befehl.json``, ``eye.json``, ``seats.txt``,
    ``.letzte_id``, and ``ucp3.log`` when running N matches concurrently.
    """

    worker_id: int
    root_dir: Path
    ucp_dir: Path
    bridge_dir: Path
    command_file: Path
    eye_file: Path
    seats_file: Path
    abzug_dir: Path
    ucp_config_file: Path
    log_file: Path
    ipc_pipe_name: str
    mutex_bypass_tag: str


def plan_parallel_workers(base_dir: Path, worker_count: int) -> tuple[ParallelWorkerLayout, ...]:
    """Generate strictly disjoint per-worker directories and IPC channels for ``N`` workers."""
    if worker_count < 1:
        raise ValueError(f"worker_count must be >= 1, got {worker_count}")
    layouts: list[ParallelWorkerLayout] = []
    for worker_id in range(worker_count):
        root = base_dir / f"worker_{worker_id:02d}"
        ucp_dir = root / "ucp"
        bridge_dir = ucp_dir / "villagestudio"
        layouts.append(
            ParallelWorkerLayout(
                worker_id=worker_id,
                root_dir=root,
                ucp_dir=ucp_dir,
                bridge_dir=bridge_dir,
                command_file=bridge_dir / "befehl.json",
                eye_file=bridge_dir / "eye.json",
                seats_file=bridge_dir / "seats.txt",
                abzug_dir=bridge_dir / "abzug",
                ucp_config_file=root / "ucp-config.yml",
                log_file=root / "ucp3.log",
                ipc_pipe_name=rf"\\.\pipe\openshc_headless_w{worker_id:02d}",
                mutex_bypass_tag=f"openshc_sim439_w{worker_id:02d}",
            )
        )
    return tuple(layouts)


class DryRunSimBackend(SimBackend):
    """Deterministic offline test double implementing ``SimBackend`` verbatim.

    Explicitly marks ``is_real_engine=False`` so callers never mistake contract tests for
    real Stronghold Crusader engine physics.
    """

    def __init__(self) -> None:
        self._config: MatchConfig | None = None
        self._tick: int = 0
        self._write_seq: int = 0
        self._players: list[PlayerSnapshot] = []
        self._units: dict[str, int] = {}
        self._buildings: dict[str, int] = {}
        self._closed: bool = False
        self._receipt_id: int = 1000
        self._command_history: list[dict[str, Any]] = []

    @property
    def command_history(self) -> tuple[dict[str, Any], ...]:
        return tuple(self._command_history)

    def capabilities(self) -> BackendCapabilities:
        return BackendCapabilities(
            name="dry-run-contract",
            is_real_engine=False,
            headless_no_render=True,
            headless_no_audio=True,
            uncapped_tick_rate=True,
            supports_parallel_instances=True,
            notes="Offline deterministic contract double; does NOT run SHC physics.",
        )

    def start_match(
        self,
        map_name: str,
        gold: int,
        seats: Sequence[SeatSpec],
        rules: MatchRules | None = None,
    ) -> ViewSnapshot:
        if self._closed:
            raise RuntimeError("backend is closed")
        cfg = MatchConfig(
            map_name=map_name,
            gold=gold,
            seats=tuple(seats),
            rules=rules or MatchRules(),
        )
        self._config = cfg
        self._tick = 1
        self._write_seq = 0
        by_slot = {s.slot: s for s in cfg.seats}
        players: list[PlayerSnapshot] = []
        units: dict[str, int] = {}
        buildings: dict[str, int] = {}
        for slot in range(1, EYE_PLAYER_SLOTS + 1):
            spec = by_slot.get(slot)
            if spec is None or spec.controller == "empty":
                players.append(PlayerSnapshot(slot=slot))
            else:
                goods = [0] * EYE_GOODS_COUNT
                goods[EYE_GOLD_GOODS_INDEX] = cfg.gold
                goods[EYE_WOOD_GOODS_INDEX] = 20
                players.append(
                    PlayerSnapshot(
                        slot=slot,
                        human_entry=spec.human_entry,
                        current_ai=spec.current_ai,
                        team=spec.team or slot,
                        popularity=5000,
                        housing=8,
                        goods=tuple(goods),
                        population=8,
                        ai_type=spec.ai_type,
                    )
                )
                # Keep (building type 41) + Lord (unit type 1) on every occupied seat.
                buildings[f"{slot}:41"] = 1
                units[f"{slot}:1"] = 1
        self._players = players
        self._units = units
        self._buildings = buildings
        return self._build_snapshot()

    def step_ticks(self, n: int) -> ViewSnapshot:
        if self._closed:
            raise RuntimeError("backend is closed")
        if self._config is None:
            raise RuntimeError("call start_match() before step_ticks()")
        if n < 0:
            raise ValueError(f"n must be >= 0, got {n}")
        self._tick += n
        return self._build_snapshot()

    def submit_commands(self, cmds: Sequence[Mapping[str, Any]]) -> list[str]:
        if self._closed:
            raise RuntimeError("backend is closed")
        if self._config is None:
            raise RuntimeError("call start_match() before submit_commands()")
        words = validate_bridge_commands(cmds)
        lines: list[str] = []
        for cmd, word in zip(cmds, words, strict=True):
            self._command_history.append(dict(cmd))
            self._receipt_id += 1
            if word == "poke":
                addr = int(cmd["poke"])
                val = int(cmd.get("wert", 0))
                lines.append(f"[villagestudio]: POKE 0x{addr:08X} = {val}")
            elif word == "peek":
                addr = int(cmd["peek"])
                count = int(cmd.get("worte", 1))
                zeros = " ".join("00000000" for _ in range(max(1, count)))
                lines.append(f"[villagestudio]: PEEK 0x{addr:08X}: {zeros}")
            elif word == "baue":
                payload = cmd["baue"]
                lines.append(
                    f"[villagestudio]: BAUE Tick {self._tick}: Mapper {payload['mapper']} "
                    f"bei ({payload['x']},{payload['y']}), Groesse {payload.get('groesse', 3)}, "
                    f"Drehung {payload.get('richtung', 0)} - abgesetzt=true"
                )
            elif word == "werbe":
                payload = cmd["werbe"]
                lines.append(
                    f"[villagestudio]: WERBE Tick {self._tick}: Typ {payload['typ']} "
                    f"- abgesetzt=true"
                )
            elif word == "kosten":
                kind = cmd["kosten"]["typ"]
                lines.append(
                    f"[villagestudio]: KOSTEN Typ {kind}: Holz 0->0, Stein 0->0, "
                    "Eisen 0->0, Pech 0->0, Gold 0->0"
                )
            elif word == "gebaeude":
                lines.append("[villagestudio]: GEBAEUDE: 0 gefunden.")
            elif word == "abreissen":
                nr = cmd["abreissen"]["nr"]
                lines.append(
                    f"[villagestudio]: ABREISSEN Tick {self._tick}: Nr {nr} abgesetzt=true"
                )
            else:
                lines.append(f"[villagestudio]: {word.upper()} Tick {self._tick}: abgesetzt=true")
            lines.append(f"[villagestudio]: QUITTUNG {self._receipt_id}")
        return lines

    def close(self) -> None:
        self._closed = True

    def _build_snapshot(self) -> ViewSnapshot:
        assert self._config is not None
        self._write_seq += 1
        # SHC calendar: 200 ticks/week, 4 weeks/month, 12 months/year (updateDateAndTime.cpp).
        total_weeks = self._tick // 200
        week = total_weeks % 4
        month = (total_weeks // 4) % 12
        year = total_weeks // 48
        return ViewSnapshot(
            write=self._write_seq,
            tick=self._tick,
            view=IN_MATCH_VIEW,
            map=self._config.map_name,
            seed=self._config.rules.seed,
            week=week,
            month=month,
            year=year,
            max_units=sum(self._units.values()),
            building_slots=sum(self._buildings.values()),
            players=tuple(self._players),
            units=self._units,
            buildings=self._buildings,
        )
