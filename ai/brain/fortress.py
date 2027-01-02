"""Fortification stairs, attached-tower climbability, stand-ground garrison, and elevation defense.

Every geometric and combat rule here is derived directly from OpenSHC (SHC 1.41 C++):
- Perpendicular inward stairs (`M_MAPPER_STAIR = 27`):
  `TileMapState/validateWallBuildPath.cpp:82-95,212-246`,
  `TileMapState/isTileEnclosedByWallsOrGates.cpp:15-36`,
  `TileMapState/getMaxWallHeightInBrushArea.cpp:11-32`,
  `TileMapState/placeWalls.cpp:63-140,250-252`.
  Stairs must start 1 tile inside a non-crenellated wall and drag perpendicularly inward
  (~5 tiles for a high wall of height +90, descending by 16 per step).
- Attached-tower climbability invariant:
  `TileMapState/placeTower.cpp:17-53` NEVER calls `PathFindingState::createClimbData`,
  unlike `placeGatehouseSmall.cpp:50-54` and `placeGatehouseLarge.cpp:50-54`.
  Therefore every garrisonable tower must attach directly to a gatehouse or a
  stair-connected wall with no crenellations blocking its access tile.
- Anti-assassin gatehouse guard & stand-ground garrison (`GCT_UNIT_STANCE = 70`,
  `USE_STAND_GROUND = 0`):
  `BuildingsState/updateGateDrawBridgeOpenCloseLogic.cpp:31-294` flips an undefended
  gatehouse to any attacking unit (including a lone stealth assassin) and opens it.
  Stationing stand-ground defenders on every gatehouse prevents silent capture and stops
  idle wandering (`UpdateArabianArcher.cpp:211`, `UpdateCrossbowman.cpp:186`).
- Elevation advantage:
  `UnitsState/prepareProjectileTarget.cpp:67-115` (downhill 0% archer scatter vs uphill
  scatter up to 280/300 = 93.3%) and `UnitsState/processEntityDamageToUnit.cpp:328-337`
  (uphill fire beyond 30 height units deals 1/3 arrow damage, 1/2 ballista damage, 1/20
  against oil-carrying engineers).
"""

from __future__ import annotations

import collections
import dataclasses
import importlib.util
import math
import os
import sys
from collections.abc import Mapping

# ---------------------------------------------------------------------------
# Singleton sibling / facts loading (compatible with package & _loader imports)
# ---------------------------------------------------------------------------


