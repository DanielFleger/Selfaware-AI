"""Unified recording reader for post-match fault detection (#441) and branch-point A/B replay (#426).

Reuses the existing match/eye formats without duplicating their parsers:
  - Tick-by-tick `lives_*.jsonl[.gz]` recordings written by `ai/eye/eye_page.py --record`
    via `ai.eye.lives.Lives`
  - Match records (`data/research/matches/match_*.jsonl[.gz]` + `.snapshots-*.jsonl.gz`)
    via `ai.record.record` and `ai.eye.foretold`
  - Single-tick (or multi-tick) `eye.json` snapshots written by `ai/eye/eye.lua`
  - Optional `ucp3.log` text logs for fire/plague/stall clues
"""

from __future__ import annotations

import contextlib
import gzip
import io
import json
import os
import re
import zlib
from bisect import bisect_right
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterator

from ai.brain import situation as sit
from ai.eye import foretold, harm
from ai.eye import lives as lived
from ai.eye import scene as scenes
from ai.record import record as rec

MAP_SIZE = scenes.SIZE  # source: ai/eye/scene.py SIZE (400x400 diamond)
LOOK_BY_NAME = {name: code for _, name, code in scenes.LOOKS}  # source: ai/eye/scene.py LOOKS
MOAT_CODES = frozenset({LOOK_BY_NAME["moat"], LOOK_BY_NAME["moat_planned"]})
WALL_CODES = frozenset({LOOK_BY_NAME["wall"], LOOK_BY_NAME["crenel"], LOOK_BY_NAME["low_wall"]})
DEPOSIT_CODES = {
    LOOK_BY_NAME["stone"]: "stone",
    LOOK_BY_NAME["iron"]: "iron",
    LOOK_BY_NAME["pitch"]: "pitch",
}
SPECIAL_GROUND = MOAT_CODES | WALL_CODES | frozenset(DEPOSIT_CODES)
GOLD_WARE = sit.GOLD + 1  # source: ai/eye/lives.py ("g1 to g24, 15 of them is gold")
HERS_AI = 16  # source: ai/eye/eye_page.py HERS (SamurAI seat marker)

_LOG_TICK_RE = re.compile(r"(?:\btick\b|\btakt\b|\[t=)\s*[:=]?\s*(\d+)", re.IGNORECASE)
_LOG_TILE_RE = re.compile(r"\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*\)")
_LOG_SEAT_RE = re.compile(r"(?:\bseat\b|\bplace\b|\bplayer\b|\bspieler\b)\s*[:=#]?\s*(\d+)", re.I)
_LOG_TAGS = (
    ("plague", re.compile(r"\b(plague|diseased|cow\s+cloud|pest|seuche)\b", re.IGNORECASE)),
    ("fire", re.compile(r"\b(brand|burns|burning|fire\s+damage|flames|feuer)\b", re.IGNORECASE)),
    ("stall", re.compile(r"\b(stillstand|stalled|breaks_off|storm_fails|wirkt nicht)\b", re.I)),
)


@dataclass(slots=True)
class PlayerMeta:
    seat: int
    team: int | None = None
    name: str | None = None
    ai_type: int | None = None
    current_ai: int | None = None


@dataclass(slots=True)
class LogNote:
    tick: int
    tile: tuple[int, int] | None
    seat: int | None
    tag: str
    text: str


@dataclass(slots=True)
class UnitSnapshot:
    uid: int
    number: int
    owner: int
    kind: int
    x: int
    y: int
    health: int
    max_health: int
    state_key: str = ""
    body: str = ""
    task: str | None = None
    reason: str | None = None
    aim: Any = 0


@dataclass(slots=True)
class BuildingSnapshot:
    uid: int
    number: int
    owner: int
    kind: int
    x: int
    y: int
    width: int
    depth: int
    health: int
    max_health: int
    status: str = ""
    staff: int = 0
    ware: int = 0
    stock: int = 0


@dataclass(slots=True)
class PlayerSnapshot:
    seat: int
    gold: int = 0
    population: int = 0
    housing: int = 0
    army: int = 0
    popularity: int = 0
    tax_level: int = 3
    rations: int = 2
    fear_level: int = 0
    goods: dict[int, int] = field(default_factory=dict)


