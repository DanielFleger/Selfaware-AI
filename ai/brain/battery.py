"""The ballistas on large towers in the middle of her castle: where the towers stand, and what of them is due.

Why: in the match against a Saladin of 01.01.2027 (40,000 gold each) seven of his mounted archers stood 25 tiles beside her keep for
1,200 ticks and shot 42 of her people, while she had 35,000 gold lying idle. Hand to hand nobody catches them, and her archers
around the keep did not reach them (DD-Berichte/SAI/belege/2026-12-31_augen/saladin3_samurai.txt).

What the game does, READ in its code (OpenSHC) and TRIED in vanilla on 01.01.2027 (turmversuch_besatzung.txt there):
  - an engine goes onto a square or a round tower of one's own, one on each, for 50 gold: game command 42 with the middle of the
    tile two to the right and two below the tower's corner, its height, and the kind of the engine (ClickPlaceSiegeTent 0x004827E0);
  - it does nothing until two engineers have come up to it: they need a wall and stairs at the tower like everybody else, and the order
    to man it. They come from the engineers' guild;
  - manned it looks for its targets itself, whatever comes within 85 tiles (UpdateBallista 0x0056ECD0: CEDI_SIEGE_ENGINE_ATTACK,
    ARIT_BALLISTA)."""

import importlib.util
import os


def _load(name):
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), name + ".py")
    spec = importlib.util.spec_from_file_location("samurai_" + name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


bastion = _load("bastion")
ring, ways, cell, tile_of = bastion.ring, bastion.ways, bastion.cell, bastion.tile_of

KIND = bastion.SQUARE
BALLISTA, MANGONEL, CREW = 61, 41, 2  # source: OpenSHC, UnitType.hpp UT_S_BALLISTA/UT_S_MANGONEL; BuildingsConstants.hpp SECR_BALLISTA
ENGINE_GOLD = 50  # source: shc-lexicon recruit_tables.json, section "tower"; the same in the game on 01.01.2027 (KOSTEN Typ 87)
ON_TOWER = 2  # source: MenuItemActionHandler_InGameMenu_TriggerPlaceBuildingCommand.cpp - the engine stands at the corner plus (2, 2)
CREW_AT = 0x3B4  # source: OpenSHC, Unit.hpp - how many men are in an engine, two bytes of its record
ENGINEER_GOLD = 30  # source: shc-lexicon recruit_tables.json, "engineers_guild"
GUILD, GUILD_PRICE = "BT_ENGINEERSGUILD", {"wood": 10, "gold": 100}  # source: the game, KOSTEN Typ 24 on 01.01.2027
COMES = 800  # source: own choice SAI 01.01.2027 - a game month; after that she no longer counts on one she has raised. In match
# 20270101T013439Z they came 400 and more ticks after the order, and asked for every 200 ticks she raised 8 for 4 places
NUMBER = 2  # source: own choice SAI 01.01.2027, not measured - one shoots while the other one loads
AWAY = 30  # source: own choice SAI 01.01.2027, not measured - so far from her keep at most; from there 85 tiles cover her whole town


class Batteries:
    """Her towers with a ballista on them, in one place of hers. `all`: [Bastion], those that stand and the one she is at."""

    def __init__(self, me):
        self.me = me
        self.towers = bastion.Bastions(me, 0)
        self.crews = {}  # number of an engine -> the engineers she has sent to it

    @property
    def all(self):
        return self.towers.all

    def look(self, m, kinds=(KIND,)):
        """Takes over what stands, also from before her starter was closed."""
        known = {one.corner for one in self.all}
        for kind in kinds:
            self.towers.all += [one for one in bastion.standing(m, self.me, kind) if one.corner not in known]
            known = {one.corner for one in self.all}

    def site(self, m, kept, home, door, kind=KIND):
        """The Bastion for the next one: as near to her keep as there is room, None when there is none within AWAY. `kept`: tiles that are
        for something else, `door`: cells from where her engineers come."""
        land = ring.flood(ring.walk(m), [c for c in door if m.link[c]])
        kept = {cell(tile) for tile in kept if ways.on_map(tile)}
        x, y = home
        around = [(a, b) for a in range(x - AWAY, x + AWAY + 1) for b in range(y - AWAY, y + AWAY + 1)]
        cells = (cell(tile) for tile in around if ways.on_map(tile))
        free = {c for c in cells if c in land and not m.logic[c] & bastion.TAKEN and not m.number[c]} - kept
        corners = [tile_of(c) for c in free]
        corners.sort(key=lambda at: (ways.apart((at[0] + ON_TOWER, at[1] + ON_TOWER), home), at))
        for corner in corners:
            if corner in self.towers.bad or not ring.square(corner, bastion.SHAPES[kind].side) <= free:
                continue
            side = self.towers.side(m, corner, free, land, kind)
            if side is not None:
                return bastion.Bastion(corner, side, kind)
        return None

    def cells(self):
        """All the ground her batteries take."""
        return {c for one in self.all for c in one.cells()}

    def whole(self, m):
        """Those one can walk up to."""
        return [one for one in self.all if not one.parts(m) and one.open(m)]

    def engines(self, machines, engine_kinds=(BALLISTA,)):
        """{corner: number of the engine on it}. `machines`: {number: (kind, tile)} (situation)."""
        found = {}
        for one in self.all:
            top = one.tower()
            for nr, (kind, at) in machines.items():
                if kind in engine_kinds and cell(tuple(at)) in top:
                    found[one.corner] = nr
        return found

    def unmanned(self, engines, lacks, machines):
        """([(engine, [engineers])] to send up now, how many engineers are missing). `lacks`: {engine: how many men it lacks},
        `engines` and `machines` as in engines()."""
        men = sorted(nr for nr, (kind, _at) in machines.items() if kind == bastion.ENGINEER)
        self.crews = {
            nr: [man for man in crew if man in men]
            for nr, crew in self.crews.items()
            if nr in engines.values()
        }
        sent = {man for crew in self.crews.values() for man in crew}
        free, go, missing = [man for man in men if man not in sent], [], 0
        for nr in sorted(engines.values()):
            crew = self.crews.setdefault(nr, [])
            while len(crew) < CREW and free:
                crew.append(free.pop(0))
            missing += CREW - len(crew)
            if lacks.get(nr, CREW) > 0 and len(crew) == CREW:
                go.append((nr, list(crew)))
        return go, missing