def _load_loader():
    mod = sys.modules.get("samurai__loader") or sys.modules.get("ai._loader")
    if mod is not None:
        sys.modules.setdefault("samurai__loader", mod)
        return mod
    path = os.path.abspath(
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "_loader.py")
    )
    spec = importlib.util.spec_from_file_location("samurai__loader", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["samurai__loader"] = mod
    try:
        spec.loader.exec_module(mod)
    except BaseException:
        if sys.modules.get("samurai__loader") is mod:
            del sys.modules["samurai__loader"]
        raise
    return mod


_LOADER = _load_loader()
facts = _LOADER.load_facts()
castle = _LOADER.beside(__file__, "castle")
garrison = _LOADER.beside(__file__, "garrison")

# ---------------------------------------------------------------------------
# OpenSHC Constants
# ---------------------------------------------------------------------------

MAP_TILES = facts.MAP_TILES
STAIR_MAPPER = facts.M_MAPPER_STAIR
STAIR_STEP_HEIGHT = 16  # validateWallBuildPath.cpp:91,250 & placeWalls.cpp:132,250
STAIR_MIN_WALL_HEIGHT = 17  # validateWallBuildPath.cpp:91 (height <= 16 rejected)
WALL_HIGH_HEIGHT = facts.WALL_HIGH_HEIGHT  # 90 -> 5 stair tiles
WALL_LOW_HEIGHT = facts.WALL_LOW_HEIGHT  # 60 -> 3 stair tiles

UPHILL_DAMAGE_HEIGHT_DELTA = 30  # processEntityDamageToUnit.cpp:328
UPHILL_STEEP_SCATTER_DELTA = 75  # prepareProjectileTarget.cpp:96
UPHILL_SCATTER_CAP = 280  # prepareProjectileTarget.cpp:114
SCATTER_DENOMINATOR = 300  # prepareProjectileTarget.cpp:120

DOWNHILL_SIEGE_SCATTER = {
    facts.CATAPULT: 20,
    facts.BALLISTA: 20,
    facts.FIRE_BALLISTA: 10,
    facts.TREBUCHET: 50,
    facts.MANGONEL: 60,
}
UPHILL_SIEGE_SCATTER_BONUS = {
    facts.CATAPULT: 40,
    facts.BALLISTA: 40,
    facts.TREBUCHET: 60,
    facts.MANGONEL: 70,
}

ORTHOGONAL_DIRS = ((1, 0), (-1, 0), (0, 1), (0, -1))
GARRISONABLE_TOWERS = facts.TOWERS  # (74, 75, 76, 77, 78)
SQUARE_AND_ROUND_TOWERS = (
    facts.TOWER_DEFENSE_TYPE,
    facts.TOWER_SQUARE_TYPE,
    facts.TOWER_ROUND_TYPE,
)
# OpenSHC `placeGatehouseSmall.cpp:47` (`variation == 80` E-W vs `81` N-S) & `VillageStudio/lib/gebaeude.json`
GATE_SMALL_NS = (144, 0x51)  # M_MAPPER_GATE_STONE1A, 5x5, N-S passage
GATE_SMALL_EW = (145, 0x50)  # M_MAPPER_GATE_STONE1B, 5x5, E-W passage
TOWER_SQUARE_MAPPER = 113  # M_MAPPER_TOWER4 (`BT_TOWER4`, 6x6, height 192, immune to Tunnelers)
CRITICAL_LORD_HP_RATIO = 0.35
BASE_LORD_SAFETY_RATIO = 0.50
MAX_LORD_SAFETY_RATIO = 0.85

# OpenSHC `DAT_UnitPropertiesDefinedData::ABLE_TO_CLIMB_TOWERS[80]` (`setDestinationForUnit.cpp:26`
# & `shc-lexicon/data/research/shc_wiki/units.json`): exact unit types with `ABLE_TO_CLIMB_TOWERS == 0`
# that CANNOT climb walls, stairs, gatehouses, or towers (mounted cavalry, laddermen, and siege engines).
NON_CLIMBABLE_TYPES: frozenset[int] = frozenset(
    {
        facts.KNIGHT,  # 28: UT_E_KNIGHT
        facts.LADDERMAN,  # 29: UT_E_LADDER
        facts.CATAPULT,  # 39: UT_S_CATAPULT
        facts.TREBUCHET,  # 40: UT_S_TREBUCHET
        facts.MANGONEL,  # 41: UT_S_MANGONEL
        facts.SIEGE_TOWER,  # 58: UT_S_TOWER
        facts.BATTERING_RAM,  # 59: UT_S_BATTERINGRAM
        facts.BALLISTA,  # 61: UT_S_BALLISTA
        facts.HORSE_ARCHER,  # 74: UT_A_HARCHER
        facts.FIRE_BALLISTA,  # 77: UT_S_FBALLISTA
    }
)
CLIMBABLE_RANGED_TYPES: frozenset[int] = frozenset(
    u for u in facts.RANGED_UNITS if u not in NON_CLIMBABLE_TYPES
)
CLIMBABLE_MELEE_TYPES: frozenset[int] = frozenset(
    u for u in facts.MELEE_UNITS if u not in NON_CLIMBABLE_TYPES
)


def can_climb_fortifications(unit_type: int) -> bool:
    """True iff `unit_type` can climb towers, gatehouses, and walls per OpenSHC `ABLE_TO_CLIMB_TOWERS[80]`.

    Grounded in `OpenSHC/src/OpenSHC/Map/Units/UnitsState/setDestinationForUnit.cpp:26`:
    Horse Archers (`74`), Knights (`28`), Laddermen (`29`), and siege engines (`39, 40, 41, 58, 59, 61, 77`)
    all have `ABLE_TO_CLIMB_TOWERS == 0` and must NEVER be assigned to towers or walls.
    """
    if isinstance(unit_type, bool):
        return False
    try:
        ut = int(unit_type)
    except (TypeError, ValueError):
        return False
    if ut < 0 or ut >= 80:
        return False
    return ut not in NON_CLIMBABLE_TYPES


# ---------------------------------------------------------------------------
# Map & Geometry Helpers
# ---------------------------------------------------------------------------


def on_map(tile: tuple[int, int]) -> bool:
    """True when `(x, y)` lies inside Stronghold Crusader's 400x400 diamond map."""
    x, y = tile
    if y < 0 or y >= MAP_TILES:
        return False
    half = MAP_TILES // 2
    first = half - 1 - y if y < half else y - half
    return first <= x < MAP_TILES - first


def chessboard(a: tuple[int, int], b: tuple[int, int]) -> int:
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


def orthogonal_neighbors(tile: tuple[int, int]) -> tuple[tuple[int, int], ...]:
    x, y = tile
    return tuple((x + dx, y + dy) for dx, dy in ORTHOGONAL_DIRS)


def building_footprint(corner: tuple[int, int], building_type: int) -> frozenset[tuple[int, int]]:
    """Every tile occupied by `building_type` whose NW corner sits at `corner`."""
    side = facts.BUILDING_SIDE.get(building_type, 3)
    x0, y0 = corner
    return frozenset((x0 + dx, y0 + dy) for dx in range(side) for dy in range(side))


def tower_corner_offsets(building_type: int) -> frozenset[tuple[int, int]]:
    """Blocked parapet corner offsets marked `L_BUILDING` by OpenSHC `placeTower.cpp:36-44`.

    On a `side x side` tower (`side >= 3`, e.g. 6x6 `BT_TOWER4`/`BT_TOWER5`), the 4 corner
    offsets `(0, 0), (side - 1, 0), (0, side - 1), (side - 1, side - 1)` (indices `0, 5, 30, 35`
    for 6x6) are non-walkable parapet tiles (`L_BUILDING`), NOT walkable entrance tiles.
    """
    side = facts.BUILDING_SIDE.get(building_type, 3)
    if side < 3:
        return frozenset()
    hi = side - 1
    return frozenset(((0, 0), (hi, 0), (0, hi), (hi, hi)))


def walkable_roof_tile(corner: tuple[int, int], building_type: int) -> tuple[int, int]:
    """Return an interior walkable roof tile `(x + side // 2, y + side // 2)`.

    Avoids the NW parapet corner `(x, y)` marked `L_BUILDING` in OpenSHC `placeTower.cpp:36-44`,
    matching walkable interior roof coordinates (`UpdateTower4.cpp:41-44`,
    `UpdateGateHouseSmall.cpp:25-29`).
    """
    side = facts.BUILDING_SIDE.get(building_type, 3)
    return (corner[0] + side // 2, corner[1] + side // 2)


def _tower_entrance_border(
    corner: tuple[int, int],
    tower_type: int,
    fp: frozenset[tuple[int, int]],
) -> frozenset[tuple[int, int]]:
    """External orthogonal neighbors bordering walkable non-corner edge tiles of a tower."""
    x0, y0 = corner
    blocked_corners = frozenset((x0 + dx, y0 + dy) for dx, dy in tower_corner_offsets(tower_type))
    border: set[tuple[int, int]] = set()
    for tile in fp - blocked_corners:
        for nb in orthogonal_neighbors(tile):
            if nb not in fp:
                border.add(nb)
    return frozenset(border)


def perimeter_tiles(footprint: frozenset[tuple[int, int]]) -> frozenset[tuple[int, int]]:
    """All orthogonal perimeter tiles immediately bordering `footprint`."""
    border = set()
    for tile in footprint:
        for nb in orthogonal_neighbors(tile):
            if nb not in footprint:
                border.add(nb)
    return frozenset(border)


# ---------------------------------------------------------------------------
# 1. Perpendicular Inward Stairs (`M_MAPPER_STAIR = 27`)
# ---------------------------------------------------------------------------


@dataclasses.dataclass(frozen=True)
class StairPlan:
    """A validated perpendicular inward stair drag (`M_MAPPER_STAIR = 27`)."""

    anchor: tuple[int, int]
    start: tuple[int, int]
    end: tuple[int, int]
    inward_dir: tuple[int, int]
    tiles: tuple[tuple[int, int], ...]
    length: int
    mapper: int = STAIR_MAPPER
    stone_cost: int = 0


def stair_length_for_height(wall_height_delta: int = WALL_HIGH_HEIGHT) -> int:
    """Number of stair tiles needed to descend a wall of `wall_height_delta` cleanly.

    Derived from `placeWalls.cpp:131-139,250-252` (`steps = budget - ground - 16`,
    `budget -= 16` per tile): high wall (90) -> 5 tiles, low wall (60) -> 3 tiles.
    Returns 0 when `wall_height_delta <= 16` (rejected by `validateWallBuildPath.cpp:91`).
    """
    if wall_height_delta < STAIR_MIN_WALL_HEIGHT:
        return 0
    return math.ceil((wall_height_delta - STAIR_STEP_HEIGHT) / STAIR_STEP_HEIGHT)


def validate_stair_drag(
    start: tuple[int, int],
    end: tuple[int, int],
    wall_tiles: set[tuple[int, int]] | frozenset[tuple[int, int]],
    crenellated: set[tuple[int, int]] | frozenset[tuple[int, int]] = frozenset(),
    blocked: set[tuple[int, int]] | frozenset[tuple[int, int]] = frozenset(),
    wall_height: int = WALL_HIGH_HEIGHT,
) -> tuple[bool, str]:
    """Verify that a stair drag from `start` to `end` obeys OpenSHC stair rules.

    Rejects:
    - height <= 16
    - diagonal or zero-length drags
    - start tile on a wall or blocked tile
    - start tile not orthogonally adjacent to an uncrenellated wall anchor
    - drags parallel to the wall or into the wall (must run perpendicularly away from anchor!)
    - drags too short to reach ground level or colliding with walls/obstacles/landing blocks
    """
    needed = stair_length_for_height(wall_height)
    if needed <= 0:
        return False, "wall_too_low"
    if not on_map(start) or not on_map(end):
        return False, "off_map"
    dx = end[0] - start[0]
    dy = end[1] - start[1]
    if (dx != 0 and dy != 0) or (dx == 0 and dy == 0):
        return False, "stair_must_be_orthogonal"
    length = abs(dx) + abs(dy) + 1
    if length < needed:
        return False, "stair_too_short"
    step_x = 0 if dx == 0 else (1 if dx > 0 else -1)
    step_y = 0 if dy == 0 else (1 if dy > 0 else -1)

    if start in wall_tiles or start in blocked:
        return False, "start_blocked"

    # The anchor MUST lie directly behind `start` along (-step_x, -step_y) so the drag is
    # strictly perpendicular to the wall face (dragging parallel beside a wall or extending
    # straight off a wall endpoint fails climbability).
    anchor = (start[0] - step_x, start[1] - step_y)
    if anchor not in wall_tiles:
        return False, "not_perpendicular_to_wall"
    if anchor in crenellated:
        return False, "anchor_crenellated"

    # Reject parallel extensions off wall endpoints: if the wall continues directly behind the
    # anchor along (-step_x, -step_y) and has NO perpendicular wall neighbor at the anchor,
    # this drag is collinear/parallel to the wall axis rather than perpendicular to a wall face.
    behind_anchor = (anchor[0] - step_x, anchor[1] - step_y)
    perp_left = (anchor[0] - step_y, anchor[1] + step_x)
    perp_right = (anchor[0] + step_y, anchor[1] - step_x)
    if behind_anchor in wall_tiles and perp_left not in wall_tiles and perp_right not in wall_tiles:
        return False, "parallel_to_wall_endpoint"

    # Every tile of the stair run + the ground landing tile must be on map and clear.
    for step in range(length):
        tile = (start[0] + step_x * step, start[1] + step_y * step)
        if not on_map(tile) or tile in wall_tiles or tile in blocked:
            return False, "stair_path_blocked"
    landing = (start[0] + step_x * length, start[1] + step_y * length)
    if not on_map(landing) or landing in wall_tiles or landing in blocked:
        return False, "landing_blocked"
    return True, "ok"


def plan_perpendicular_stairs(
    wall_tiles: set[tuple[int, int]] | frozenset[tuple[int, int]],
    interior: tuple[int, int],
    blocked: set[tuple[int, int]] | frozenset[tuple[int, int]] = frozenset(),
    crenellated: set[tuple[int, int]] | frozenset[tuple[int, int]] = frozenset(),
    wall_height: int = WALL_HIGH_HEIGHT,
    preferred_anchor: tuple[int, int] | None = None,
) -> StairPlan | None:
    """Plan perpendicular inward stairs (~5 tiles from 1 tile inside the wall) toward `interior`.

    Guarantees:
    - Anchor wall tile is uncrenellated (`isTileEnclosedByWallsOrGates.cpp:18-35`).
    - Start tile sits 1 tile inside the wall along the inward orthogonal normal.
    - Drag runs strictly perpendicularly inward for `stair_length_for_height(wall_height)` tiles.
    - Every stair tile and ground landing tile is on map, clear of walls, and clear of `blocked`.
    """
    length = stair_length_for_height(wall_height)
    if length <= 0 or not wall_tiles:
        return None

    walls = frozenset(wall_tiles)
    crenels = frozenset(crenellated)
    obst = frozenset(blocked)
    candidates: list[tuple[tuple[int, int, int, int], StairPlan]] = []

    for wx, wy in sorted(walls):
        if (wx, wy) in crenels:
            continue
        # Try orthogonal normals pointing inward (dot product with vector to interior > 0, or
        # closest to interior). Also prefer wall tiles that are straight wall segments (two
        # opposite wall neighbors perpendicular to the stair normal) rather than isolated corners.
        vx, vy = interior[0] - wx, interior[1] - wy
        for nx, ny in ORTHOGONAL_DIRS:
            dot = nx * vx + ny * vy
            if dot <= 0 and (vx != 0 or vy != 0):
                continue
            start = (wx + nx, wy + ny)
            end = (wx + nx * length, wy + ny * length)
            ok, _ = validate_stair_drag(start, end, walls, crenels, obst, wall_height=wall_height)
            if not ok:
                continue
            # Check straight-wall alignment: neighbors perpendicular to (nx, ny) are walls
            px, py = -ny, nx
            straight_support = int((wx + px, wy + py) in walls) + int((wx - px, wy - py) in walls)
            tiles = tuple((wx + nx * s, wy + ny * s) for s in range(1, length + 1))
            pref_dist = 0 if preferred_anchor is None else chessboard((wx, wy), preferred_anchor)
            interior_dist = chessboard(end, interior)
            rank = (pref_dist, -straight_support, -dot, interior_dist)
            plan = StairPlan(
                anchor=(wx, wy),
                start=start,
                end=end,
                inward_dir=(nx, ny),
                tiles=tiles,
                length=length,
                mapper=STAIR_MAPPER,
                stone_cost=castle.stone(length),
            )
            candidates.append((rank, plan))

    if not candidates:
        return None
    candidates.sort(key=lambda item: (item[0], item[1].anchor, item[1].inward_dir))
    return candidates[0][1]


# ---------------------------------------------------------------------------
# 2. Attached-Tower Climbability Invariant (`placeTower.cpp`)
# ---------------------------------------------------------------------------


@dataclasses.dataclass(frozen=True)
class TowerValidation:
    """Validation result for a garrisonable tower site."""

    valid: bool
    attached: bool
    reason: str
    corner: tuple[int, int]
    tower_type: int
    access_tile: tuple[int, int] | None = None
    support_kind: str | None = None  # "gatehouse" or "stair_wall"
    footprint: frozenset[tuple[int, int]] = frozenset()


def connected_climbable_walls(
    wall_tiles: set[tuple[int, int]] | frozenset[tuple[int, int]],
    gatehouse_tiles: set[tuple[int, int]] | frozenset[tuple[int, int]] = frozenset(),
    stair_anchors: set[tuple[int, int]] | frozenset[tuple[int, int]] = frozenset(),
    crenellated: set[tuple[int, int]] | frozenset[tuple[int, int]] = frozenset(),
) -> frozenset[tuple[int, int]]:
    """Return every wall tile reachable on foot from a gatehouse or valid stair anchor.

    Walkable wall traversal crosses orthogonal non-crenellated wall tiles (`wall_tiles - crenellated`).
    """
    walls = frozenset(wall_tiles)
    crenels = frozenset(crenellated)
    gates = frozenset(gatehouse_tiles)
    walkable_walls = walls - crenels

    seeds: set[tuple[int, int]] = set()
    for anchor in stair_anchors:
        if anchor in walkable_walls:
            seeds.add(anchor)
    for gtile in gates:
        for nb in orthogonal_neighbors(gtile):
            if nb in walkable_walls:
                seeds.add(nb)

    visited = set(seeds)
    queue = collections.deque(sorted(seeds))
    while queue:
        cur = queue.popleft()
        for nb in orthogonal_neighbors(cur):
            if nb in walkable_walls and nb not in visited:
                visited.add(nb)
                queue.append(nb)
    return frozenset(visited)


def validate_attached_tower(
    corner: tuple[int, int],
    tower_type: int,
    wall_tiles: set[tuple[int, int]] | frozenset[tuple[int, int]],
    gatehouse_tiles: set[tuple[int, int]] | frozenset[tuple[int, int]] = frozenset(),
    stair_anchors: set[tuple[int, int]] | frozenset[tuple[int, int]] = frozenset(),
    crenellated: set[tuple[int, int]] | frozenset[tuple[int, int]] = frozenset(),
    blocked: set[tuple[int, int]] | frozenset[tuple[int, int]] = frozenset(),
) -> TowerValidation:
    """Enforce the OpenSHC `placeTower.cpp` climbability invariant for a tower placement.

    Because `TileMapState::placeTower` NEVER calls `createClimbData`, a standalone tower
    cannot be climbed by units. Every planned garrisonable tower MUST attach directly along
    its orthogonal perimeter to either:
    1. A gatehouse tile (`placeGatehouseSmall/Large.cpp` creates climb data), OR
    2. A stair-connected wall tile (`connected_climbable_walls`),
    AND the connecting tile must NOT be blocked by crenellations!
    """
    fp = building_footprint(corner, tower_type)
    if not all(on_map(t) for t in fp):
        return TowerValidation(False, False, "off_map", corner, tower_type, footprint=fp)

    walls = frozenset(wall_tiles)
    gates = frozenset(gatehouse_tiles)
    crenels = frozenset(crenellated)
    obst = frozenset(blocked)
    if fp & (obst | walls | gates):
        return TowerValidation(False, False, "footprint_blocked", corner, tower_type, footprint=fp)

    full_border = perimeter_tiles(fp)
    entrance_border = _tower_entrance_border(corner, tower_type, fp)
    climbable = connected_climbable_walls(walls, gates, stair_anchors, crenels)

    # Check direct gatehouse attachment first (always climbable unless crenellated).
    # Contact MUST reach a walkable non-corner edge tile (`placeTower.cpp:36-44` marks the 4
    # tower corner offsets `L_BUILDING`, NOT walkable entrance tiles).
    gate_contacts = sorted(t for t in entrance_border if t in gates and t not in crenels)
    if gate_contacts:
        return TowerValidation(
            True,
            True,
            "ok",
            corner,
            tower_type,
            access_tile=gate_contacts[0],
            support_kind="gatehouse",
            footprint=fp,
        )

    # Check stair/gate-connected non-crenellated wall attachment
    wall_contacts = sorted(t for t in entrance_border if t in climbable)
    if wall_contacts:
        return TowerValidation(
            True,
            True,
            "ok",
            corner,
            tower_type,
            access_tile=wall_contacts[0],
            support_kind="stair_wall",
            footprint=fp,
        )

    # Distinguish diagnostic failure reasons cleanly
    any_entrance_touch = entrance_border & (walls | gates)
    if any_entrance_touch:
        if any_entrance_touch <= crenels:
            return TowerValidation(
                False, False, "crenellation_blocks_door", corner, tower_type, footprint=fp
            )
        return TowerValidation(
            False, False, "wall_has_no_climb_access", corner, tower_type, footprint=fp
        )
    if full_border & (walls | gates):
        return TowerValidation(
            False, False, "corner_only_contact", corner, tower_type, footprint=fp
        )
    return TowerValidation(False, False, "unattached_tower", corner, tower_type, footprint=fp)


def plan_attached_tower(
    tower_type: int,
    wall_tiles: set[tuple[int, int]] | frozenset[tuple[int, int]],
    gatehouse_tiles: set[tuple[int, int]] | frozenset[tuple[int, int]],
    stair_anchors: set[tuple[int, int]] | frozenset[tuple[int, int]],
    threat_origin: tuple[int, int],
    crenellated: set[tuple[int, int]] | frozenset[tuple[int, int]] = frozenset(),
    blocked: set[tuple[int, int]] | frozenset[tuple[int, int]] = frozenset(),
) -> TowerValidation | None:
    """Find the best valid attached tower corner facing `threat_origin`."""
    side = facts.BUILDING_SIDE.get(tower_type, 5)
    climbable = connected_climbable_walls(wall_tiles, gatehouse_tiles, stair_anchors, crenellated)
    supports = climbable | (frozenset(gatehouse_tiles) - frozenset(crenellated))
    if not supports:
        return None

    edge_lo = 1 if side >= 3 else 0
    edge_hi = side - 2 if side >= 3 else side - 1
    candidate_corners: set[tuple[int, int]] = set()
    for sx, sy in supports:
        for off in range(edge_lo, edge_hi + 1):
            candidate_corners.add((sx + 1, sy - off))
            candidate_corners.add((sx - side, sy - off))
            candidate_corners.add((sx - off, sy + 1))
            candidate_corners.add((sx - off, sy - side))

    valid_sites: list[TowerValidation] = []
    for corner in sorted(candidate_corners):
        res = validate_attached_tower(
            corner,
            tower_type,
            wall_tiles,
            gatehouse_tiles,
            stair_anchors,
            crenellated=crenellated,
            blocked=blocked,
        )
        if res.valid:
            valid_sites.append(res)

    if not valid_sites:
        return None

    def score(site: TowerValidation) -> tuple[int, int, tuple[int, int]]:
        center = (site.corner[0] + side // 2, site.corner[1] + side // 2)
        gate_bonus = 0 if site.support_kind == "gatehouse" else 1
        return (chessboard(center, threat_origin), gate_bonus, site.corner)

    return min(valid_sites, key=score)


@dataclasses.dataclass(frozen=True)
class BastionStep:
    """Next OpenSHC-verified defensive fortress placement (`BT_GATEHOUSESMALL` -> attached `BT_TOWER4`).

    Grounded in OpenSHC:
    - `placeGatehouseSmall.cpp:47-53`: creates climb data (`createClimbData(4, ...)`) and sets
      `L_WALL_OR_GATEHOUSE` across its 5x5 footprint (`variation = 0x50` E-W or `0x51` N-S).
    - `placeTower.cpp:17-57` & `computeBuildingEntranceFlagsForOrientations.cpp:44-53`:
      `BT_TOWER4` (`mapper = 113`, 6x6, height 192, Tunneler-immune) NEVER creates climb data and
      gains roof entrance flags (`field_0x280`) ONLY when orthogonally adjacent to a non-crenellated
      `L_WALL_OR_GATEHOUSE` tile (gatehouse or stair-connected wall).
    """

    kind: str  # "gatehouse" or "tower"
    building_type: int
    mapper: int
    size: int
    variation: int
    corner: tuple[int, int]
    access_tile: tuple[int, int] | None = None
    support_kind: str | None = None
    paired_tower_corner: tuple[int, int] | None = None


def _attached_tower_sites_for(
    tower_type: int,
    wall_tiles: frozenset[tuple[int, int]],
    gate_tiles: frozenset[tuple[int, int]],
    stair_anchors: frozenset[tuple[int, int]],
    threat_origin: tuple[int, int],
    *,
    crenellated: frozenset[tuple[int, int]] = frozenset(),
    blocked: frozenset[tuple[int, int]] = frozenset(),
    bad_corners: frozenset[tuple[int, int]] = frozenset(),
    can_place=None,
) -> list[TowerValidation]:
    """Return all valid attached tower placements ordered best-first toward `threat_origin`."""
    side = facts.BUILDING_SIDE.get(tower_type, 6)
    climbable = connected_climbable_walls(wall_tiles, gate_tiles, stair_anchors, crenellated)
    supports = climbable | (gate_tiles - crenellated)
    if not supports:
        return []

    edge_lo = 1 if side >= 3 else 0
    edge_hi = side - 2 if side >= 3 else side - 1
    candidate_corners: set[tuple[int, int]] = set()
    for sx, sy in supports:
        for off in range(edge_lo, edge_hi + 1):
            for corner in (
                (sx + 1, sy - off),
                (sx - side, sy - off),
                (sx - off, sy + 1),
                (sx - off, sy - side),
            ):
                if corner not in bad_corners:
                    candidate_corners.add(corner)

    valid_sites: list[TowerValidation] = []
    for corner in sorted(candidate_corners):
        if can_place is not None and not can_place(corner, side):
            continue
        res = validate_attached_tower(
            corner,
            tower_type,
            wall_tiles,
            gate_tiles,
            stair_anchors,
            crenellated=crenellated,
            blocked=blocked,
        )
        if res.valid and res.attached:
            valid_sites.append(res)

    valid_sites.sort(
        key=lambda site: (
            chessboard((site.corner[0] + side // 2, site.corner[1] + side // 2), threat_origin),
            0 if site.support_kind == "gatehouse" else 1,
            site.corner,
        )
    )
    return valid_sites


def plan_bastion_site(
    home: tuple[int, int],
    threat_origin: tuple[int, int],
    existing_gates: list[dict] | tuple[dict, ...] = (),
    existing_towers: list[dict] | tuple[dict, ...] = (),
    wall_tiles: set[tuple[int, int]] | frozenset[tuple[int, int]] = frozenset(),
    stair_anchors: set[tuple[int, int]] | frozenset[tuple[int, int]] = frozenset(),
    crenellated: set[tuple[int, int]] | frozenset[tuple[int, int]] = frozenset(),
    blocked: set[tuple[int, int]] | frozenset[tuple[int, int]] = frozenset(),
    bad_corners: set[tuple[int, int]] | frozenset[tuple[int, int]] = frozenset(),
    can_place=None,
    min_dist: int = 9,
    max_dist: int = 24,
    max_towers: int = 1,
) -> BastionStep | None:
    """Plan the next step of a Compact Citadel Bastion (`BT_GATEHOUSESMALL` + attached `BT_TOWER4`).

    - Returns `None` once at least `max_towers` attached `BT_TOWER4`/`BT_TOWER5` stand (default `1`).
    - If a gatehouse or climbable wall already stands, returns the best attached `BT_TOWER4` site.
    - Otherwise picks a 5x5 `BT_GATEHOUSESMALL` corner between `home` and `threat_origin` that is
      guaranteed to admit an orthogonally-attached 6x6 `BT_TOWER4` right beside it!
    """
    high_towers = (facts.TOWER_SQUARE_TYPE, facts.TOWER_ROUND_TYPE)
    tower_limit = max(1, int(max_towers))
    attached_high = sum(
        1 for t in existing_towers if t.get("attached") is True and t.get("type") in high_towers
    )
    if attached_high >= tower_limit:
        return None

    walls = frozenset(wall_tiles)
    stairs = frozenset(stair_anchors)
    crenels = frozenset(crenellated)
    obst_set = set(blocked)
    for tower in existing_towers:
        if "tile" in tower:
            ttype = int(tower.get("type", facts.TOWER_SQUARE_TYPE))
            obst_set.update(building_footprint(tuple(tower["tile"]), ttype))
    obst = frozenset(obst_set)
    bad = frozenset(bad_corners)

    gate_tiles_set: set[tuple[int, int]] = set()
    for gate in existing_gates:
        gtype = int(gate.get("type", facts.GATEHOUSE_SMALL_TYPE))
        gate_tiles_set.update(building_footprint(tuple(gate["tile"]), gtype))
    gate_tiles = frozenset(gate_tiles_set)

    # Step 2: if a gatehouse or climbable wall already exists, attach the Height-192 Square Tower!
    tower_sites = _attached_tower_sites_for(
        facts.TOWER_SQUARE_TYPE,
        walls,
        gate_tiles,
        stairs,
        threat_origin,
        crenellated=crenels,
        blocked=obst,
        bad_corners=bad,
        can_place=can_place,
    )
    if tower_sites:
        best = tower_sites[0]
        return BastionStep(
            kind="tower",
            building_type=facts.TOWER_SQUARE_TYPE,
            mapper=TOWER_SQUARE_MAPPER,
            size=facts.BUILDING_SIDE[facts.TOWER_SQUARE_TYPE],
            variation=0,
            corner=best.corner,
            access_tile=best.access_tile,
            support_kind=best.support_kind,
        )

    # If a gatehouse already exists but no attached tower fits next to it, still allow a new anchor
    # gatehouse only when we haven't hit our gatehouse ceiling (`max(2, tower_limit)`).
    if len(existing_gates) >= max(2, tower_limit):
        return None

    # Step 1: place a 5x5 Small Stone Gatehouse facing `threat_origin` WITH guaranteed room for
    # an orthogonally-attached 6x6 `BT_TOWER4` right next to it.
    if max_dist < 0 or min_dist > max_dist:
        return None

    gate_side = facts.BUILDING_SIDE[facts.GATEHOUSE_SMALL_TYPE]
    tower_side = facts.BUILDING_SIDE[facts.TOWER_SQUARE_TYPE]
    g_half = gate_side // 2
    t_half = tower_side // 2
    vx = threat_origin[0] - home[0]
    vy = threat_origin[1] - home[1]
    mapper, variation = GATE_SMALL_EW if abs(vx) >= abs(vy) else GATE_SMALL_NS

    hx, hy = home
    keep_center = (hx + 3, hy + 3)

    # Precompute a 2D prefix sum (integral image) of invalid tiles ONCE across the search window
    # [hx - max_dist - tower_side .. hx + max_dist + gate_side + tower_side - 1] so every 5x5
    # gatehouse and 6x6 tower footprint check runs in O(1) without allocating sets per corner.
    x_lo = hx - max_dist - tower_side
    y_lo = hy - max_dist - tower_side
    x_hi = hx + max_dist + gate_side + tower_side - 1
    y_hi = hy + max_dist + gate_side + tower_side - 1
    width = x_hi - x_lo + 1
    height = y_hi - y_lo + 1
    blocked_all = obst | walls | gate_tiles
    psum = [[0] * (width + 1) for _ in range(height + 1)]
    half_map = MAP_TILES // 2
    for iy in range(height):
        y = y_lo + iy
        row = psum[iy + 1]
        prev_row = psum[iy]
        if 0 <= y < MAP_TILES:
            first_x = half_map - 1 - y if y < half_map else y - half_map
            last_x = MAP_TILES - first_x
        else:
            first_x = MAP_TILES
            last_x = -1
        row_sum = 0
        for ix in range(width):
            x = x_lo + ix
            if not (first_x <= x < last_x) or (x, y) in blocked_all:
                row_sum += 1
            row[ix + 1] = prev_row[ix + 1] + row_sum

    def rect_clear(rx: int, ry: int, side: int) -> bool:
        ix0 = rx - x_lo
        iy0 = ry - y_lo
        ix1 = ix0 + side
        iy1 = iy0 + side
        return psum[iy1][ix1] - psum[iy0][ix1] - psum[iy1][ix0] + psum[iy0][ix0] == 0

    tower_placeable_cache: dict[tuple[int, int], bool] = {}

    def is_tower_placeable(tx: int, ty: int) -> bool:
        key = (tx, ty)
        cached = tower_placeable_cache.get(key)
        if cached is not None:
            return cached
        ok = (
            key not in bad
            and rect_clear(tx, ty, tower_side)
            and (can_place is None or bool(can_place(key, tower_side)))
        )
        tower_placeable_cache[key] = ok
        return ok

    # Precompute the 32 direct non-corner orthogonal offsets (dtx, dty) of a 6x6 tower touching a
    # 5x5 gatehouse (`placeTower.cpp:36-44` excludes the 4 parapet corners of the tower).
    t_edge_lo = 1 if tower_side >= 3 else 0
    t_edge_hi = tower_side - 2 if tower_side >= 3 else tower_side - 1
    d_lo = -t_edge_hi
    d_hi = gate_side - 1 - t_edge_lo
    tower_rel_offsets: list[tuple[int, int, tuple[tuple[int, int], ...]]] = []
    for d in range(d_lo, d_hi + 1):
        ov_lo = max(0, d + t_edge_lo)
        ov_hi = min(gate_side - 1, d + t_edge_hi)
        tower_rel_offsets.append(
            (gate_side, d, tuple((gate_side - 1, cy) for cy in range(ov_lo, ov_hi + 1)))
        )
        tower_rel_offsets.append((-tower_side, d, tuple((0, cy) for cy in range(ov_lo, ov_hi + 1))))
        tower_rel_offsets.append(
            (d, gate_side, tuple((cx, gate_side - 1) for cx in range(ov_lo, ov_hi + 1)))
        )
        tower_rel_offsets.append((d, -tower_side, tuple((cx, 0) for cx in range(ov_lo, ov_hi + 1))))

    max_shift = max(
        max(abs(dtx + t_half - g_half), abs(dty + t_half - g_half))
        for dtx, dty, _ in tower_rel_offsets
    )
    tx_threat, ty_threat = threat_origin
    best_choice: tuple[tuple[int, int, tuple[int, int]], BastionStep] | None = None

    # Scan candidate corners in a forward cone toward threat_origin (coarse step=2 first, then 1).
    # Sorting gatehouse candidates by distance to threat_origin enables exact L_inf lower-bound
    # pruning (`dist_threat - max_shift > best_dist`) so flat maps finish in <5 ms.
    for step in (2, 1):
        gate_candidates: list[tuple[int, int, tuple[int, int]]] = []
        for gy in range(hy - max_dist, hy + max_dist + 1, step):
            cy = gy + g_half
            dy_keep = cy - keep_center[1]
            for gx in range(hx - max_dist, hx + max_dist + 1, step):
                if (
                    step == 1
                    and (gx - (hx - max_dist)) % 2 == 0
                    and (gy - (hy - max_dist)) % 2 == 0
                ):
                    continue
                cx = gx + g_half
                dx_keep = cx - keep_center[0]
                dist_home = max(abs(dx_keep), abs(dy_keep))
                if dist_home < min_dist or dist_home > max_dist:
                    continue
                # Bias to forward hemisphere toward threat_origin when threat != home
                if (vx != 0 or vy != 0) and (dx_keep * vx + dy_keep * vy < 0):
                    continue
                corner = (gx, gy)
                if corner in bad or not rect_clear(gx, gy, gate_side):
                    continue
                dist_threat = max(abs(cx - tx_threat), abs(cy - ty_threat))
                gate_candidates.append((dist_threat, abs(dist_home - 14), corner))

        gate_candidates.sort()
        for dist_threat, home_pen, corner in gate_candidates:
            if best_choice is not None and dist_threat - max_shift > best_choice[0][0]:
                break
            if can_place is not None and not can_place(corner, gate_side):
                continue
            gx, gy = corner
            best_tower_key: tuple[int, tuple[int, int]] | None = None
            for dtx, dty, contacts in tower_rel_offsets:
                tx = gx + dtx
                ty = gy + dty
                t_dist = max(abs(tx + t_half - tx_threat), abs(ty + t_half - ty_threat))
                if best_tower_key is not None and (t_dist, (tx, ty)) >= best_tower_key:
                    continue
                if best_choice is not None and (t_dist, home_pen, corner) >= best_choice[0]:
                    continue
                if crenels and not any(
                    (gx + ccx, gy + ccy) not in crenels for ccx, ccy in contacts
                ):
                    continue
                if is_tower_placeable(tx, ty):
                    best_tower_key = (t_dist, (tx, ty))
            if best_tower_key is not None:
                rank = (best_tower_key[0], home_pen, corner)
                if best_choice is None or rank < best_choice[0]:
                    best_choice = (
                        rank,
                        BastionStep(
                            kind="gatehouse",
                            building_type=facts.GATEHOUSE_SMALL_TYPE,
                            mapper=mapper,
                            size=gate_side,
                            variation=variation,
                            corner=corner,
                            paired_tower_corner=best_tower_key[1],
                        ),
                    )
        if best_choice is not None:
            break

    return best_choice[1] if best_choice is not None else None


# ---------------------------------------------------------------------------
# 3. Stand-Ground Garrison & Anti-Assassin Gatehouse Guard
# ---------------------------------------------------------------------------


@dataclasses.dataclass(frozen=True)
class GarrisonOrder:
    """Garrison assignment with explicit OpenSHC `USE_STAND_GROUND (0)` stance."""

    unit_ids: tuple[int, ...]
    destination: tuple[int, int]
    role: str  # "gatehouse_guard", "tower_garrison", "wall_garrison", "keep_garrison"
    building_id: int | None
    stance: int = facts.USE_STAND_GROUND
    stance_command_code: int = facts.GCT_UNIT_STANCE


def recommended_garrison_size(enemy_lords: tuple[int, ...] | list[int], tick: int) -> int:
    """Use `garrison.py` to estimate defensive archer count needed against known enemy AIs."""
    if not enemy_lords:
        return 8
    max_pressure = max(
        garrison.at(lord, True, tick) + garrison.at(lord, False, tick) * 0.5 for lord in enemy_lords
    )
    return max(6, min(40, int(math.ceil(max_pressure * 0.6))))


def plan_garrison_assignments(
    ranged_units: list[int] | tuple[int, ...],
    melee_units: list[int] | tuple[int, ...],
    gatehouses: list[dict],
    towers: list[dict],
    keep_tile: tuple[int, int],
    threat_origin: tuple[int, int],
    wall_positions: list[tuple[int, int]] = (),
    enemy_lords: tuple[int, ...] | list[int] = (),
    min_gate_guards: int | None = None,
    per_tower_cap: int = 8,
    assassin_threat: bool | None = None,
    *,
    unit_kinds: Mapping[int, int] | None = None,
    wall_tiles: set[tuple[int, int]] | frozenset[tuple[int, int]] | None = None,
    stair_anchors: set[tuple[int, int]] | frozenset[tuple[int, int]] | None = None,
    crenellated: set[tuple[int, int]] | frozenset[tuple[int, int]] = frozenset(),
    climbable_walls: set[tuple[int, int]] | frozenset[tuple[int, int]] | None = None,
) -> list[GarrisonOrder]:
    """Assign stand-ground garrison defenders (`GCT_UNIT_STANCE = 70`, `USE_STAND_GROUND = 0`).

    Priority order:
    1. **Anti-Assassin Gatehouse Guard**: every own gatehouse receives at least `min_gate_guards`
       climbable melee defenders (falling back to climbable ranged if no melee available) stationed
       directly on the gatehouse tile with `USE_STAND_GROUND = 0`, preventing silent capture and
       opening in `updateGateDrawBridgeOpenCloseLogic.cpp:31-294`.
    2. **Climbable Towers**: highest elevation & forward threat-facing attached towers receive
       climbable foot ranged defenders (`attached` must be True if specified; unattached towers are
       skipped!). Non-climbing units (`HORSE_ARCHER = 74`, `KNIGHT = 28`, siege engines) are
       strictly excluded whenever `unit_kinds` is provided (`setDestinationForUnit.cpp:26`).
    3. **Climbable Walls**: remaining climbable ranged units split across reachable wall positions
       facing `threat_origin`. When wall connectivity data (`climbable_walls`, `wall_tiles`, or
       `stair_anchors`) is provided, wall slots are filtered through `connected_climbable_walls`
       so shooters are never posted to unreachable isolated wall tiles!
    4. **Keep Roof**: any remaining climbable ranged defenders stand ground on `keep_tile`.

    `assassin_threat` must reflect observed enemy assassin pressure (or explicit caller intent);
    `enemy_lords` is accepted for call-site compatibility and is NOT consulted against computer-AI
    assassin file limits (`facts.ASSASSINS`) to enforce seen-only F14 / R3 fairness compliance.
    When a gatehouse/tower entry supplies `"garrison_tile"`, that walkable interior roof tile is
    used as the order destination; otherwise `"tile"` is preserved for backwards compatibility.
    """
    orders: list[GarrisonOrder] = []
    if unit_kinds is not None:
        free_melee = [
            uid
            for uid in melee_units
            if uid not in unit_kinds or can_climb_fortifications(unit_kinds[uid])
        ]
        free_ranged = [
            uid
            for uid in ranged_units
            if uid not in unit_kinds or can_climb_fortifications(unit_kinds[uid])
        ]
    else:
        free_melee = list(melee_units)
        free_ranged = list(ranged_units)

    has_assassin_threat = bool(assassin_threat)
    gate_quota = (
        (2 if has_assassin_threat else 1) if min_gate_guards is None else max(1, min_gate_guards)
    )

    # 1. Anti-Assassin Gatehouse Guard (strictly mandatory on every gatehouse, round-robin!)
    # Distribute 1 defender per gatehouse FIRST before reinforcing any gatehouse with a 2nd guard,
    # preventing an undefended secondary gatehouse from flipping to a lone assassin.
    ordered_gates = sorted(
        gatehouses,
        key=lambda g: (
            chessboard(tuple(g.get("garrison_tile") or g["tile"]), threat_origin),
            g.get("id", 0),
        ),
    )
    gate_picks: list[list[int]] = [[] for _ in ordered_gates]
    for _round in range(gate_quota):
        for idx in range(len(ordered_gates)):
            if free_melee:
                gate_picks[idx].append(free_melee.pop(0))
            elif free_ranged:
                gate_picks[idx].append(free_ranged.pop(0))
    for gate, picked in zip(ordered_gates, gate_picks, strict=True):
        if picked:
            orders.append(
                GarrisonOrder(
                    unit_ids=tuple(picked),
                    destination=tuple(gate.get("garrison_tile") or gate["tile"]),
                    role="gatehouse_guard",
                    building_id=gate.get("id"),
                    stance=facts.USE_STAND_GROUND,
                )
            )

    # 2. Attached Climbable Towers (highest elevation & nearest threat first).
    # Require explicit verified attachment (`attached is True`) — never assume missing metadata
    # is climbable (`TileMapState::placeTower` creates zero climb data!).
    climbable_towers = [t for t in towers if t.get("attached") is True]
    climbable_towers.sort(
        key=lambda t: (
            -facts.STRUCTURE_HEIGHT.get(t.get("type", facts.TOWER_SQUARE_TYPE), 180),
            chessboard(tuple(t.get("garrison_tile") or t["tile"]), threat_origin),
            t.get("id", 0),
        )
    )
    for tower in climbable_towers:
        if not free_ranged:
            break
        cap = int(tower.get("capacity", per_tower_cap))
        chunk = free_ranged[:cap]
        free_ranged = free_ranged[cap:]
        if chunk:
            orders.append(
                GarrisonOrder(
                    unit_ids=tuple(chunk),
                    destination=tuple(tower.get("garrison_tile") or tower["tile"]),
                    role="tower_garrison",
                    building_id=tower.get("id"),
                    stance=facts.USE_STAND_GROUND,
                )
            )

    # 3. Climbable Walls (filter through connected_climbable_walls when connectivity data is given)
    if free_ranged and wall_positions:
        eligible_walls = [tuple(p) for p in wall_positions]
        if climbable_walls is not None:
            reachable_set = frozenset(tuple(p) for p in climbable_walls)
            eligible_walls = [p for p in eligible_walls if p in reachable_set]
        elif wall_tiles is not None or stair_anchors is not None:
            gate_tiles_set: set[tuple[int, int]] = set()
            for gate in gatehouses:
                if "tile" in gate:
                    gtype = int(gate.get("type", facts.GATEHOUSE_SMALL_TYPE))
                    gate_tiles_set.update(building_footprint(tuple(gate["tile"]), gtype))
            base_walls = (
                frozenset(tuple(p) for p in wall_tiles)
                if wall_tiles is not None
                else frozenset(eligible_walls)
            )
            anchors = (
                frozenset(tuple(p) for p in stair_anchors)
                if stair_anchors is not None
                else frozenset()
            )
            reachable_set = connected_climbable_walls(
                base_walls,
                gate_tiles_set,
                anchors,
                frozenset(tuple(p) for p in crenellated),
            )
            eligible_walls = [p for p in eligible_walls if p in reachable_set]
        if eligible_walls:
            sorted_walls = sorted(eligible_walls, key=lambda p: (chessboard(p, threat_origin), p))
            per_spot = max(1, math.ceil(len(free_ranged) / len(sorted_walls)))
            for spot in sorted_walls:
                if not free_ranged:
                    break
                chunk = free_ranged[:per_spot]
                free_ranged = free_ranged[per_spot:]
                orders.append(
                    GarrisonOrder(
                        unit_ids=tuple(chunk),
                        destination=tuple(spot),
                        role="wall_garrison",
                        building_id=None,
                        stance=facts.USE_STAND_GROUND,
                    )
                )

    # 4. Keep Roof fallback
    if free_ranged:
        orders.append(
            GarrisonOrder(
                unit_ids=tuple(free_ranged),
                destination=tuple(keep_tile),
                role="keep_garrison",
                building_id=None,
                stance=facts.USE_STAND_GROUND,
            )
        )

    return orders


# ---------------------------------------------------------------------------
# 4. Lord-HP-Scaled `lordschutz` Threshold Helper
# ---------------------------------------------------------------------------


@dataclasses.dataclass(frozen=True)
class LordSafetyDecision:
    """Dynamic Lord-HP-scaled engagement safety gate for `lordschutz.LORD_MAY`."""

    allowed: bool
    projected_hp_ratio: float
    required_hp_ratio: float
    reason: str


def lord_safety_threshold(
    current_hp: int,
    max_hp: int,
    active_enemies: int = 1,
    under_ranged_fire: bool = False,
) -> float:
    """Compute required post-fight Lord HP ratio scaled by current health and match danger.

    - Healthy lord in 1v1: baseline 0.50 (Daniel's `LORD_KEEPS = 0.5`).
    - Wounded lord (< 75% HP): progressively stricter reserve up to 0.85 so a chipped lord
      never gambles into lethal burst.
    - Multiple active opponents (2v2 / 4-corner FFA) or ranged crossfire: adds explicit margin.
    """
    if max_hp <= 0 or current_hp <= 0:
        return 1.0
    hp_ratio = max(0.0, min(1.0, current_hp / max_hp))
    wound_penalty = max(0.0, 0.75 - hp_ratio) * 0.45
    multi_enemy_margin = max(0, active_enemies - 1) * 0.05
    ranged_margin = 0.10 if under_ranged_fire else 0.0
    return min(
        MAX_LORD_SAFETY_RATIO,
        BASE_LORD_SAFETY_RATIO + wound_penalty + multi_enemy_margin + ranged_margin,
    )


def lord_may_engage(
    current_hp: int,
    max_hp: int,
    expected_damage: float,
    worst_case_mult: float = 1.5,
    active_enemies: int = 1,
    under_ranged_fire: bool = False,
) -> LordSafetyDecision:
    """Decide whether our Lord may safely engage (`lordschutz.LORD_MAY`)."""
    if max_hp <= 0 or current_hp <= 0:
        return LordSafetyDecision(False, 0.0, 1.0, "lord_dead_or_invalid")
    hp_ratio = current_hp / max_hp
    required = lord_safety_threshold(current_hp, max_hp, active_enemies, under_ranged_fire)
    if hp_ratio < CRITICAL_LORD_HP_RATIO:
        return LordSafetyDecision(False, hp_ratio, required, "lord_hp_critical")
    worst_damage = max(0.0, expected_damage) * max(1.0, worst_case_mult)
    projected = max(0.0, (current_hp - worst_damage) / max_hp)
    if projected < required:
        return LordSafetyDecision(False, projected, required, "projected_hp_below_threshold")
    return LordSafetyDecision(True, projected, required, "safe_to_engage")


# ---------------------------------------------------------------------------
# 5. OpenSHC Elevation Advantage Evaluator
# ---------------------------------------------------------------------------


DEFAULT_SCATTER_RESIDUAL_HIT = 0.15


@dataclasses.dataclass(frozen=True)
class ElevationReport:
    """OpenSHC ranged trade evaluation distinguishing terrain height vs total elevation.

    Per `prepareProjectileTarget.cpp:25,67,94,122-149`:
    - Scatter compares shooter `terrainOrClimbHeight` ONLY against target total elevation
      (`target.terrainOrClimbHeight + target.buildingHeight`).
    - Damage scaling (`processEntityDamageToUnit.cpp:328-337`, `shootProjectile.cpp`) uses
      total launch elevation (`terrainOrClimbHeight + buildingHeight`) vs target total elevation.
    - Scattered shots perturb `(shootTargetMicroX/Y)` (2/8) or `shootTargetZ` (6/8) rather than
      deleting the projectile; `defender_unscattered_rate`/`attacker_unscattered_rate` report exact
      unperturbed probabilities while `defender_hit_rate`/`attacker_hit_rate` include honest
      residual hit probability (`scatter_residual_hit`) for perturbed shots.
    """

    defender_height: int
    attacker_height: int
    defender_scatter: float
    attacker_scatter: float
    defender_hit_rate: float
    attacker_hit_rate: float
    defender_damage_mult: float
    attacker_damage_mult: float
    exchange_multiplier: float
    defender_terrain_height: int = 0
    defender_building_height: int = 0
    attacker_terrain_height: int = 0
    attacker_building_height: int = 0
    defender_unscattered_rate: float = 1.0
    attacker_unscattered_rate: float = 1.0
    scatter_residual_hit: float = DEFAULT_SCATTER_RESIDUAL_HIT


def projectile_scatter_chance(
    shooter_terrain_height: int,
    target_total_height: int,
    shooter_unit: int = facts.ARCHER,
) -> float:
    """Exact OpenSHC scatter probability (`prepareProjectileTarget.cpp:25,67-120`).

    NOTE: `prepareProjectileTarget.cpp` compares ONLY `shooter.terrainOrClimbHeight`
    (`shooter_terrain_height`) against `target.terrainOrClimbHeight + target.buildingHeight`
    (`target_total_height`), NOT `shooter.terrainOrClimbHeight + shooter.buildingHeight`!
    - Downhill (`shooter_terrain_height > target_total_height`): 0.0 for archers/crossbowmen/slingers;
      small base scatter for siege engines (`20/300` catapult/ballista, `50/300` trebuchet).
    - Level/Uphill (`shooter_terrain_height <= target_total_height`):
      `delta = target_total_height - shooter_terrain_height`;
      if `delta > 75`, `delta += delta // 2`; plus siege offset; capped at `280/300` (`93.3%`).
    """
    if shooter_terrain_height > target_total_height:
        scatter = DOWNHILL_SIEGE_SCATTER.get(shooter_unit, 0)
        return scatter / SCATTER_DENOMINATOR

    scatter = target_total_height - shooter_terrain_height
    if scatter > UPHILL_STEEP_SCATTER_DELTA:
        scatter += scatter // 2

    if shooter_unit == facts.FIRE_BALLISTA:
        scatter = 0
    else:
        scatter += UPHILL_SIEGE_SCATTER_BONUS.get(shooter_unit, 0)

    if scatter <= 0:
        return 0.0
    if scatter > UPHILL_SCATTER_CAP:
        scatter = UPHILL_SCATTER_CAP
    return scatter / SCATTER_DENOMINATOR


def effective_scatter_hit_rate(
    scatter_chance: float,
    scatter_residual_hit: float = DEFAULT_SCATTER_RESIDUAL_HIT,
) -> float:
    """Estimate effective hit rate accounting honestly for perturbed scattered projectiles.

    In `prepareProjectileTarget.cpp:122-149`, triggering scatter (`rng % 300 < scatter`) does NOT
    discard the shot — it perturbs `(microX, microY)` (2/8) or `targetZ` (6/8) by an offset scaled
    by `scatter`. Small perturbations and dense targets still connect, so effective hit rate is
    `(1 - scatter) + scatter * residual` rather than naively assuming 100% of scattered shots miss.
    """
    p = max(0.0, min(1.0, float(scatter_chance)))
    residual = max(0.0, min(1.0, float(scatter_residual_hit)))
    return max(1e-6, (1.0 - p) + p * residual)


def elevation_damage_multiplier(
    shooter_total_height: int,
    target_total_height: int,
    shooter_unit: int = facts.ARCHER,
    target_is_oil_engineer: bool = False,
) -> float:
    """Exact OpenSHC elevation damage scaling (`processEntityDamageToUnit.cpp:328-337`).

    When shooting uphill by more than 30 height units (`startingHeight < targetZ - 30`):
    - vs oil-carrying engineer: 1/20
    - ballista bolt (`UT_S_BALLISTA` / `UT_S_FBALLISTA`): 1/2
    - standard arrows/bolts/stones: 1/3
    """
    if shooter_total_height < target_total_height - UPHILL_DAMAGE_HEIGHT_DELTA:
        if target_is_oil_engineer:
            return 1.0 / 20.0
        if shooter_unit in (facts.BALLISTA, facts.FIRE_BALLISTA):
            return 1.0 / 2.0
        return 1.0 / 3.0
    return 1.0


def evaluate_elevation_advantage(
    defender_height: int,
    attacker_height: int,
    defender_unit: int = facts.ARCHER,
    attacker_unit: int = facts.ARCHER,
    defender_building_height: int = 0,
    attacker_building_height: int = 0,
    scatter_residual_hit: float = DEFAULT_SCATTER_RESIDUAL_HIT,
) -> ElevationReport:
    """Compute net ranged exchange multiplier distinguishing terrain height vs total elevation.

    `defender_height` / `attacker_height` are each unit's `terrainOrClimbHeight` (e.g. `98` on a
    high wall where terrain height includes the wall, or `8` on a tower where `recomputeUnitStandingHeight`
    stores ground height in `terrainOrClimbHeight` and `192` in `defender_building_height`).
    """
    def_total = int(defender_height) + int(defender_building_height)
    atk_total = int(attacker_height) + int(attacker_building_height)
    def_scatter = projectile_scatter_chance(int(defender_height), atk_total, defender_unit)
    atk_scatter = projectile_scatter_chance(int(attacker_height), def_total, attacker_unit)
    def_unscattered = max(0.0, 1.0 - def_scatter)
    atk_unscattered = max(0.0, 1.0 - atk_scatter)
    def_hit = effective_scatter_hit_rate(def_scatter, scatter_residual_hit)
    atk_hit = effective_scatter_hit_rate(atk_scatter, scatter_residual_hit)
    def_dmg = elevation_damage_multiplier(def_total, atk_total, defender_unit)
    atk_dmg = elevation_damage_multiplier(atk_total, def_total, attacker_unit)
    exchange = (def_hit * def_dmg) / (atk_hit * atk_dmg)
    return ElevationReport(
        defender_height=def_total,
        attacker_height=atk_total,
        defender_scatter=def_scatter,
        attacker_scatter=atk_scatter,
        defender_hit_rate=def_hit,
        attacker_hit_rate=atk_hit,
        defender_damage_mult=def_dmg,
        attacker_damage_mult=atk_dmg,
        exchange_multiplier=exchange,
        defender_terrain_height=int(defender_height),
        defender_building_height=int(defender_building_height),
        attacker_terrain_height=int(attacker_height),
        attacker_building_height=int(attacker_building_height),
        defender_unscattered_rate=def_unscattered,
        attacker_unscattered_rate=atk_unscattered,
        scatter_residual_hit=float(scatter_residual_hit),
    )


if __name__ in sys.modules:
    sys.modules.setdefault("samurai_fortress", sys.modules[__name__])