@dataclass(slots=True)
class StateSnapshot:
    """Exact reconstructed game state at one tick for branch-point A/B replay (#426)."""

    tick: int
    seat: int
    map_name: str | None
    players: dict[int, PlayerSnapshot]
    teams: dict[int, int | None]
    units: list[UnitSnapshot]
    buildings: list[BuildingSnapshot]
    trees: list[tuple[int, int, int]]
    moat_tiles: frozenset[tuple[int, int]]
    wall_tiles: frozenset[tuple[int, int]]
    deposit_tiles: dict[str, tuple[tuple[int, int], ...]]
    unit_counts: dict[tuple[int, int], int]
    building_counts: dict[tuple[int, int], int]


@dataclass
class MatchTrace:
    """Unified in-memory representation of a recorded match or snapshot."""

    source_path: str
    source_kind: str
    map_name: str | None = None
    seed: int | None = None
    default_seat: int | None = None
    first_tick: int = 0
    last_tick: int = 0
    players_meta: dict[int, PlayerMeta] = field(default_factory=dict)
    lives: lived.Lives = field(default_factory=lived.Lives)
    moat_tiles: set[tuple[int, int]] = field(default_factory=set)
    wall_tiles: set[tuple[int, int]] = field(default_factory=set)
    deposit_tiles: dict[str, set[tuple[int, int]]] = field(
        default_factory=lambda: {"stone": set(), "iron": set(), "pitch": set()}
    )
    events: list[dict[str, Any]] = field(default_factory=list)
    orders: list[dict[str, Any]] = field(default_factory=list)
    decisions: list[dict[str, Any]] = field(default_factory=list)
    outcomes: list[dict[str, Any]] = field(default_factory=list)
    intents: list[dict[str, Any]] = field(default_factory=list)
    months: list[dict[str, Any]] = field(default_factory=list)
    aggregate_units: list[tuple[int, dict[tuple[int, int], int]]] = field(default_factory=list)
    aggregate_buildings: list[tuple[int, dict[tuple[int, int], int]]] = field(default_factory=list)
    log_notes: list[LogNote] = field(default_factory=list)
    foretold_seen: list[tuple[int, dict[int, tuple[int, int, int]]]] = field(default_factory=list)
    _player_index: dict[int, tuple[list[int], list[dict[str, int]]]] = field(
        default_factory=dict, repr=False
    )

    def resolve_seat(self, seat: int | None = None) -> int:
        if seat is not None:
            return seat
        if self.default_seat is not None:
            return self.default_seat
        for meta in self.players_meta.values():
            if meta.current_ai == HERS_AI or (meta.name and "samurai" in meta.name.lower()):
                return meta.seat
        owners: dict[int, int] = {}
        for life in self.lives.units.values():
            if life.owner > 0:
                owners[life.owner] = owners.get(life.owner, 0) + 1
        if owners:
            return max(owners.items(), key=lambda item: (item[1], -item[0]))[0]
        if self.lives.players:
            return sorted(self.lives.players)[0]
        if self.players_meta:
            return sorted(self.players_meta)[0]
        return 1

    def active_seats(self) -> set[int]:
        seats = {s for s in self.players_meta if s > 0}
        seats |= {s for s in self.lives.players if s > 0}
        seats |= {life.owner for life in self.lives.units.values() if life.owner > 0}
        seats |= {b["is"][0] for b in self.lives.buildings.values() if b["is"][0] > 0}
        for _, counts in self.aggregate_units:
            seats |= {owner for owner, _ in counts if owner > 0}
        for _, counts in self.aggregate_buildings:
            seats |= {owner for owner, _ in counts if owner > 0}
        return seats

    def allies_of(self, seat: int) -> set[int]:
        meta = self.players_meta.get(seat)
        if meta is None or not meta.team:
            return {seat}
        return {
            other for other, other_meta in self.players_meta.items() if other_meta.team == meta.team
        } | {seat}

    def enemies_of(self, seat: int) -> set[int]:
        allies = self.allies_of(seat)
        return {other for other in self.active_seats() if other not in allies and other > 0}

    def player_timeline(self, seat: int) -> tuple[list[int], list[dict[str, int]]]:
        """Cumulative player state at each change tick for O(log N) lookups."""
        cached = self._player_index.get(seat)
        if cached is not None:
            return cached
        ticks: list[int] = []
        states: list[dict[str, int]] = []
        cur: dict[str, int] = {}
        for tick, delta in self.lives.players.get(seat, ()):
            cur = dict(cur)
            cur.update(delta)
            if ticks and ticks[-1] == tick:
                states[-1] = cur
            else:
                ticks.append(tick)
                states.append(cur)
        self._player_index[seat] = (ticks, states)
        return ticks, states

    def player_state_at(self, seat: int, tick: int) -> PlayerSnapshot:
        ticks, states = self.player_timeline(seat)
        if not ticks:
            return PlayerSnapshot(seat=seat)
        idx = bisect_right(ticks, tick) - 1
        raw = states[max(0, idx)]
        goods = {
            int(k[1:]): int(v) for k, v in raw.items() if k.startswith("g") and k[1:].isdigit()
        }
        return PlayerSnapshot(
            seat=seat,
            gold=int(goods.get(GOLD_WARE, raw.get("gold", 0))),
            population=int(raw.get("population", 0)),
            housing=int(raw.get("housing", 0)),
            army=int(raw.get("army", 0)),
            popularity=int(raw.get("popularity", 0)),
            tax_level=int(raw.get("tax_level", 3)),
            rations=int(raw.get("rations", 2)),
            fear_level=int(raw.get("fear_level", 0)),
            goods=goods,
        )

    def snapshot_at(self, tick: int, seat: int | None = None) -> StateSnapshot:
        """Reconstruct exact game state at `tick` in O(units + buildings) with bisect lookups."""
        resolved = self.resolve_seat(seat)
        meanings = self.lives.meanings

        units_out: list[UnitSnapshot] = []
        unit_counts: dict[tuple[int, int], int] = {}
        for life in self.lives.units.values():
            if tick < life.born or (life.gone is not None and tick >= life.gone):
                continue
            owner, kind, most = life.was(tick)
            x, y = life.tile(tick)
            hp = life.health(tick)
            state_key = ""
            body = ""
            task = None
            reason = None
            aim: Any = 0
            if life.did:
                idx = bisect_right(life.did, tick, key=lambda entry: entry[0]) - 1
                if idx >= 0:
                    _, state_key, aim, _ = life.did[idx]
                    info = meanings.get(state_key)
                    if info:
                        body = str(info.get("body") or "")
                        task = info.get("task")
                    parts = state_key.split("|")
                    if len(parts) >= 4 and parts[3]:
                        reason = parts[3]
            units_out.append(
                UnitSnapshot(
                    uid=life.uid,
                    number=life.number,
                    owner=owner,
                    kind=kind,
                    x=x,
                    y=y,
                    health=hp,
                    max_health=most,
                    state_key=state_key,
                    body=body,
                    task=task,
                    reason=reason,
                    aim=aim,
                )
            )
            unit_counts[(owner, kind)] = unit_counts.get((owner, kind), 0) + 1

        if not units_out and self.aggregate_units:
            idx = bisect_right(self.aggregate_units, tick, key=lambda item: item[0]) - 1
            unit_counts = dict(self.aggregate_units[max(0, idx)][1])

        buildings_out: list[BuildingSnapshot] = []
        building_counts: dict[tuple[int, int], int] = {}
        for uid, b in self.lives.buildings.items():
            if tick < b["born"] or (b["gone"] is not None and tick >= b["gone"]):
                continue
            owner, kind, tile_int, wide, deep, most = b["is"][:6]
            x, y = tile_int % MAP_SIZE, tile_int // MAP_SIZE
            status, hp, staff, ware, stock = "", most, 0, 0, 0
            fared = b["fared"]
            if fared:
                idx = bisect_right(fared, tick, key=lambda entry: entry[0]) - 1
                if idx >= 0:
                    row = fared[idx]
                    status = str(row[1]) if len(row) > 1 else ""
                    hp = int(row[2]) if len(row) > 2 else most
                    staff = int(row[3]) if len(row) > 3 else 0
                    ware = int(row[4]) if len(row) > 4 else 0
                    stock = int(row[5]) if len(row) > 5 else 0
            buildings_out.append(
                BuildingSnapshot(
                    uid=uid,
                    number=b["number"],
                    owner=owner,
                    kind=kind,
                    x=x,
                    y=y,
                    width=wide,
                    depth=deep,
                    health=hp,
                    max_health=most,
                    status=status,
                    staff=staff,
                    ware=ware,
                    stock=stock,
                )
            )
            building_counts[(owner, kind)] = building_counts.get((owner, kind), 0) + 1

        if not buildings_out and self.aggregate_buildings:
            idx = bisect_right(self.aggregate_buildings, tick, key=lambda item: item[0]) - 1
            building_counts = dict(self.aggregate_buildings[max(0, idx)][1])

        trees_out: list[tuple[int, int, int]] = []
        for t in self.lives.trees.values():
            if tick < t["born"] or (t["gone"] is not None and tick >= t["gone"]):
                continue
            kind, tile_int = t["is"][:2]
            trees_out.append((kind, tile_int % MAP_SIZE, tile_int // MAP_SIZE))

        seats = self.active_seats() | {resolved}
        players_out = {s: self.player_state_at(s, tick) for s in sorted(seats)}
        teams_out = {
            s: (self.players_meta[s].team if s in self.players_meta else None) for s in seats
        }

        return StateSnapshot(
            tick=tick,
            seat=resolved,
            map_name=self.map_name,
            players=players_out,
            teams=teams_out,
            units=units_out,
            buildings=buildings_out,
            trees=trees_out,
            moat_tiles=frozenset(self.moat_tiles),
            wall_tiles=frozenset(self.wall_tiles),
            deposit_tiles={k: tuple(sorted(v)) for k, v in self.deposit_tiles.items()},
            unit_counts=unit_counts,
            building_counts=building_counts,
        )


def _is_gzip(path: str) -> bool:
    try:
        with open(path, "rb") as handle:
            return handle.read(2) == b"\x1f\x8b"
    except OSError:
        return False


def iter_jsonl(path: str) -> Iterator[dict[str, Any]]:
    """Stream JSONL or multi-member gzip JSONL, tolerating a truncated tail line."""
    if _is_gzip(path):
        # Reuse foretold.lines multi-member zlib stream reader when small/standard,
        # falling back to streaming gzip.open so huge files stay low-memory.
        try:
            with gzip.open(path, "rt", encoding="utf-8", errors="replace") as handle:
                for raw in handle:
                    raw = raw.strip()
                    if not raw:
                        continue
                    try:
                        obj = json.loads(raw)
                    except ValueError:
                        return
                    if isinstance(obj, dict):
                        yield obj
            return
        except (EOFError, OSError, zlib.error):
            for obj in foretold.lines(path):
                if isinstance(obj, dict):
                    yield obj
            return

    with io.open(path, encoding="utf-8", errors="replace") as handle:
        for raw in handle:
            raw = raw.strip()
            if not raw:
                continue
            try:
                obj = json.loads(raw)
            except ValueError:
                return
            if isinstance(obj, dict):
                yield obj


_iter_jsonl = iter_jsonl


def _extract_ground_runs(trace: MatchTrace, runs: list[int]) -> None:
    """Decode only sparse special tiles (moat, wall, deposits) from RLE ground layer."""
    idx = 0
    for code, count in zip(runs[0::2], runs[1::2], strict=False):
        if code in SPECIAL_GROUND:
            end = idx + count
            if code in MOAT_CODES:
                for pos in range(idx, end):
                    trace.moat_tiles.add((pos % MAP_SIZE, pos // MAP_SIZE))
            elif code in WALL_CODES:
                for pos in range(idx, end):
                    trace.wall_tiles.add((pos % MAP_SIZE, pos // MAP_SIZE))
            elif code in DEPOSIT_CODES:
                bucket = trace.deposit_tiles[DEPOSIT_CODES[code]]
                for pos in range(idx, end):
                    bucket.add((pos % MAP_SIZE, pos // MAP_SIZE))
        idx += count


def _apply_ground_changes(trace: MatchTrace, changes: list[int]) -> None:
    for i in range(0, len(changes) - 2, 3):
        tile_int, code = changes[i], changes[i + 1]
        xy = (tile_int % MAP_SIZE, tile_int // MAP_SIZE)
        trace.moat_tiles.discard(xy)
        trace.wall_tiles.discard(xy)
        if code in MOAT_CODES:
            trace.moat_tiles.add(xy)
        elif code in WALL_CODES:
            trace.wall_tiles.add(xy)
        elif code in DEPOSIT_CODES:
            trace.deposit_tiles[DEPOSIT_CODES[code]].add(xy)


def _ingest_lives_stream(trace: MatchTrace, path: str) -> None:
    """Populate `trace.lives` and sparse terrain in a single pass via `ai.eye.lives.Lives`."""
    lives = trace.lives
    for line in _iter_jsonl(path):
        if "t" not in line:
            if "map" in line and trace.map_name is None:
                trace.map_name = line.get("map")
            if "seed" in line and trace.seed is None:
                trace.seed = line.get("seed")
            for p in line.get("players", ()):
                seat = int(p.get("place", p.get("slot", 0)))
                if seat > 0:
                    trace.players_meta[seat] = PlayerMeta(
                        seat=seat,
                        team=p.get("team"),
                        name=p.get("name"),
                        ai_type=p.get("ai_type"),
                        current_ai=p.get("current_ai"),
                    )
            continue
        if "B" in line and isinstance(line["B"], dict) and "ground" in line["B"]:
            _extract_ground_runs(trace, line["B"]["ground"])
        if "L" in line:
            _apply_ground_changes(trace, line["L"])
        lives.add(line)

    if lives.first is not None:
        trace.first_tick = lives.first
        trace.last_tick = lives.last if lives.last is not None else lives.first


def _rows_to_dicts(table: dict[str, Any] | list[dict[str, Any]]) -> list[dict[str, Any]]:
    if isinstance(table, list):
        return [row for row in table if isinstance(row, dict)]
    if isinstance(table, dict) and "columns" in table and "rows" in table:
        cols = table["columns"]
        return [dict(zip(cols, row, strict=True)) for row in table["rows"]]
    return []


def _synthesize_lives_from_snapshots(
    trace: MatchTrace,
    snapshots: list[dict[str, Any]],
) -> None:
    """Feed match snapshot tables into `Lives.add` so all detectors work identically."""
    lives = trace.lives
    uid_seq = 1
    active_units: dict[
        int, tuple[int, int, int, int, int]
    ] = {}  # nr -> (uid, owner, kind, tile, hp)
    last_state_key: dict[int, str] = {}
    active_buildings: dict[int, tuple[int, int, int, int, int, bool]] = {}
    last_players: dict[int, dict[str, int]] = {}

    for snap in sorted(snapshots, key=lambda row: int(row.get("tick", 0))):
        tick = int(snap.get("tick", 0))
        if lives.last is not None and tick <= lives.last:
            continue
        line: dict[str, Any] = {"t": tick}
        new_u, moved_u, hp_u, harm_u, does_u, gone_u = [], [], [], [], [], []
        meanings_u: dict[str, dict[str, Any]] = {}
        seen_nrs: set[int] = set()
        seen_for_foretold: dict[int, tuple[int, int, int]] = {}

        for row in _rows_to_dicts(snap.get("units", {})):
            nr = int(row.get("number", row.get("nr", 0)))
            owner = int(row.get("owner", 0))
            kind = int(row.get("type", row.get("kind", 0)))
            x = int(row.get("x", 0))
            y = int(row.get("y", 0))
            hp = int(row.get("health", 10000))
            most = int(row.get("max_health", max(hp, 1)))
            tile_int = lived.spot(x, y)
            seen_nrs.add(nr)
            seen_for_foretold[nr] = (owner, kind, hp)

            prev = active_units.get(nr)
            if prev is None or prev[1] != owner or prev[2] != kind:
                if prev is not None:
                    gone_u.extend((nr, 0))
                uid = int(row.get("uid", 0)) or uid_seq
                uid_seq = max(uid_seq, uid) + 1
                new_u.append([nr, uid, owner, kind, tile_int, hp, most])
                active_units[nr] = (uid, owner, kind, tile_int, hp)
            else:
                uid, _, _, prev_tile, prev_hp = prev
                if tile_int != prev_tile:
                    moved_u.extend((nr, tile_int))
                if hp != prev_hp:
                    hp_u.extend((nr, hp))
                    if hp < prev_hp:
                        how = str(row.get("harm", "unknown"))
                        harm_u.append([nr, prev_hp - hp, how, 0, 0, 0, 0, 1, how != "unknown"])
                active_units[nr] = (uid, owner, kind, tile_int, hp)

            if "state" in row or "reason" in row:
                state_val = int(row.get("state", 0))
                reason_val = str(row.get("reason") or "")
                key = f"{kind}|{state_val}|0|{reason_val}|0"
                if last_state_key.get(nr) != key:
                    if key not in lives.meanings and key not in meanings_u:
                        meanings_u[key] = lived.meaning(
                            kind, state_val, False, reason_val or None, 0
                        )
                    does_u.append([nr, key, 0, 0])
                    last_state_key[nr] = key

        for nr in [k for k in active_units if k not in seen_nrs]:
            gone_u.extend((nr, 0))
            del active_units[nr]
            last_state_key.pop(nr, None)

        new_b, fares_b, harm_b, gone_b = [], [], [], []
        seen_b: set[int] = set()
        for row in _rows_to_dicts(snap.get("buildings", {})):
            nr = int(row.get("number", row.get("nr", 0)))
            owner = int(row.get("owner", 0))
            kind = int(row.get("type", row.get("kind", 0)))
            x = int(row.get("x", 0))
            y = int(row.get("y", 0))
            hp = int(row.get("health", 500))
            most = int(row.get("max_health", max(hp, 1)))
            burns = bool(row.get("fire", 0))
            tile_int = lived.spot(x, y)
            seen_b.add(nr)

            prev_b = active_buildings.get(nr)
            if prev_b is None or prev_b[1] != owner or prev_b[2] != kind:
                if prev_b is not None:
                    gone_b.append(nr)
                uid = int(row.get("uid", 0)) or uid_seq
                uid_seq = max(uid_seq, uid) + 1
                new_b.append([nr, uid, owner, kind, tile_int, 4, 4, most, 0])
                fares_b.append(
                    [nr, "burns" if burns else "runs", hp, 1, 0, int(row.get("stock", 0))]
                )
                active_buildings[nr] = (uid, owner, kind, tile_int, hp, burns)
            else:
                uid, _, _, _, prev_hp, prev_burns = prev_b
                if hp != prev_hp or burns != prev_burns:
                    fares_b.append(
                        [nr, "burns" if burns else "runs", hp, 1, 0, int(row.get("stock", 0))]
                    )
                    if hp < prev_hp:
                        how = "flames" if burns else "hewn"
                        harm_b.append([nr, prev_hp - hp, how, 0, 0, 0, 0, 1, burns])
                active_buildings[nr] = (uid, owner, kind, tile_int, hp, burns)

        for nr in [k for k in active_buildings if k not in seen_b]:
            gone_b.append(nr)
            del active_buildings[nr]

        players_delta: dict[str, dict[str, int]] = {}
        if isinstance(snap.get("p"), dict):
            players_delta = snap["p"]
        elif isinstance(snap.get("players"), list):
            for p in snap["players"]:
                seat = int(p.get("slot", p.get("place", 0)))
                if seat <= 0:
                    continue
                cur = {k: int(p[k]) for k in lived.PLAYER if k in p and p[k] is not None}
                for idx_g, val in enumerate(p.get("goods", ()), 1):
                    cur[f"g{idx_g}"] = int(val)
                if "gold" in p and f"g{GOLD_WARE}" not in cur:
                    cur[f"g{GOLD_WARE}"] = int(p["gold"])
                prev_p = last_players.setdefault(seat, {})
                diff = {k: v for k, v in cur.items() if prev_p.get(k) != v}
                if diff:
                    players_delta[str(seat)] = diff
                    prev_p.update(diff)

        if gone_u:
            line["g"] = gone_u
        if new_u:
            line["n"] = new_u
        if moved_u:
            line["m"] = moved_u
        if hp_u:
            line["h"] = hp_u
        if harm_u:
            line["d"] = harm_u
        if meanings_u:
            line["w"] = meanings_u
        if does_u:
            line["s"] = does_u
        if gone_b:
            line["G"] = gone_b
        if new_b:
            line["N"] = new_b
        if fares_b:
            line["S"] = fares_b
        if harm_b:
            line["D"] = harm_b
        if players_delta:
            line["p"] = players_delta

        lives.add(line)
        trace.foretold_seen.append((tick, seen_for_foretold))

    if lives.first is not None:
        trace.first_tick = min(trace.first_tick, lives.first) if trace.first_tick else lives.first
        trace.last_tick = max(trace.last_tick, lives.last or lives.first)


def _ingest_match_record(trace: MatchTrace, path: str, *, include_snapshots: bool = True) -> None:
    """Ingest `data/research/matches/` JSONL record lines and sidecar snapshot files."""
    inline_snaps: list[dict[str, Any]] = []
    all_lines: list[dict[str, Any]] = []
    for line in _iter_jsonl(path):
        all_lines.append(line)
        kind = line.get("kind")
        tick = line.get("tick")
        if isinstance(tick, int):
            if trace.first_tick == 0 or tick < trace.first_tick:
                trace.first_tick = tick
            if tick > trace.last_tick:
                trace.last_tick = tick

        if kind == "header":
            trace.map_name = line.get("map") or trace.map_name
            trace.seed = line.get("seed") if trace.seed is None else trace.seed
            if line.get("seat") is not None:
                trace.default_seat = int(line["seat"])
            for p in line.get("places", ()):
                seat = int(p.get("place", 0))
                if seat > 0:
                    trace.players_meta[seat] = PlayerMeta(
                        seat=seat,
                        team=p.get("team"),
                        name=p.get("name"),
                        ai_type=p.get("ai_type"),
                        current_ai=p.get("current_ai"),
                    )
        elif kind == "event":
            trace.events.append(line)
            if line.get("name") == "place_taken" and line.get("place"):
                trace.default_seat = int(line["place"])
        elif kind == "order":
            trace.orders.append(line)
        elif kind == "decision":
            trace.decisions.append(line)
        elif kind == "outcome":
            trace.outcomes.append(line)
        elif kind == "intent":
            trace.intents.append(line)
        elif kind == "month":
            trace.months.append(line)
        elif kind == "snapshot":
            inline_snaps.append(line)

    if trace.default_seat is None and all_lines:
        place = rec.her_place(all_lines)
        if place is not None:
            trace.default_seat = int(place)

    if not include_snapshots:
        return

    snaps = list(inline_snaps)
    for _, snap_file in rec.snapshot_files(path):
        for sline in _iter_jsonl(snap_file):
            skind = sline.get("kind", "snapshot")
            if skind == "snapshot":
                snaps.append(sline)
            elif skind == "intent":
                trace.intents.append(sline)

    if snaps and not trace.lives.units:
        _synthesize_lives_from_snapshots(trace, snaps)
    elif snaps and not trace.foretold_seen:
        for snap in snaps:
            table = snap.get("units")
            if isinstance(table, dict) and "columns" in table:
                cols = table["columns"]
                if all(name in cols for name in ("number", "owner", "type", "health")):
                    idx = [cols.index(name) for name in ("number", "owner", "type", "health")]
                    trace.foretold_seen.append(
                        (
                            int(snap.get("tick", 0)),
                            {r[idx[0]]: (r[idx[1]], r[idx[2]], r[idx[3]]) for r in table["rows"]},
                        )
                    )
        trace.foretold_seen.sort(key=lambda pair: pair[0])


def _parse_owner_type_counts(table: Any) -> dict[tuple[int, int], int]:
    out: dict[tuple[int, int], int] = {}
    if not isinstance(table, dict):
        return out
    for key, val in table.items():
        if ":" not in str(key):
            continue
        owner_s, kind_s = str(key).split(":", 1)
        if owner_s.isdigit() and kind_s.isdigit():
            out[(int(owner_s), int(kind_s))] = int(val)
    return out


def _ingest_eye_json(trace: MatchTrace, data: dict[str, Any] | list[dict[str, Any]]) -> None:
    """Ingest a single `eye.json` snapshot or a list of `eye.json` frames."""
    frames = data if isinstance(data, list) else [data]
    rich_snaps: list[dict[str, Any]] = []
    for frame in frames:
        if not isinstance(frame, dict):
            continue
        tick = int(frame.get("tick", 0))
        trace.map_name = frame.get("map") or trace.map_name
        trace.first_tick = tick if trace.first_tick == 0 else min(trace.first_tick, tick)
        trace.last_tick = max(trace.last_tick, tick)

        players_delta: dict[str, dict[str, int]] = {}
        for p in frame.get("players", ()):
            seat = int(p.get("slot", p.get("place", 0)))
            if seat <= 0:
                continue
            trace.players_meta.setdefault(
                seat,
                PlayerMeta(
                    seat=seat,
                    team=p.get("team"),
                    name=p.get("name"),
                    ai_type=p.get("ai_type"),
                    current_ai=p.get("current_ai"),
                ),
            )
            cur = {k: int(p[k]) for k in lived.PLAYER if k in p and p[k] is not None}
            for idx_g, val in enumerate(p.get("goods", ()), 1):
                cur[f"g{idx_g}"] = int(val)
            if "gold" in p and f"g{GOLD_WARE}" not in cur:
                cur[f"g{GOLD_WARE}"] = int(p["gold"])
            players_delta[str(seat)] = cur

        units_raw = frame.get("units")
        buildings_raw = frame.get("buildings")
        if isinstance(units_raw, list) or (isinstance(units_raw, dict) and "columns" in units_raw):
            rich_snaps.append(frame)
        else:
            u_counts = _parse_owner_type_counts(units_raw)
            b_counts = _parse_owner_type_counts(buildings_raw)
            trace.aggregate_units.append((tick, u_counts))
            trace.aggregate_buildings.append((tick, b_counts))
            if players_delta and (trace.lives.last is None or tick > trace.lives.last):
                trace.lives.add({"t": tick, "p": players_delta})

    if rich_snaps:
        _synthesize_lives_from_snapshots(trace, rich_snaps)


def _ingest_ucp_log(trace: MatchTrace, path: str) -> None:
    """Parse relevant fault lines (fire, plague, stall) out of `ucp3.log`."""
    with io.open(path, encoding="utf-8", errors="replace") as handle:
        for raw in handle:
            line = raw.strip()
            if not line:
                continue
            for tag, pattern in _LOG_TAGS:
                if not pattern.search(line):
                    continue
                tick_m = _LOG_TICK_RE.search(line)
                tile_m = _LOG_TILE_RE.search(line)
                seat_m = _LOG_SEAT_RE.search(line)
                tick = int(tick_m.group(1)) if tick_m else 0
                tile = (int(tile_m.group(1)), int(tile_m.group(2))) if tile_m else None
                seat = int(seat_m.group(1)) if seat_m else None
                trace.log_notes.append(LogNote(tick=tick, tile=tile, seat=seat, tag=tag, text=line))
                if tick > trace.last_tick:
                    trace.last_tick = tick
                break


def _peek_format(path: str) -> tuple[str, Any]:
    """Classify input file without loading the entire file into memory."""
    lower = path.lower()
    if lower.endswith(".log") or lower.endswith(".txt"):
        return "ucp_log", None
    if lower.endswith(".json") and not lower.endswith(".jsonl"):
        with io.open(path, encoding="utf-8", errors="replace") as handle:
            data = json.load(handle)
        return "eye_json", data
    for first in _iter_jsonl(path):
        if "t" in first or "lives" in first or "letters" in first:
            return "lives", None
        if "kind" in first:
            return "match", None
        if "players" in first and "tick" in first:
            return "eye_json_lines", None
        break
    return "lives", None


def load_recording(
    path: str | os.PathLike[str],
    *,
    record_path: str | os.PathLike[str] | None = None,
    log_path: str | os.PathLike[str] | None = None,
) -> MatchTrace:
    """Load any supported recording format into a unified `MatchTrace`."""
    resolved = str(Path(path))
    kind, preloaded = _peek_format(resolved)
    trace = MatchTrace(source_path=resolved, source_kind=kind)

    if kind == "lives":
        _ingest_lives_stream(trace, resolved)
    elif kind == "match":
        _ingest_match_record(trace, resolved, include_snapshots=True)
    elif kind == "eye_json":
        _ingest_eye_json(trace, preloaded)
    elif kind == "eye_json_lines":
        trace.source_kind = "eye_json"
        _ingest_eye_json(trace, list(_iter_jsonl(resolved)))
    elif kind == "ucp_log":
        _ingest_ucp_log(trace, resolved)

    if record_path is not None:
        _ingest_match_record(trace, str(Path(record_path)), include_snapshots=not trace.lives.units)

    if log_path is not None:
        _ingest_ucp_log(trace, str(Path(log_path)))
    else:
        sibling_log = Path(resolved).with_name("ucp3.log")
        if sibling_log.is_file() and str(sibling_log) != resolved:
            with contextlib.suppress(OSError):
                _ingest_ucp_log(trace, str(sibling_log))

    return trace


def build_foretold_seen(trace: MatchTrace) -> list[tuple[int, dict[int, tuple[int, int, int]]]]:
    """Return `[(tick, {number: (owner, kind, health)})]` for `ai.eye.foretold.storms`."""
    if trace.foretold_seen:
        return trace.foretold_seen
    ticks = sorted(
        {
            *(int(e["tick"]) for e in trace.events if "tick" in e),
            *(
                int(e["tick"]) + step
                for e in trace.events
                if e.get("name") == "storm_foretold"
                for step in (row[0] for row in e.get("course", ()))
            ),
        }
    )
    if not ticks and trace.lives.first is not None:
        ticks = [trace.lives.first, trace.lives.last]
    out: list[tuple[int, dict[int, tuple[int, int, int]]]] = []
    for tick in ticks:
        state: dict[int, tuple[int, int, int]] = {}
        for life in trace.lives.units.values():
            if life.born <= tick and (life.gone is None or tick < life.gone):
                owner, kind, _ = life.was(tick)
                state[life.number] = (owner, kind, life.health(tick))
        out.append((tick, state))
    return out


__all__ = [
    "BuildingSnapshot",
    "DEPOSIT_CODES",
    "GOLD_WARE",
    "LogNote",
    "MAP_SIZE",
    "MOAT_CODES",
    "MatchTrace",
    "PlayerMeta",
    "PlayerSnapshot",
    "StateSnapshot",
    "UnitSnapshot",
    "WALL_CODES",
    "build_foretold_seen",
    "harm",
    "iter_jsonl",
    "load_recording",
]
