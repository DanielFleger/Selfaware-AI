"""SamurAI's hands: commands for her place through the bridge in the game, and readers for what the bridge answers.

Every command goes into the game's own command queue, like a click, with her place as the sender (logik.lua "Absender je
Befehl", 19.10.2026). A queued command is not an effect: on 22.12.2026 a build on a place that was not free came back as
"abgesetzt=true" and built nothing. So every build is confirmed at the eye - the count of that building for her place has
to rise (see confirmed()).

Two things the bridge can do wrong are told apart from an empty answer, because acting on them would be a mistake:
- no answer at all (the channel gives up after its own cap): NoAnswer. Nothing is concluded from it.
- a build that went into the queue without her place as its sender: NotStamped. It may act for the human, so the caller
  has to stop.

The functions that read the bridge's lines are plain text work and are tested without the game (tests/test_hands.py).
"""

import re

# The built-in computer player of a place is switched off by ONE write, its human entry. The game runs a computer player
# where the entry is -1 and a computer player is named (isAIPlayer, game code 0x004010B0), and it counts a place as
# taking part where the entry is not -1 OR a computer player is named (checkSkirmishGameDefeat, 0x00486600). Measured in
# vanilla on 24.12.2026 (DD-Berichte/SAI/belege/2026-12-24_bau-mitschreiben/SAI_2026-12-24_probe_ein-eintrag.txt): with
# the entry alone the Rat built nothing for 1480 ticks; a save of that state loaded, also as the first load of a game run.
# Until that day she wrote three fields (entry 1, PlayerData.aiType 0, currentAI 0, as the older controller did). The
# place then had no computer player any more, a load took the entry away, and the game ended the match within 9 ticks.
HUMAN_ENTRY = 0x0191DE10  # source: Ghidra export symbols.json DAT_CurrentPlayerFullIDArray, one int per place
COMPUTER_PLAYERS = range(1, 17)  # source: the lobby's computer players, 1 (the Rat, read 24.12.2026) to 16 (the Abbot)
COMMANDS = (  # every command word her hands send; her starter looks for them in a game's bridge before she plays there
    "poke",
    "gebaeude",
    "kosten",
    "rohstoffkarte",
    "platzsuche",
    "baue",
    "lagebild",
)
EYE_HOOK = "eyeTick"  # source: ai/eye/install.py - the name of the piece it puts into a bridge so that the eye is loaded

BRIDGE_RADIUS = 15  # source: logik.lua platzsuche, "tonumber(p.r) or 15" - the radius of a place search without r
MAP_TILES = (
    400  # source: logik.lua rohstoffkarte, default x1/y1 399 - the largest map is 400 tiles wide
)
WIDEN = 2  # source: own choice SAI 23.12.2026, not measured - each wider place search doubles the radius

PAIR = re.compile(r"\((\d+),(\d+)\)")
BUILDING = re.compile(r"GEBAEUDE (\d+): Typ (\d+), Spieler (\d+), Ort \((-?\d+),(-?\d+)\)")
COST = re.compile(r"KOSTEN Typ (\d+): Holz (\d+)->(\d+)")


class NoAnswer(Exception):
    """The bridge did not answer a command. `wide` is True for a place search beyond the bridge's own radius."""

    wide = False


class NotStamped(Exception):
    """A build went into the game's queue without her place as its sender."""


def take_over_commands(slot):
    """The one write that makes a computer place hers: its human entry."""
    return [{"poke": HUMAN_ENTRY + slot * 4, "wert": 1}]


def give_back_commands(slot):
    """The one write that gives a computer place back to its built-in computer player: its human entry gone again."""
    return [{"poke": HUMAN_ENTRY + slot * 4, "wert": -1}]


def seat(player):
    """How a place reads for the game, from the eye's view of it:
      "human"     a human sits there (entry 1, no computer player) - she can act for it without writing anything
      "held"      a computer place whose entry is 1: its built-in computer player is silent, she holds it
      "computer"  a computer place whose entry is -1: its built-in computer player plays
      None        anything else, and nothing is written there. A place with entry -1 and no computer player does not
                  take part for the game (a save of her older three-write take-over reads so after a load); other
                  entries are network players.
    A computer place is one whose two other fields agree: a computer player from 1 to 16, and the place's AI type one
    above it (measured 24.12.2026: the Rat reads 1 and 2). Where the eye's addresses do not fit a game, these fields do
    not come together, and she takes no place there.
    """
    entry, current, kind = (player.get(name) for name in ("human_entry", "current_ai", "ai_type"))
    if current == 0 and kind == 0:
        return "human" if entry == 1 else None
    if current in COMPUTER_PLAYERS and kind == current + 1:
        return {1: "held", -1: "computer"}.get(entry)
    return None


