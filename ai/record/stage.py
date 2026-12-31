"""The ground of a recorded match as it was at a tick, read by her own code: the map of ways, the houses, the flames, and what every enemy
who stood there then could do to a man on any tile (ai/brain/roads.py, ai/brain/cover.py).

It is laid out of the track (track.py) and as all-knowing as that: for looking back on a match (fates.py), never for her play."""

import bisect
import importlib.util
import os

HERE = os.path.dirname(os.path.abspath(__file__))


def _load(folder, name):
    path = os.path.join(HERE, "..", folder, name + ".py")
    spec = importlib.util.spec_from_file_location("samurai_" + name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


roads, units, track = _load("brain", "roads"), _load("brain", "units"), _load("record", "track")
ways = roads.ways
LORD = 55  # source: shc-lexicon units.json, UT_LORD
COLUMNS = [
    "number",
    "owner",
    "type",
    "x",
    "y",
    "fire",
]  # source: ai/record/tables.py, what ways.build reads of the list of buildings


def cells_of(kind, corner, ground):
    """The tiles that bear the number of a building: its site, and of a farm the rows of hops and the fence, too."""
    tiles = [ways.tile_of(cell) for cell in ways._site(corner, ways.SIDE.get(kind, 1)).values()]
    if kind in ways.FARMS and kind != ways.ORCHARD:
        far, what, _ = ways.FARMS[kind]
        land = map(ways.tile_of, ways._site(corner, far).values())
        tiles += [
            tile for tile in land if tile not in tiles and ground.get(tile, (0, 0, 0))[1] & what
        ]
    return tiles


class Stage:
    """`told`: the track. `team`: the places on her side - of all others everybody is an enemy."""

    def __init__(self, told, team):
        self.told, self.team = told, set(team)
        self.roads, self.read_at = None, None
        # when a tile changed after it had been written down first
        self.changed = sorted(
            (row[0], number) for number, rows in told.land.items() for row in rows[1:]
        )

    def text(self, tick, low, high):
        """What the bridge would have written of the map between two corners at that tick (Ways.read)."""
        ground, stands = self.told.ground(tick), {}
        for house in self.told.houses:
            if house.there(tick):
                for tile in cells_of(house.kind, house.tile, ground):
                    stands[tile] = house.number, house.kind
        lines = ["tick %d x0=%d y0=%d x1=%d y1=%d" % (tick, *low, *high)]
        for y in range(low[1], high[1] + 1):
            row = []
            for x in range(low[0], high[0] + 1):
                steps, what, tall = ground.get((x, y), (0, ways.BORDER, 0))
                number, kind = stands.get((x, y), (0, 0))
                row.append("%x:%d:0:%x:%d:%d" % (steps, number, what, tall, kind))
            lines.append(" ".join(row))
        return "\n".join(lines) + "\n"

    def lay(self, tick):
        """Her map of ways as it was at the end of this tick; None when the eye had not written the ground down."""
        if not self.told.land:
            return None

        def ask(low, high):
            return self.text(tick, low, high)

        houses = [house for house in self.told.houses if house.there(tick)]
        rows = [[h.number, h.owner, h.kind, *h.tile, int(h.on_fire(tick))] for h in houses]
        flames = "x y\n" + "".join("%d %d\n" % tile for tile in sorted(self.told.at(tick).fires))
        if self.roads is None or tick < self.read_at:
            self.roads, self.read_at = roads.Roads(), None
        self.roads.look(tick, {"columns": COLUMNS, "rows": rows}, (), ask, flames)
        if self.read_at is not None:
            begin, end = (
                bisect.bisect_right(self.changed, (at, ways.SIZE**2)) for at in (self.read_at, tick)
            )
            tiles = [track.tile_of(number) for _, number in self.changed[begin:end]]
            if tiles:
                self.roads.again(
                    [(min(row) - 1, max(row) + 1) for row in zip(*tiles, strict=True)], ask
                )
        self.read_at = tick
        return self.roads

    def scene(self, tick, around):
        """cover.Scene at this tick with every enemy where he stood then; `around`: the tiles it is about. None without the ground."""
        laid = self.lay(tick)
        if laid is None:
            return None
        hostile, kinds, lords = {}, {}, []
        for number, (_, owner, kind, tile, health, _) in self.told.at(tick).units.items():
            if owner in self.team or not owner or health <= 0:
                continue
            if kind == LORD:
                lords.append(tile)
            elif kind in units.UNITS:
                hostile[number], kinds[number] = tile, kind
        return laid.scene(hostile, kinds, lords, list(around), None, self.team)
