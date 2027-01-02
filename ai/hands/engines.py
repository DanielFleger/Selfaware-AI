"""SamurAI's hands for siege engines: raise engineers, set a siege tent, let them build, man the engine, aim it, bring it stones.

READ in the game's code (OpenSHC, base game), nothing of it tried in a match yet. How a human does it, and she the same way:

  1. Engineers come from the engineers' guild like recruits: gold and a peasant at the fire, no weapon (nonEuroRecruit 0x0052EC10).
  2. A siege tent is placed with the game's ordinary order to build, 3 by 3 tiles, for gold. It is refused with an enemy unit
     within 3 tiles or an enemy building within 2 (checkBuildingCanBePlacedHere 0x005037B0).
  3. Engineers go into the tent. The game takes only as many of them as the engine needs, who can walk there. At every update
     the tent gets on by as many steps as there are men in it (UpdateTrebutchetBuilding 0x0041F7C0): a full crew builds fastest.
  4. The engine stands on the tent's first tile. With exactly its full crew in the tent it is manned at once, with fewer they
     get out beside it and it needs the order to be manned. An engine with one man short does nothing. Engineers of ANOTHER
     player who stand beside an empty trebuchet in full number take it over (UpdateTrebuchet 0x00569410).
  5. It shoots only when told to, at a building, at a tile of a wall or at the ground. The distance counts as the crow flies from
     its tile to the middle of the building; farther off than its reach it does nothing. A shortest distance is nowhere in the
     code. A target higher than the engine makes the stones scatter more (prepareProjectileTarget 0x0053CBD0).
  6. A catapult and a trebuchet have 20 stones at first; 10 pieces of stone out of the stockpile are 20 more, from anywhere on
     the map (ActionAcquireAmmunitionOrPlanToBuyStone 0x00465F20). For a computer player the game does that on its own, for a
     human one it does not - and SamurAI's places count as human ones here.
  7. A trebuchet never moves again (giveTribeMoveInstruction 0x005263A0); every other engine does, with its full crew.

It decides nothing: whether an engine pays and where it stands is for her brain (ai/brain/emplacement.py reckons the places)."""

import typing

ENGINEER = 30  # source: OpenSHC, UnitType.hpp - UT_E_ENGINEER
ENGINEER_GOLD = 30  # source: shc-lexicon recruit_tables.json, "engineers_guild"
TENT_SIDE = 3  # source: OpenSHC, getBuildingSizeForCommandBuildingType - all of them
MORE_STONES = 86  # source: OpenSHC, GameCommandType.hpp - GCT_SELECTION_REPLENISH_AMMO, with the values [unit, 0]
STONE_PRICE = 10  # source: ActionAcquireAmmunitionOrPlanToBuyStone - pieces out of the stockpile
STONES = 20  # source: ActionAcquireAmmunitionOrPlanToBuyStone - shots for them
CREW = 0x3B4  # source: OpenSHC, Unit.hpp - how many men are in an engine, two bytes of its record
AMMUNITION = (
    0x362  # source: OpenSHC, Unit.hpp - stoneAmmunition, how many stones it has left, two bytes
)


class Engine(typing.NamedTuple):
    """One kind of siege engine: `mapper` names its tent in the order to build, `tent` is the tent's building type, `crew` the men it
    takes, `work` the steps until it stands - one an update for each man in the tent -, `gold` its price, `reach` in tiles, 0 for one
    that does not shoot, `moves` whether it can be sent somewhere else, `stones` whether its shots run out."""

    mapper: int
    tent: int
    crew: int
    work: int
    gold: int
    reach: int = 0
    moves: bool = True
    stones: bool = False