def unknown_commands(bridge):
    """The command words of COMMANDS that a game's bridge does not know, from the text of its logik.lua."""
    return [word for word in COMMANDS if "cmd.%s ~= nil" % word not in bridge]


def loads_eye(bridge):
    """True when a game's bridge loads the eye (ai/eye/install.py has put its piece into that logik.lua)."""
    return EYE_HOOK in bridge


def free_places(lines):
    """The places a place search calls free, nearest first. Only the pairs after "geprueft:" - the pair before it is the
    centre of the search, which is no free place."""
    places = []
    for line in lines:
        if "PLATZSUCHE" in line and "geprueft:" in line:
            places += [(int(x), int(y)) for x, y in PAIR.findall(line.split("geprueft:", 1)[1])]
    return places


def buildings(lines):
    """[(number, owner, x, y)] of every building the bridge lists (answer to "gebaeude")."""
    found = [BUILDING.search(line) for line in lines]
    return [
        (int(m.group(1)), int(m.group(3)), int(m.group(4)), int(m.group(5))) for m in found if m
    ]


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


def distance(a, b):
    """Chessboard distance, as the game's place search counts its rings."""
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


def nearest(points, origin):
    """The point nearest to origin, or None."""
    if not points:
        return None
    return min(points, key=lambda p: distance(p, origin))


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

    def ask(self, command, word):
        """Send one command and return the answer; NoAnswer when no line of the answer holds `word`."""
        lines = self.send([command])
        if not any(word in line for line in lines):
            raise NoAnswer(word)
        return lines

    def take_over(self):
        """The write that makes the place hers, answered by the bridge, or NoAnswer."""
        for command in take_over_commands(self.slot):
            self.ask(command, "POKE 0x%08X" % command["poke"])

    def give_back(self):
        """The write that hands the place back to its built-in computer player, answered by the bridge, or NoAnswer."""
        for command in give_back_commands(self.slot):
            self.ask(command, "POKE 0x%08X" % command["poke"])

    def cost(self, building_type):
        return wood_cost(self.ask({"kosten": {"typ": building_type}}, "KOSTEN"))

    def where(self, building_type, everyone=False):
        """[(number, owner, x, y)] of the buildings of this type: hers, or everyone's."""
        query = {"typ": building_type}
        if not everyone:
            query["spieler"] = self.slot
        return buildings(self.ask({"gebaeude": query}, "GEBAEUDE:"))

    def places(self, building, around, radius, most):
        """Up to `most` free places around a point, nearest first."""
        search = {"spieler": self.slot, "mapper": building["mapper"], "groesse": building["b"]}
        search.update({"x": around[0], "y": around[1], "r": radius, "max": most})
        return free_places(self.ask({"platzsuche": search}, "PLATZSUCHE"))

    def place(self, building, around, skip=(), reach=MAP_TILES):
        """The nearest place the game calls free and that is not in skip, or None when there is none within `reach`.
        Looks in the bridge's own radius first and widens the search step by step. The bridge stops at the number of
        places asked for, so one more than the skipped ones is asked for - else the same nearest ones come back."""
        radius = min(BRIDGE_RADIUS, reach)
        while True:
            try:
                free = self.places(building, around, radius, len(skip) + 1)
            except NoAnswer as error:
                error.wide = radius > BRIDGE_RADIUS
                raise
            free = [p for p in free if p not in skip]
            if free:
                return free[0]
            if radius >= reach:
                return None
            radius = min(radius * WIDEN, reach)

    def build(self, building, place):
        """Queue the build. True when the game took it; NotStamped when it went in without her place as the sender."""
        order = {
            "mapper": building["mapper"],
            "x": place[0],
            "y": place[1],
            "groesse": building["b"],
        }
        order["richtung"] = 0
        text = " ".join(self.ask({"player": self.slot, "baue": order}, "BAUE"))
        if "nicht gestempelt" in text:
            raise NotStamped(text)
        return "abgesetzt=true" in text

    def everything(self, read_file, around=None):
        """Every unit and every building of the map, as the texts of the bridge's two tables (abzug/lagebild.txt and
        abzug/gebaeude.txt). `around` is the tile from which the bridge reckons what her units can walk to.
        An all-knowing look: it is for the record of a match, never for what she decides."""
        look = {"lagebild": True, "fuer": self.slot}
        if around is not None:
            look["von"] = list(around)
        self.ask(look, "LAGEBILD")
        return read_file("lagebild.txt"), read_file("gebaeude.txt")

    def tree_list(self, read_file):
        """All trees of the map. The bridge writes them into its folder abzug; read_file returns that file's text."""
        self.ask({"rohstoffkarte": {"x0": 0, "y0": 0, "x1": 0, "y1": 0}}, "ROHSTOFFKARTE")
        return trees(read_file("baeume.txt"))
