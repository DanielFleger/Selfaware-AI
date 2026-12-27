"""Open ground for the tests of her assassins: the ways and the lines of sight of ai/brain/cover.py over a meadow with nothing on
it but the houses of a picture. The real map comes from the game (ai/brain/roads.py)."""

import importlib.util
import pathlib

BRAIN = pathlib.Path(__file__).resolve().parents[1] / "ai" / "brain"


def load(name):
    spec = importlib.util.spec_from_file_location("samurai_" + name, BRAIN / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


cover = load("cover")
ways = cover.ways


class Ground:
    """A meadow between two corners. It is read at the first look, which takes half a second: one does for all tests. `walls`: tiles
    that bear a high wall, `moats`: tiles of a moat."""

    def __init__(self, low, high, walls=(), moats=()):
        self.low, self.high, self.lines = low, high, None
        self.walls, self.moats = set(walls), set(moats)

    def _read(self):
        (left, top), (right, bottom) = self.low, self.high

        def word(x, y):
            if (x, y) in self.moats:
                return f"0:0:1:{ways.MOAT:x}:0:0"
            steps, wall = 0, (x, y) in self.walls
            for d, (dx, dy) in enumerate(ways.STEPS):
                there = x + dx, y + dy
                inside = left <= there[0] <= right and top <= there[1] <= bottom
                if inside and there not in self.moats and (there in self.walls) == wall:
                    steps |= 1 << d
            return f"{steps:x}:0:1:100:98:0" if wall else f"{steps:x}:0:1:8000:8:0"

        rows = [
            " ".join(word(x, y) for x in range(left, right + 1)) for y in range(top, bottom + 1)
        ]
        road = ways.Ways()
        road.read("\n".join([f"tick 1 x0={left} y0={top} x1={right} y1={bottom}", *rows]) + "\n")
        self.lines = cover.Lines(road)

    def scene(self, s):
        """What a picture's "scene" gives: the houses of this picture stand on the meadow and no others, and nobody has looked at
        it before."""
        if self.lines is None:
            self._read()
        lines, houses = self.lines, (s.get("houses") or {}).values()
        rows = [[house.number, house.owner, house.kind, *house.corner] for house in houses]
        before = {number: cells for number, (_, cells) in lines.map.stands.items()}
        columns = ["number", "owner", "type", "x", "y"]
        new, gone = lines.map.build({"columns": columns, "rows": rows})
        lines.laid(
            [cell for number in gone for cell in before[number]]
            + [cell for number in new for cell in lines.map.stands[number][1]]
        )
        lines.views.clear()
        lines.old.clear()
        keeps = [s["keeps"][place] for place in s["enemies"] if place in s["keeps"]]
        around = [*s["positions"].values(), *keeps]
        lords = list(s["lord_tiles"].values())
        return cover.Scene(lines, s["hostile"], s["hostile_kinds"], lords, around)

    def looks(self, s):
        """The function a picture carries: it looks once and gives the same scene again."""
        made = []

        def scene():
            if not made:
                made.append(self.scene(s))
            return made[0]

        return scene