# Every engine that is built in the field, by the game's number for the unit. source: OpenSHC - MappersEnum.hpp and BuildingType.hpp,
# SiegeEngineCrew, SEBT_ in BuildingsConstants.hpp and ARIT_ in UnitsConstants.hpp; the gold: shc-lexicon recruit_tables.json (base game)
KINDS = {
    39: Engine(190, 80, 2, 320, 150, 75, stones=True),  # source: see above - catapult
    40: Engine(191, 81, 3, 640, 150, 85, moves=False, stones=True),  # source: see above - trebuchet
    58: Engine(192, 82, 4, 1280, 150),  # source: see above - siege tower
    59: Engine(193, 83, 4, 640, 150),  # source: see above - battering ram
    60: Engine(194, 84, 1, 120, 5),  # source: see above - portable shield
    77: Engine(358, 54, 2, 320, 150, 54),  # source: see above - fire ballista
}


class State(typing.NamedTuple):
    """How an engine stands: `crew` men in it, `lacks` so many, `stones` left (None when its shots never run out)."""

    crew: int
    lacks: int
    stones: int | None


def updates_to_build(kind, men=None):
    """So many updates of the tent these men need for an engine of this kind, all of its crew when nobody is named. Without the way."""
    engine = KINDS[kind]
    men = engine.crew if men is None else min(men, engine.crew)
    return engine.work // men + 1  # the tent stands until the steps are MORE than the work


def price(kind):
    """What an engine of this kind costs with men of its own: gold for the tent and for its engineers."""
    return KINDS[kind].gold + KINDS[kind].crew * ENGINEER_GOLD


class Battery:
    """The orders of one of her places for its engineers and engines. `hands`: that place's Hands."""

    def __init__(self, hands):
        self.hands = hands

    def recruit(self, number):
        """Queue engineers. How many orders the game took, which is not yet a man: her gold shows that (Hands.recruit)."""
        return self.hands.recruit(ENGINEER, number)

    def free_places(self, read_file, kind, around, reach):
        """Every tile of the square around a tile on which the game lets her set the tent for this engine, by its own check."""
        mapper = {"mapper": KINDS[kind].mapper}
        (left, top), rows = self.hands.free_ground(read_file, mapper, TENT_SIDE, around, reach)
        return [
            (left + dx, top + dy)
            for dy, row in enumerate(rows)
            for dx, sign in enumerate(row)
            if sign == "+"
        ]

    def set_tent(self, kind, place):
        """Queue the tent for an engine of this kind with its first tile here. True when the game took the order; only the list of
        buildings shows whether it stands (tents)."""
        return self.hands.build({"mapper": KINDS[kind].mapper, "b": TENT_SIDE}, place)

    def tents(self, kind):
        """[(number, x, y)] of her tents in which an engine of this kind is being built."""
        return [(nr, x, y) for nr, _, x, y in self.hands.where(KINDS[kind].tent)]

    def tell(self, orders):
        """Her orders [(units, what, aim)] as Hands.order takes them, here: engineers into a "tent" (its number) or to "man" an engine (its
        number); an engine whose crew is to "leave" it (its own number), and one that shoots at a "building" (its number), at this
        tile of a "wall" or at the "ground" there. What became of each (Told)."""
        return self.hands.order(orders)

    def bring_stones(self, engines):
        """Queue STONES more shots for each of these for STONE_PRICE pieces of stone. For each of them whether the game took it."""
        return [
            "abgesetzt=true"
            in self.hands.stamped(
                self.hands.ask(
                    {
                        "player": self.hands.slot,
                        "spielbefehl": {"nr": MORE_STONES, "werte": [number, 0]},
                    },
                    "SPIELBEFEHL",
                )
            )
            for number in engines
        ]

    def states(self, engines):
        """{number: State} of these engines, {number: kind}, straight from the game's list of units."""
        if not engines:
            return {}
        _, found = self.hands.look(sorted(engines), (CREW, AMMUNITION))
        return {
            nr: State(
                his[CREW],
                max(0, KINDS[engines[nr]].crew - his[CREW]),
                his[AMMUNITION] if KINDS[engines[nr]].stones else None,
            )
            for nr, his in found.items()
        }
