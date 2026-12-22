"""SamurAI's hands: commands for her place through the bridge in the game, and readers for what the bridge answers.

Every command goes into the game's own command queue, like a click, with her place as the sender (logik.lua "Absender je
Befehl", 19.10.2026). A queued command is not an effect: on 22.12.2026 a build on a place that was not free came back as
"abgesetzt=true" and built nothing. So every build is confirmed at the eye - the count of that building for her place has
to rise (see confirmed()).

The functions that read the bridge's lines are plain text work and are tested without the game (tests/test_hands.py).
"""

import re

# The built-in computer player of a place is switched off by three writes, human entry first - the other order ended the
# match after three ticks (runtime/live/erstes_spiel.py uebernehmen_start; written in vanilla on 22.12.2026, probe 1).
HUMAN_ENTRY = 0x0191DE10  # source: erstes_spiel.py uebernehmen_start, one int per place
PLAYER_DATA = 0x0115BDF8  # source: erstes_spiel.py uebernehmen_start, start of the players' data
PLAYER_STEP = 0x39F4  # source: erstes_spiel.py uebernehmen_start, size of one player's data
AI_TYPE = 0x2300  # source: erstes_spiel.py uebernehmen_start, PlayerData.aiType
CURRENT_AI = (
    0x0191DE7C  # source: erstes_spiel.py uebernehmen_start, currentAIArray, one int per place
)

BRIDGE_RADIUS = 15  # source: logik.lua platzsuche, "tonumber(p.r) or 15" - the radius of a place search without r
MAP_TILES = (
    400  # source: logik.lua rohstoffkarte, default x1/y1 399 - the largest map is 400 tiles wide
)
WIDEN = 2  # source: own choice SAI 23.12.2026, not measured - each wider place search doubles the radius

PAIR = re.compile(r"\((\d+),(\d+)\)")
BUILDING = re.compile(r"GEBAEUDE (\d+): Typ (\d+), Spieler (\d+), Ort \((-?\d+),(-?\d+)\)")
LORD = re.compile(r"LORD \d+: Spieler (\d+) bei \((\d+),(\d+)\)")
COST = re.compile(r"KOSTEN Typ (\d+): Holz (\d+)->(\d+)")


def take_over_commands(slot):
    """The three writes that switch the built-in computer player of this place off."""
    return [
        {"poke": HUMAN_ENTRY + slot * 4, "wert": 1},
        {"poke": PLAYER_DATA + slot * PLAYER_STEP + AI_TYPE, "wert": 0},
        {"poke": CURRENT_AI + slot * 4, "wert": 0},
    ]


def free_places(lines):
    """The places a place search calls free, nearest first. Only the pairs after "geprueft:" - the pair before it is the
    centre of the search, which is no free place."""
    places = []
    for line in lines:
        if "PLATZSUCHE" in line and "geprueft:" in line:
            places += [(int(x), int(y)) for x, y in PAIR.findall(line.split("geprueft:", 1)[1])]
    return places


def lords(lines):
    """{place: (x, y)} of every lord the bridge lists."""
    return {
        int(m.group(1)): (int(m.group(2)), int(m.group(3))) for m in map(LORD.search, lines) if m
    }


def buildings(lines):
    """[(number, x, y)] of every building the bridge lists (answer to "gebaeude")."""
    found = [BUILDING.search(line) for line in lines]
    return [(int(m.group(1)), int(m.group(4)), int(m.group(5))) for m in found if m]


def wood_cost(lines):
    """Wood a building costs, as the game's own table says it, or None if the bridge did not answer with a cost."""
    for line in lines:
        m = COST.search(line)
        if m:
            return int(m.group(2))
    return None


def trees(text):
    """(x, y) of every tree in the bridge's tree list (abzug/baeume.txt: nr art zustand x y ...)."""
    found = []
    for line in text.splitlines()[1:]:
        parts = line.split()
        if len(parts) >= 5 and parts[3].isdigit() and parts[4].isdigit():
            found.append((int(parts[3]), int(parts[4])))
    return found


def nearest(points, origin):
    """The point nearest to origin (chessboard distance, as the game's place search counts), or None."""
    if not points:
        return None
    return min(points, key=lambda p: max(abs(p[0] - origin[0]), abs(p[1] - origin[1])))


def count(view, slot, building_type):
    """How many buildings of this type the eye shows for this place."""
    return view["buildings"].get("%d:%d" % (slot, building_type), 0)


def confirmed(before, after, slot, building_type):
    """True when the eye shows more buildings of this type for this place than before the command."""
    return count(after, slot, building_type) > count(before, slot, building_type)


class Hands:
    """Commands for one place. `send` takes a list of bridge commands and returns the bridge's lines."""

    def __init__(self, send, slot):
        self.send = send
        self.slot = slot

    def take_over(self):
        return [line for command in take_over_commands(self.slot) for line in self.send([command])]

    def lord(self):
        return lords(self.send([{"lords": True}])).get(self.slot)

    def cost(self, building_type):
        return wood_cost(self.send([{"kosten": {"typ": building_type}}]))

    def where(self, building_type):
        """[(number, x, y)] of her buildings of this type, from the game's building list."""
        return buildings(self.send([{"gebaeude": {"spieler": self.slot, "typ": building_type}}]))

    def places(self, building, around, radius=None):
        search = {"spieler": self.slot, "mapper": building["mapper"], "groesse": building["b"]}
        search.update({"x": around[0], "y": around[1]})
        if radius is not None:
            search["r"] = radius
        return free_places(self.send([{"platzsuche": search}]))

    def place(self, building, around, skip=()):
        """The nearest place the game calls free and that is not in skip, or None. Looks in the bridge's own radius first
        and widens the search until it covers the whole map."""
        radius = BRIDGE_RADIUS
        while True:
            free = [p for p in self.places(building, around, radius) if p not in skip]
            if free:
                return free[0]
            if radius >= MAP_TILES:
                return None
            radius *= WIDEN

    def build(self, building, place):
        order = {
            "mapper": building["mapper"],
            "x": place[0],
            "y": place[1],
            "groesse": building["b"],
        }
        order["richtung"] = 0
        return self.send([{"player": self.slot, "baue": order}])

    def tree_list(self, read_file):
        """All trees of the map. The bridge writes them into its folder abzug; read_file returns that file's text."""
        self.send([{"rohstoffkarte": {"x0": 0, "y0": 0, "x1": 0, "y1": 0}}])
        return trees(read_file("baeume.txt"))
