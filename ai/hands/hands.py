"""SamurAI's hands: commands for her place through the bridge in the game, and readers for what the bridge answers.

Every command goes into the game's own command queue, like a click, with her place as the sender (logik.lua "Absender je
Befehl", 19.10.2026). A queued command is not an effect: on 22.12.2026 a build on a place that was not free came back as
"abgesetzt=true" and built nothing. So every build is confirmed at the eye - the building stands on the tile it was
ordered for (ai/run.py, stands) - and a recruit by her gold, which the game takes in the tick of the command (measured
24.12.2026, probe 3: 150 gold for two Arab archers were gone one tick later; the eye showed the archers 32 to 64 ticks
after that, a recruit walks to the post first and counts as a peasant until then).

Two things the bridge can do wrong are told apart from an empty answer, because acting on them would be a mistake:
- no answer at all (the channel gives up after its own cap): NoAnswer. Nothing is concluded from it.
- a command that went into the queue without her place as its sender: NotStamped. It may act for the human - build in
  his castle, spend his gold - so the caller has to stop.

Her units (measured 24.12.2026 in vanilla, DD-Berichte/SAI/belege/2026-12-24_team-partie/SAI_2026-12-24_team_probe3.txt):
- An attack on a unit goes as a click (the bridge's "angriff" with "ziel"): three monks walked after their target for
  1000 ticks and kept it. A target that melee units cannot reach (an archer on a tower) is taken and nothing happens.
- A move goes the bridge's direct way ("laufDirekt": each unit gets its destination set). As a click it did not move the
  units of a computer place held by the entry alone (probe 2); with both of her writes it was not tried.
- The game does not take every tile as a destination - not the camp fire in front of a keep, for one. The bridge's way
  test says which tiles it takes; she asks it before every move and takes the nearest one.

The functions that read the bridge's lines are plain text work and are tested without the game (tests/test_hands.py).
"""

import re
import threading
import typing
from dataclasses import dataclass

# A computer place becomes hers by TWO writes: its human entry to 1 and its AI type to 0. The computer player the lobby
# put there (currentAI) stays named. What each field does, measured in vanilla on 24.12.2026:
# - The entry: the game runs a computer player where the entry is -1 and a computer player is named (isAIPlayer, game
#   code 0x004010B0), and counts a place as taking part where the entry is not -1 OR a computer player is named
#   (checkSkirmishGameDefeat, 0x00486600). With the entry alone the Rat built nothing for 1480 ticks
#   (DD-Berichte/SAI/belege/2026-12-24_bau-mitschreiben/SAI_2026-12-24_probe_ein-eintrag.txt).
# - The AI type: with the entry alone the game still handled the place as a computer player's in two ways - it set tax
#   and rations itself (a tax of level 8 went down to 5 within 600 ticks) and it called the place's units back to the
#   keep (nine monks sent away stood in front of it again 600 ticks later). With the AI type at 0 as well the tax stayed
#   and the monks stayed where she had sent them (DD-Berichte/SAI/belege/2026-12-24_team-partie/
#   SAI_2026-12-24_team_probe3.txt, steps 3, 4b and 6).
# - currentAI stays: it keeps the place in the match when a load takes the entry away, and it is how she and the eye
#   know the place again. Until 24.12.2026 midday she wrote that field too (as the older controller did); the place then
#   had no computer player any more, a load took the entry away, and the game ended the match within 9 ticks.
# A save of a place held this way, loaded with nobody keeping the seat, reads entry -1, AI type 0: the castle stands and
# nobody plays it (probe 3, step 7). Writing the AI type back - one above currentAI - brings its computer player back
# (step 8); the eye in the game does that for every place no starter keeps (ai/eye/eye.lua, keep_seats).
HUMAN_ENTRY = (
    0x0191DE10  # source: Ghidra export symbols.json DAT_CurrentPlayerFullIDArray, one int per place
)
PLAYER_DATA = (
    0x0115BDF8  # source: ai/eye/eye.lua PLAYERS (logik.lua SPIELERDATEN), one PlayerData per place
)
PLAYER_SIZE = 0x39F4  # source: ai/eye/eye.lua PLAYER_SIZE (types.json PlayerData length 14836)
AI_TYPE = 8960  # source: ai/eye/eye.lua P.ai_type (types.json PlayerData); written and read back 24.12.2026 (probe 3)
COMPUTER_PLAYERS = range(
    1, 17
)  # source: the lobby's computer players, 1 (the Rat, read 24.12.2026) to 16 (the Abbot)
SILENT = (
    "held",
    "half",
)  # how a computer place reads (seat) while its built-in computer player does not play it
COMPUTER_SEATS = (
    "computer",
    "half",
    "held",
    "orphan",
)  # every way a computer player's place reads (seat)
COMMANDS = (  # every command word her hands send; her starter looks for them in a game's bridge before she plays there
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
ORCHARD_KIND = 15  # source: measured 24.12.2026 (the tree list of team probe 8, Green Haven at tick 7000): the 304
# rows of kind 15 lay inside her apple farms, eight to a farm at the offsets 1, 5 and 9, in the stages 0, 1, 3, 4, 5
TRADE, SELL = (
    38,
    1,
)  # source: altbestand 4 (ProcessBuyOrSell 0x00465E60) - game command 38 with the values [0 buy / 1 sell, ware]:
# a buy takes five pieces, a sale as many as ai/brain/economy.py SALE_STEPS says. Not tried in vanilla before 24.12.2026
TAX, RATIONS = (
    34,
    35,
)  # source: logik.lua spielbefehl, "34 Steuern (Stufe), 35 Rationen (Stufe)"; 34 tried 24.12.2026 (probe 3, step 3)
WALL_ORDER = 25  # source: src/selfaware/macro/kornring.py (the game's ClickPlaceWall: x1, y1, x2, y2, mapper, tiles);
# tried in vanilla 25.12.2026 (team probes 19 and 20): eight tiles of height 98 in one drag for 4 stone
HIGH_WALL = 25  # source: VillageStudio/lib/gebaeude.json, the mapper of the stone wall
HOUSES_OF_A_RING, GATE_SIDE = (
    ("gate", "bridge", "tower"),
    5,
)  # source: ai/brain/ring.py, Part and SIDE - the small gatehouse and its drawbridge; ai/brain/bastion.py, SIDE - her towers
LARGE_TOWERS = {113: 6, 114: 6}  # source: VillageStudio/lib/gebaeude.json - the square and the round tower, six tiles a side
ENGINE_ORDER = 42  # source: OpenSHC, GameCommandType.hpp GCT_SIEGE_TENT; tried in vanilla on 01.01.2027 with a ballista and a mangonel
MOAT_BRUSH, MOAT_BIT = (
    21,
    0x40000000,
)  # source: BEFEHLE.md section 13 - game command 21 with the values [x, y, 0, what lies there as LogicLayer names it, 0 to mark
# or 1 to take back] marks 3 by 3 tiles for a moat; without the third and the fourth nothing happens (team probes 19 and 20)
WALL_BIT = 0x100  # source: src/selfaware/macro/kornring.py MAUERBIT (LogicLayer, wall or gatehouse); every tile of
# the walls dragged in team probes 19 and 20 carried it in the bridge's map of ways
NEAR = 3  # source: own choice SAI 24.12.2026, not measured - rings around a tile she first asks the way test for
WIDE = 12  # source: measured 24.12.2026 (probe 3, step 4): a way test of 25 x 25 tiles, rings 0 to 12, was answered in one round trip
EYE_HOOK = "eyeTick"  # source: ai/eye/install.py - the name of the piece it puts into a bridge so that the eye is loaded

BRIDGE_RADIUS = 15  # source: logik.lua platzsuche, "tonumber(p.r) or 15" - the radius of a place search without r
MAP_TILES = (
    400  # source: logik.lua rohstoffkarte, default x1/y1 399 - the largest map is 400 tiles wide
)
LAND_STEP = 5  # source: own choice SAI 27.12.2026 - every fifth tile of a row is enough to find out how far her land goes
FELLABLE_STATE = 2  # source: docs/research/Spielwissen.md (findTree 0x004F3B90, read 04.10.2026) - the state of a tree a woodcutter takes
GROWN_OUT = 4  # source: the same note - trees in stage 4 are passed over
# source: own choice SAI 26.12.2026 - free places a search asks for at once, and how many times as many when all of them were
# passed over. Two hundred reach seven tiles around a spot where everything is free: room for four hovels of four tiles a
# side. In the seven probes of the night before a search named 24 at once and widened its square in steps: 984 to 1842
# searches a match, up to 26 in one look; with 200 at once in the widest square 462 to 732, up to 14 in one look, reckoned
# from the games' logs (belege/2026-12-26_raubzug/platzsuchen_sparen.txt). The bridge goes outwards ring by ring and stops
# at the number asked for, so a wide square costs no more than a narrow one where there is room
CHOICE = 200
WIDEN = 2

PAIR = re.compile(r"\((\d+),(\d+)\)")
WAY = re.compile(r"WEGTEST (\d+): ([01]+)")
NAMED_TICK = re.compile(
    r"\bTick (\d+):"
)  # the tick at which the bridge put a command into the game's queue
BUILDING = re.compile(r"GEBAEUDE (\d+): Typ (\d+), Spieler (\d+), Ort \((-?\d+),(-?\d+)\)")
COST = re.compile(r"KOSTEN Typ (\d+): Holz (\d+)->(\d+)")
FULL_COST = re.compile(
    r"KOSTEN Typ (\d+): Holz (\d+)->(\d+), Stein (\d+)->(\d+), Eisen (\d+)->(\d+), Pech (\d+)->(\d+), Gold (\d+)->(\d+)"
)  # source: logik.lua kostenBefehl - what it costs before and after the command; she writes nothing, so both are the same
COST_PARTS = ("wood", "stone", "iron", "pitch", "gold")
PEEKED = re.compile(r"PEEK 0x([0-9A-F]{8}): ([0-9A-F ]+)")
SALE_PRICES = 0x00617228  # source: shc-lexicon tools/research/goods_read.py - RenderingDefinedData (VA 0x005C2A6C) + 0x547BC,
# DAT_SalesPricePerResource int[25]: the gold a lot of five pieces of each ware sells for at the market, by the ware's
# number. Anybody reads these prices in the market's panel. Two of them she has seen paid in vanilla (24.12.2026, team
# probe 9: wood 5, fruit 20)
WARE_COUNT = 25  # source: the same table's length
GATE, GATE_OPENS = 45, 11  # source: the game's table of commands 0x00B38E10 and ActionGateOpenOrClose 0x004654F0; tried in vanilla on
# 26.12.2026 (BEFEHLE.md): 10 shuts, 11 opens, with the building's number and its uid
BUY_PRICES = 0x006171C0  # source: the same tool - RenderingDefinedData + 0x54754, DAT_BuyPricePerResource int[26]:
# the gold a lot of five pieces of each ware costs at the market, by the ware's number. Not seen paid in vanilla yet
BUY = 0  # source: the PC's notes (docs/research/Wissensregister.md, ProcessBuyOrSell): the first value of the trade
# command - 0 buys, 1 sells. A buy takes five pieces and needs a market, the gold and room in the store
PRODUCE = 33  # source: the PC's notes (docs/plans/Plan_Streitkolben.md lines 80 to 82: the game's command table,
# ClickSetBuildingProductionType -> SetBuildingProductionType) - game command 33 with the values [building number,
# ware, building uid]
# The game's list of units: the record of unit n lies at UNITS + n * UNIT_SIZE. source: logik.lua, "lagebild"
UNITS, UNIT_SIZE = 0x0138854C, 1168
# In the record of a unit, two bytes each: whether it is there, whose it is, whether it falls, what it does, and the number of the
# unit it really strikes at (measured 06.10.2026). source: the same command of logik.lua
WHO, OWNER, DYING, STATE, STRIKES_AT = 0x8C, 0x96, 672, 704, 830
KIND = 0x8E  # what kind of unit it is. source: ai/eye/eye.lua, unitType
# And whether it walks - not 0 until it has ended its step and stands on a tile (processUnitMove 0x00578C40) -, the tile it is on and
# the one it goes to, x and y each, and at what it has been sent: AT_A_UNIT, a unit. source: the game's code,
# Unit.tunnelerFinishedDigging, x to destinationYPosition (checked on a saved match, belege/2026-12-27_klicken/feld_und_ziel_67.txt)
# and targetingType
WALKS, TILE, SENT_AT = 246, 196, 924
AT_A_UNIT = 4  # source: the game's code, UIT_UNIT_ATTACK_UNIT
PLACE = 0xB6  # where it is, x and y in eighths of a tile. source: the same command
EIGHTHS = 8  # source: the same command, "+0xB6 // 8"
FIGHTS = 106  # source: ai/brain/situation.py FIGHTING - the state of who fights a unit
RALLIES = 105  # source: ai/brain/situation.py RALLYING - the state of who was raised and has not been sent at an enemy yet: he runs
# The states of who has nothing to do, or goes where he has been told to: an order to walk finds him. source: the game's code,
# US_DETERMINE_NEXT_STATE, US_IDLE - who walks by an order of the bridge is in it, too - and US_MOVE_TO_DESTINATION
FREE = (0, 1, 2, 101)
# The states of an assassin from the throw of his hook until he is down again: no order reaches him there. source: the game's code,
# US_ASSASSIN_THROWING_HOOK to US_ASSASSIN_CLIMBING_DOWN
HANGS = (126, 127, 128, 129)
# So many ticks the longest step of a man of hers takes: after them everybody who has been told to stop stands. source: measured
# 26.12.2026 - an assassin 16, an Arab swordsman 31 to 32 for a tile
LONGEST_STEP = 32
# So many questions at most she asks whether they stand: while the match is held nobody ends his step. source: own choice SAI
# 27.12.2026 - three times as many as a stop took at the slowest speed she plays at, one question a picture of the game
QUESTIONS = 150
MATCH_VIEW = 14  # source: ai/run.py MATCH_VIEW - the screen of a running match
EVERY = 8  # source: measured 27.12.2026 (belege/2026-12-27_klicken) - ticks after which a man who is held up hears his order again
# So near to his aim a man who runs to it hears the order to strike it. From that order on he walks, 16 ticks for a tile instead of
# 12. source: measured 27.12.2026 (belege/2026-12-27_klicken, series 8): fourteen who ran up to three tiles before the lord brought
# him down in 5 of 5 storms, from the bad sides, too; walking all the way it was 1 of 3 from the same two sides
AT_HIM = 3
# How the bridge's order names what it goes at.
AIMS = {
    "walk": "lauf",
    "first": "lauf",
    "unit": "ziel",
    "storm": "ziel",
    "lord": "ziel",
    "building": "gebaeude",
    "dig": "graben",
    "fill": "zuschuetten",
    "tent": "zelt",
    "man": "bemannen",
    "leave": "verlassen",
    "ground": "boden",
    "wall": "mauerfeld",
}
BY_NUMBER = (
    "building",
    "tent",
    "man",
    "leave",
)  # the orders at something that has a number in one of the game's lists
TO_A_TILE = ("walk", "run", "first")  # the orders that lead to a tile
# The word that makes the bridge hand a walk to the game as the game's own move command, like a click. A bridge that does not know
# it lets the unit walk as ever. source: logik.lua, "wieKlick"
AS_A_CLICK = "wieKlick"
AT_UNITS = ("unit", "storm", "lord")  # and those at a unit
# The orders whose goal stands in the list her brain decides from, so that she can say who it is (named)
WITH_A_NAME = (*AT_UNITS, "building", "man")
# The word with which her own lord may go at another one: she has reckoned that he surely wins (army.Council._lord). source:
# selfaware.execution.lordschutz, LORD_MAY
OWN_LORD = "eigenerLord"
# So many men at most hear one order to attack a unit. One order gives him as their target to as many of them as there are tiles two
# away from him on his level; everybody else walks to a tile farther out and stands about there. source: the game's code,
# pathPlanningForTribe 0x004A79A0 (read by the session WEG): where there are fewer than five such tiles those beside him count, too.
# Seen 27.12.2026 (belege/2026-12-27_klicken): of 14 men in one order 9 had the lord on his keep as their target, at another keep 6;
# in orders for five of them all 14
AT_ONCE = 5
# The game's tick, and its record of a place, four bytes each: how many peasants sit at its camp fire or walk the last steps to it -
# the ones the game takes for a soldier (nonEuroRecruit 0x0052EC10, UpdatePeasant 0x0053EAA0) -, and its gold. source: logik.lua,
# TICKZAEHLER, SPIELERDATEN and "status" (feuer), and ware() with 15 for gold. A human reads both numbers on the screen
GAME_TICK, PLACES, PLACE_SIZE = 0x0117CADC, 0x0115BDF8, 0x39F4
AT_FIRE, GOLD = 136, 0x4D0 + 15 * 4
# So many ticks pass between two counts of the peasants at her fires. source: own choice SAI 27.12.2026: the game hands out work once
# in 200 ticks (belege/2026-12-25_eroeffnung/arbeitsvergabe_takt.txt), whoever came to the fire since then is gone after it
COUNTS = 16
# So many ticks pass between two looks at who has left the tile he shares with others (Press.keep_together). source: measured 26.12.2026 -
# the step of an assassin takes 16: whom the game has sent to the next tile stands there by then
ASIDE = 16
# Between two looks that lie farther apart nobody knows who struck whom all that time: her quick hand slept, or a match was loaded.
STEADY = 80  # source: own choice SAI 27.12.2026 - ticks; a look follows the other after EVERY // 2 of them, or a few more
WORKED_OFF = 2  # source: hands.py, head - an order is worked off in the tick after it was queued, and one more to be sure
STONE_TILE, IRON_TILE = (
    "b",
    "i",
)  # source: logik.lua rohstoffkarte - "b Stein (LogicLayer 0x20000), i Eisen (0x80000)"


class NoAnswer(Exception):
    """The bridge did not answer a command."""


class NotStamped(Exception):
    """A command went into the game's queue without her place as its sender."""


QUEUED = re.compile(
    r"ANGRIFF eingereiht Tick \d+: \d+ Einheiten, Schlange (\d+)"
)  # logik.lua, the order's answer
# source: selfaware.execution.lordschutz, pruefe - an attack taken out of the list; one it only took her own lord out of
# names nobody
BARRED = re.compile(r"LORDSPERRE: Angriff auf den gegnerischen Lord (\d+)")
KEPT = re.compile(r"HALTEN Tick \d+: \d+ Einheiten festgehalten")  # source: logik.lua, "halten"
UNSTAMPED = "nicht gestempelt"  # source: logik.lua befehlAbsetzen, "ABSENDER: Eintrag ... - Befehl %d nicht gestempelt"
DISPATCH_RESULT_LINE = re.compile(r"\bDISPATCH_RESULT\s+(.*)$")
DISPATCH_TERMINAL_STATES = frozenset({"dispatched", "rejected", "superseded"})


class Told(typing.NamedTuple):
    """What became of an order for units: "queued", "refused" (the command channel took it out: her own lord alone against
    another one) or "no_way" (the game takes no tile near there as a destination). `spot` is the tile a walk goes to,
    `place` the order's place in the bridge's queue: 1, it goes out next. Of an order in parts (in_parts) that of the last."""

    answer: str
    spot: tuple | None = None
    place: int = 0


@dataclass(frozen=True)
class DispatchOutcome:
    """Correlated per-command dispatch outcome reported by `logik.lua` after actual execution.

    `ok` is True ONLY when `status == "dispatched"` and `commands > 0` (at least one engine
    command was actually emitted). `bool(outcome)` returns `outcome.ok`.
    """

    ok: bool
    status: str
    reason: str
    ref: str = ""
    art: int = 0
    target: int = 0
    uid: int = 0
    tile: int = -1
    spot: tuple[int, int] | None = None
    adjusted: bool = False
    tribe: int = 0
    commands: int = 0
    tick: int = 0

    def __bool__(self) -> bool:
        return self.ok


def parse_dispatch_results(lines) -> list[DispatchOutcome]:
    """Parse structured `DISPATCH_RESULT key=value ...` lines emitted by `logik.lua`."""
    results: list[DispatchOutcome] = []
    for line in lines:
        m = DISPATCH_RESULT_LINE.search(line)
        if not m:
            continue
        fields = {}
        for token in m.group(1).strip().split():
            if "=" in token:
                key, value = token.split("=", 1)
                fields[key] = value
        status = fields.get("status", "unknown")
        reason = fields.get("reason", "unknown")
        commands = int(fields.get("commands", 0))
        x = int(fields.get("x", -1))
        y = int(fields.get("y", -1))
        spot = (x, y) if (x >= 0 and y >= 0) else None
        results.append(
            DispatchOutcome(
                ok=(status == "dispatched" and commands > 0),
                status=status,
                reason=reason,
                ref=fields.get("ref", ""),
                art=int(fields.get("art", 0)),
                target=int(fields.get("target", 0)),
                uid=int(fields.get("uid", 0)),
                tile=int(fields.get("tile", -1)),
                spot=spot,
                adjusted=(fields.get("adjusted", "false").lower() == "true"),
                tribe=int(fields.get("tribe", 0)),
                commands=commands,
                tick=int(fields.get("tick", 0)),
            )
        )
    return results


def named(who):
    """The words that tell the bridge whom an order is meant for. `who`: (uid, kind) as the list showed him when her brain decided, None
    when it did not show that. The game gives the number of somebody who has fallen, or of a house that is gone, to the next one, and
    an order with the number alone goes at that one: the bridge then only knows who carries it when the order comes in. Where these
    words do not fit any more it gives the game nothing and says so (logik.lua, DISPATCH_RESULT)."""
    return {"ziel_uid": who[0], "ziel_art": who[1]} if who else {}


def in_parts(units):
    """These men in parts, each for an order of its own to attack the same unit (AT_ONCE)."""
    units = list(units)
    return [units[at : at + AT_ONCE] for at in range(0, len(units), AT_ONCE)] or [units]


def ai_type_address(slot):
    return PLAYER_DATA + slot * PLAYER_SIZE + AI_TYPE


def take_over_commands(slot):
    """The two writes that make a computer place hers: its human entry, then its AI type. The entry first - the other
    way round the place would read for a moment as one nobody plays, and the eye in the game writes such a place back."""
    return [{"poke": HUMAN_ENTRY + slot * 4, "wert": 1}, {"poke": ai_type_address(slot), "wert": 0}]


def give_back_commands(slot, computer):
    """The two writes that give a computer place back to its built-in computer player (`computer`, its currentAI): the
    AI type one above it again, then the human entry gone."""
    return [
        {"poke": ai_type_address(slot), "wert": computer + 1},
        {"poke": HUMAN_ENTRY + slot * 4, "wert": -1},
    ]


def seat(player):
    """How a place reads for the game, from the eye's view of it:
      "human"     a human sits there (entry 1, no computer player) - she can act for it without writing anything
      "held"      a computer place that is hers by both writes (entry 1, AI type 0): the game leaves it to her
      "half"      a computer place with the entry at 1 and its AI type still there: its built-in computer player does
                  not build or recruit, but the game sets its tax and calls its units back (her take-over before
                  24.12.2026 evening, and what the eye in the game leaves when it puts an entry back)
      "computer"  a computer place whose entry is -1: its built-in computer player plays
      "orphan"    a computer place with the entry at -1 and the AI type at 0: nobody plays it (a save of a place she
                  held, loaded with nobody keeping the seat)
      None        anything else, and nothing is written there. A place with entry -1 and no computer player does not
                  take part for the game (a save of her older three-write take-over reads so after a load); other
                  entries are network players.
    A computer place is one that names a computer player from 1 to 16 and whose AI type is one above it (measured
    24.12.2026: the Rat reads 1 and 2) or 0. Where the eye's addresses do not fit a game, these fields do not come
    together, and she takes no place there.
    """
    entry, current, kind = (player.get(name) for name in ("human_entry", "current_ai", "ai_type"))
    if current == 0 and kind == 0:
        return "human" if entry == 1 else None
    if current not in COMPUTER_PLAYERS:
        return None
    if kind == current + 1:
        return {1: "half", -1: "computer"}.get(entry)
    if kind == 0:
        return {1: "held", -1: "orphan"}.get(entry)
    return None


def unknown_commands(bridge):
    """The command words of COMMANDS that a game's bridge does not know, from the text of its logik.lua."""
    return [word for word in COMMANDS if "cmd.%s ~= nil" % word not in bridge]


def fills_moats(bridge):
    """Whether a game's bridge knows the order for slaves to fill in a moat ("angriff" with "zuschuetten"), from the text of its
    logik.lua. Without it she plays as well, only no castle behind water is opened (ai/brain/sappers.py)."""
    return "a.zuschuetten" in bridge


def clicks(bridge):
    """Whether a game's bridge knows the walk that goes as the game's own move command (AS_A_CLICK; install.py), from the text of its
    logik.lua. Without it no shooter she raises stays where she sends him."""
    return "not a.%s and" % AS_A_CLICK in bridge


def works_engines(bridge):
    """Whether a game's bridge knows every order for siege engines (install.py, ENGINES), from the text of its logik.lua."""
    orders = ("tent", "man", "leave", "ground", "wall")
    return all("a.%s ~= nil" % AIMS[what] in bridge for what in orders)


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


def full_cost(lines):
    """Everything a building costs - {"wood", "stone", "iron", "pitch", "gold"} - as the game's own table says it, or
    None if the bridge did not answer with a cost."""
    for line in lines:
        m = FULL_COST.search(line)
        if m:
            return dict(zip(COST_PARTS, (int(m.group(i)) for i in (2, 4, 6, 8, 10)), strict=True))
    return None


def peeked(words):
    """The numbers of an answer to a peek. The bridge writes one from 0x80000000 on, a negative one to it, with eight F before it. In five
    of the nine probes 41 to 49 (27.12.2026) one of her men fought somebody whose running number was past 32767, and each time her quick
    hand lost all it had asked for in that look."""
    return [int(word, 16) & 0xFFFFFFFF for word in words.split()]


def read_back(lines):
    """{address: the bytes that stand there} of everything these lines of the bridge have read in the game ("peek")."""
    return {
        int(address, 16): b"".join(word.to_bytes(4, "little") for word in peeked(words))
        for line in lines
        for address, words in PEEKED.findall(line)
    }


def short(read, address, offset=0):
    """The number in the two bytes there."""
    return int.from_bytes(read[address][offset : offset + 2], "little")


def sale_prices(lines, table=SALE_PRICES):
    """{ware: the gold a lot of five pieces sells for} from the answer to her look at the game's table of sale
    prices (or of buying prices: `table`); a ware that sells for nothing is left out. Empty when the bridge did
    not answer with the table."""
    for line in lines:
        m = PEEKED.search(line)
        if m and int(m.group(1), 16) == table:
            return {ware: price for ware, price in enumerate(peeked(m.group(2))) if price}
    return {}


def on_the_map(x, y):
    """Whether the game's map has this tile. The map is a diamond: the rows in its middle have MAP_TILES tiles, the first
    and the last one two (the game's table of rows, 0x023372F8, read on 13.11.2026: data/research/kartenraute_400.json).
    A smaller map lies in the middle of the same rows, its border marked as ground nobody builds on: all 4540 buildings
    of the game's 91 maps stand where this table puts them (belege/2026-12-25_eroeffnung/kartengroessen.txt).
    For a tile beside it the bridge's maps show what the game keeps for tiles of OTHER rows: of 3798 tiles of stone in
    its map of Green Haven 2069 lie beside the map (belege/2026-12-25_eroeffnung/felder_neben_der_karte.txt)."""
    half = MAP_TILES // 2
    first = half - 1 - y if y < half else y - half
    return 0 <= y < MAP_TILES and first <= x < MAP_TILES - first


def deposits(text):
    """{"stone": [(x, y), ...], "iron": [...]} - the tiles of stone and of iron ore in the bridge's resource map
    (abzug/rohstoffe.txt: a head line with the rectangle, then a row of characters for every y). A tile a building
    stands on reads as building, so a quarry hides the stone under it; one beside the map is none (on_the_map)."""
    lines = text.splitlines()
    head = dict(part.split("=", 1) for part in lines[0].split() if "=" in part) if lines else {}
    found = {"stone": [], "iron": []}
    if "x0" not in head or "y0" not in head:
        return found
    x0, y0 = int(head["x0"]), int(head["y0"])
    for dy, row in enumerate(lines[1:]):
        for dx, sign in enumerate(row):
            kind = {STONE_TILE: "stone", IRON_TILE: "iron"}.get(sign)
            if kind and on_the_map(x0 + dx, y0 + dy):
                found[kind].append((x0 + dx, y0 + dy))
    return found


def wall_tiles(text):
    """The tiles of the bridge's map of ways (abzug/wegkarte.txt) that carry a wall. Its first line names the
    rectangle, each further line a row of it: a tile as "link:building:area:logic:height:type", the first and the
    fourth in hex."""
    lines = text.splitlines()
    head = dict(part.split("=") for part in lines[0].split() if "=" in part)
    x0, y0 = int(head["x0"]), int(head["y0"])
    return {
        (x0 + dx, y0 + dy)
        for dy, row in enumerate(lines[1:])
        for dx, cell in enumerate(row.split())
        if int(cell.split(":")[3], 16) & WALL_BIT
    }


def area_rows(text):
    """The number of the ground each tile belongs to, from the same map of ways: (the tile of the first number, rows of
    numbers). Two tiles with one number are joined by a way for walkers (the game's PathConnectionLayer; it draws it
    anew at most every 200 ticks); a tile nobody can stand on has 0, and so has one beside the map (on_the_map)."""
    lines = text.splitlines()
    head = dict(part.split("=") for part in lines[0].split() if "=" in part)
    x0, y0 = int(head["x0"]), int(head["y0"])
    rows = [
        [
            int(cell.split(":", 3)[2]) if on_the_map(x0 + dx, y0 + dy) else 0
            for dx, cell in enumerate(row.split())
        ]
        for dy, row in enumerate(lines[1:])
    ]
    return (x0, y0), rows


def place_rows(text):
    """The bridge's map of free places (abzug/platzkarte.txt): (the tile of the first sign, rows of signs). A "+" is a
    tile the building asked for can stand with its corner on, by the game's own check; any other sign names the
    game's reason why not. That check looks at no edge: a "+" beside the map (on_the_map) is taken off."""
    lines = text.splitlines()
    head = dict(part.split("=") for part in lines[0].split() if "=" in part)
    x0, y0 = int(head["x0"]), int(head["y0"])
    rows = [
        "".join(sign if on_the_map(x0 + dx, y0 + dy) else "0" for dx, sign in enumerate(row))
        for dy, row in enumerate(lines[1:])
    ]
    return (x0, y0), rows


def trees(text):
    """(x, y) of every tree a woodcutter fells, from the bridge's tree list (abzug/baeume.txt, a line of column names
    and a row per tree). The list also holds bushes and the trees of apple farms: on Green Haven 227 of its 1292 rows
    were fellable (counted 24.12.2026 in the list of team probe 7). A woodcutter takes a tree only in state 2, below
    the last stage of its growth and with wood left - read in the game's code on 04.10.2026 (findTree 0x004F3B90,
    docs/research/Spielwissen.md)."""
    found = []
    for x, y, state, stage, wood, kind in tree_rows(
        text, ("x", "y", "zustand", "stufe", "rest", "art")
    ):
        if kind != ORCHARD_KIND and state == FELLABLE_STATE and stage < GROWN_OUT and wood > 0:
            found.append((x, y))
    return found


def logs(text):
    """{(x, y): the logs left in it} of the same trees (trees), in the order of the game's list: a grown one holds nine, a
    woodcutter takes one a walk ("rest" in the bridge's list, seen as 9, 6 and 4 beside "voll" 9)."""
    return {
        (x, y): wood
        for x, y, state, stage, wood, kind in tree_rows(
            text, ("x", "y", "zustand", "stufe", "rest", "art")
        )
        if kind != ORCHARD_KIND and state == FELLABLE_STATE and stage < GROWN_OUT and wood > 0
    }


def tree_rows(text, wanted):
    """The numbers of the columns `wanted` for every row of the bridge's tree list; nothing when one is missing."""
    lines = text.splitlines()
    names = lines[0].split() if lines else []
    if any(name not in names for name in wanted):
        return []
    at = [names.index(name) for name in wanted]
    rows = [line.split() for line in lines[1:]]
    return [[int(parts[i]) for i in at] for parts in rows if len(parts) > max(at)]


def apple_trees(text):
    """{(x, y): stage} of every apple tree in the bridge's tree list. An apple tree runs through the stages 0 to 5;
    apples are picked in stage 3 only (shc-lexicon tactics_rules.json, seasoning)."""
    rows = tree_rows(text, ("x", "y", "art", "stufe"))
    return {(x, y): stage for x, y, kind, stage in rows if kind == ORCHARD_KIND}


def distance(a, b):
    """Chessboard distance, as the game's place search counts its rings."""
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


def own_land(home, others):
    """How far from a keep the land goes that lies nearer to it than to any other one, in chessboard distance."""
    found = 0
    for y in range(0, MAP_TILES, LAND_STEP):
        for x in range(0, MAP_TILES, LAND_STEP):
            off = distance((x, y), home)
            if off > found and on_the_map(x, y) and all(off < distance((x, y), o) for o in others):
                found = off
    return found


def rings(tile, radius):
    """The tiles of the map up to `radius` rings around a tile, the nearest first and the tile itself at the front."""
    x0, y0 = tile
    span = range(-radius, radius + 1)
    tiles = [(x0 + dx, y0 + dy) for dy in span for dx in span]
    tiles = [t for t in tiles if 0 <= t[0] < MAP_TILES and 0 <= t[1] < MAP_TILES]
    return sorted(tiles, key=lambda t: (distance(t, tile), abs(t[0] - x0) + abs(t[1] - y0), t))


def way_bits(lines, unit):
    """The bridge's answer to a way test for this unit: one letter per tile asked, "1" where the game takes the tile as
    a destination. None when the answer holds no such row - the bridge tests only a unit of the asking place."""
    for line in lines:
        found = WAY.search(line)
        if found and int(found.group(1)) == unit:
            return found.group(2)
    return None


def nearest(points, origin):
    """The point nearest to origin, or None."""
    if not points:
        return None
    return min(points, key=lambda p: distance(p, origin))


def count(view, slot, building_type):
    """How many buildings of this type the eye shows for this place."""
    return view["buildings"].get("%d:%d" % (slot, building_type), 0)


class Hands:
    """Commands for one place. `send` takes a list of bridge commands and returns the bridge's lines."""

    def __init__(self, send, slot):
        self.send = send
        self.slot = slot
        self._dispatch_seq = 0
        self.last_dispatch: DispatchOutcome | None = None
        self.tick = None  # the tick at which the game took her last order, as far as the bridge named one (stamped)
        self.stopped = None  # (the men she stopped before their last orders, how many ticks that took), None when nobody
        self.logs = {}  # tree -> the logs left in it, from the last list of all trees (tree_list)
        # {("unit" or "building", number): (uid, kind)} of the list her brain decides from; her starter puts a new one there at every look
        self.who = {}

    def ask(self, command, word):
        """Send one command and return the answer; NoAnswer when no line of the answer holds `word`."""
        lines = self.send([command])
        if not any(word in line for line in lines):
            raise NoAnswer(word)
        return lines

    def write(self, commands):
        """Writes into the game in one command list, so that no tick lies between them; NoAnswer when the bridge did
        not answer every one of them."""
        lines = self.send([dict(command) for command in commands])
        for command in commands:
            word = "POKE 0x%08X" % command["poke"]
            if not any(word in line for line in lines):
                raise NoAnswer(word)

    def take_over(self):
        """The writes that make the place hers, answered by the bridge, or NoAnswer."""
        self.write(take_over_commands(self.slot))

    def give_back(self, computer):
        """The writes that hand the place back to its built-in computer player, answered by the bridge, or NoAnswer."""
        self.write(give_back_commands(self.slot, computer))

    def stamped(self, lines):
        """The bridge's lines as one text; NotStamped when a command of them went in without her place as its sender."""
        text = " ".join(lines)
        if UNSTAMPED in text:
            raise NotStamped(text)
        named = NAMED_TICK.findall(text)
        if named:
            self.tick = int(named[-1])
        return text

    def cost(self, building_type):
        return wood_cost(self.ask({"kosten": {"typ": building_type}}, "KOSTEN"))

    def costs(self, building_types):
        """{building type: everything it costs} (full_cost), asked in one go; a type the game names no cost for is
        missing in it. One question for each of 22 types took a second for each of her places when she came into
        Daniel's match of 25.12.2026 (ucp3.log, 12:03:21 to 12:03:22) - the second in which her start wood arrives."""
        lines = self.send([{"kosten": {"typ": kind}} for kind in building_types])
        if not any("KOSTEN" in line for line in lines):
            raise NoAnswer("KOSTEN")
        found = {}
        for line in lines:
            m = FULL_COST.search(line)
            if m:
                found[int(m.group(1))] = full_cost([line])
        return found

    def prices(self):
        """What a lot of each ware sells for at the market (sale_prices)."""
        return sale_prices(self.ask({"peek": SALE_PRICES, "worte": WARE_COUNT}, "PEEK"))

    def buying_prices(self):
        """What a lot of each ware costs at the market."""
        answer = self.ask({"peek": BUY_PRICES, "worte": WARE_COUNT + 1}, "PEEK")
        return sale_prices(answer, BUY_PRICES)

    def resources(self, read_file, around, reach):
        """Where stone and iron ore lie within `reach` tiles of a tile (deposits). The bridge writes the map into its
        folder abzug; the trees' file is written anew with it."""
        self.ask({"rohstoffkarte": self.square(around, reach)}, "ROHSTOFFKARTE")
        return deposits(read_file("rohstoffe.txt"))

    def square(self, around, reach):
        """The corners of the square `reach` tiles around a tile, inside the map, as the bridge's maps take them."""
        low = [max(0, around[axis] - reach) for axis in (0, 1)]
        high = [min(MAP_TILES - 1, around[axis] + reach) for axis in (0, 1)]
        return {"x0": low[0], "y0": low[1], "x1": high[0], "y1": high[1]}

    def free_ground(self, read_file, building, side, around, reach):
        """Every place for a building of `side` tiles a side in the square around a tile, by the game's own check for
        `building`, in one question (place_rows). A place search names the nearest ones only."""
        asked = {"spieler": self.slot, "mapper": building["mapper"], "groesse": side}
        self.ask({"platzkarte": dict(asked, **self.square(around, reach))}, "PLATZKARTE")
        return place_rows(read_file("platzkarte.txt"))

    def areas(self, read_file, around, reach):
        """Which ground the tiles of the square around a tile belong to (area_rows)."""
        return area_rows(self._ground(read_file, self.square(around, reach)))

    def _ground(self, read_file, square):
        """The game's map of ways in a square, as the bridge writes it."""
        self.ask({"wegkarte": square}, "WEGKARTE")
        return read_file("wegkarte.txt")

    def ground(self, read_file, low, high):
        """The game's map of ways between two corners (ai/brain/ways.py reads it). The game stands still while it writes
        the map: 0.4 seconds for the whole of it."""
        return self._ground(read_file, {"x0": low[0], "y0": low[1], "x1": high[0], "y1": high[1]})

    def tear_down(self, number):
        """Tear down the building with this number, like a click with the tool for it; the game gives back half of what
        it cost. True when the game took the order into its queue: the building is gone a tick after the game has
        carried it out. The game's mouse takes no building with an enemy within 15 tiles, the order does not look -
        her starter does (ai/run.py, foe_near)."""
        lines = self.ask({"player": self.slot, "abreissen": {"nr": number}}, "ABREISSEN")
        self.stamped(lines)
        return any("abgesetzt=true" in line for line in lines if "ABREISSEN" in line)

    def where(self, building_type, everyone=False):
        """[(number, owner, x, y)] of the buildings of this type: hers, or everyone's."""
        query = {"typ": building_type}
        if not everyone:
            query["spieler"] = self.slot
        return buildings(self.ask({"gebaeude": query}, "GEBAEUDE:"))

    def every_place(self, building, around, reach, known=None):
        """Every place on the map within `reach` of a spot that the game calls free, nearest first. `known` as in place."""
        spot = (building["mapper"], tuple(around), reach)
        named, every = (known or {}).get(spot, ([], False))
        if not every:
            free = self.places(building, around, reach, (2 * reach + 1) ** 2)
            named = [place for place in free if on_the_map(*place)]
            if known is not None:
                known[spot] = named, True
        return list(named)

    def places(self, building, around, radius, most):
        """Up to `most` free places around a point, nearest first."""
        search = {"spieler": self.slot, "mapper": building["mapper"], "groesse": building["b"]}
        search.update({"x": around[0], "y": around[1], "r": radius, "max": most})
        return free_places(self.ask({"platzsuche": search}, "PLATZSUCHE"))

    def place(self, building, around, skip=(), reach=MAP_TILES, fits=None, known=None):
        """The nearest place on the map (on_the_map) the game calls free that is not in skip - and that `fits(place)`
        allows, where a test is given - or None when there is none within `reach`. The bridge stops at the number of
        places asked for, so more are asked for than have been passed over - else the same nearest ones come back.
        `known`: what earlier searches of the same view have named, by building, spot and reach - it is looked through
        before the game is asked again, and written into it: four hovels at one spot are not four questions, and a
        spot without a place is asked about once."""
        passed, more = set(skip), CHOICE
        spot = (building["mapper"], tuple(around), reach)
        # the places named so far, nearest first, and whether these are all there are
        named, every = (known or {}).get(spot, ([], False))

        def good(place):
            return place not in passed and on_the_map(*place) and (fits is None or fits(place))

        for place in named:
            if good(place):
                return place
        while not every:
            passed.update(named)
            most = len(passed) + more
            free = self.places(building, around, reach, most)
            fresh = [place for place in free if place not in passed]
            named, every = named + fresh, len(free) < most
            if known is not None:
                known[spot] = named, every
            for place in fresh:
                if good(place):
                    return place
            # every new one was passed over: the ones behind them - twice as many each time, so that a test that refuses
            # a whole stretch of land does not ask a few places at a time for ever
            more *= WIDEN
        return None

    def build(self, building, place):
        """Queue one build. True when the game took it; NotStamped when it went in without her place as the sender."""
        return self.build_all([(building, place)])[0]

    def build_all(self, sites):
        """Queue several builds in one go: [(building, place)]. For each of them, in their order: True when the game
        took it into its queue. NotStamped when one of them went in without her place as the sender; NoAnswer when
        the bridge did not answer for every one - then only the eye tells which of them stand."""
        orders = [
            {
                "player": self.slot,
                "baue": {
                    "mapper": building["mapper"],
                    "x": place[0],
                    "y": place[1],
                    "groesse": building["b"],
                    "richtung": 0,
                },
            }
            for building, place in sites
        ]
        lines = self.send(orders)
        self.stamped(lines)
        answers = [line for line in lines if "BAUE" in line]
        if len(answers) != len(orders):
            raise NoAnswer("BAUE")
        return ["abgesetzt=true" in line for line in answers]

    def recruit(self, unit_type, number):
        """Queue recruits of one type, one command each (the game takes one unit per command). How many commands the
        game took into its queue - which is not yet a recruit: her gold shows that, see the head of this file."""
        orders = [
            {"player": self.slot, "werbe": {"typ": unit_type, "gebaeude": 0}} for _ in range(number)
        ]
        lines = self.send(orders)
        self.stamped(lines)
        answers = [line for line in lines if "WERBE" in line]
        if not answers:
            raise NoAnswer("WERBE")
        return sum("abgesetzt=true" in line for line in answers)

    def disband(self, units, unit_type):
        """These soldiers of this type become peasants again and walk to her fire, like a click on "disband". READ in the game's code:
        the player's command ends in disbandUnit (0x0052EDC0), which the bridge calls; who has a camp fire gets the peasant. The
        game's own list says first who of them still is what she takes him for: a number may have gone to somebody else since.
        Those who were told."""
        _, found = self.look(units, (WHO, OWNER, KIND, DYING))
        these = [
            nr
            for nr in units
            if found[nr][WHO]
            and not found[nr][DYING]
            and (found[nr][OWNER], found[nr][KIND]) == (self.slot, unit_type)
        ]
        if these:
            self.stamped(self.ask({"player": self.slot, "aufloesen": {"nr": these}}, "AUFLOESEN"))
        return these

    def open_gate(self, number, uid):
        """Open this gate of hers like a click does: it stays open for 600 ticks, whoever comes near (ai/brain/gate.py). True when the
        game took the command."""
        order = {"player": self.slot, "spielbefehl": {"nr": GATE, "werte": [number, GATE_OPENS, uid]}}
        return "abgesetzt=true" in self.stamped(self.ask(order, "SPIELBEFEHL"))

    def set_level(self, command, level):
        """Set the tax (TAX) or the rations (RATIONS) like the slider does. True when the game took the command."""
        order = {"player": self.slot, "spielbefehl": {"nr": command, "werte": [level]}}
        return "abgesetzt=true" in self.stamped(self.ask(order, "SPIELBEFEHL"))

    def sell(self, ware):
        """Sell a ware at her market, like the click: so many pieces as economy.lot tells. True when the game took the command -
        which is not yet a sale: her stock and her gold show that."""
        order = {"player": self.slot, "spielbefehl": {"nr": TRADE, "werte": [SELL, ware]}}
        return "abgesetzt=true" in self.stamped(self.ask(order, "SPIELBEFEHL"))

    def produce(self, building, ware, uid):
        """Set what a workshop makes, like the click on the ware in its panel. True when the game took the command.
        `building`: its slot in the game's list, `uid`: the game's running mark of it (both in the list of buildings).
        Read, not tried: the PC's notes measured this command on a blacksmith in the Team-Liga (06.10.2026); on a
        fletcher and in the base game nobody has sent it yet."""
        order = {
            "player": self.slot,
            "spielbefehl": {"nr": PRODUCE, "werte": [building, ware, uid]},
        }
        return "abgesetzt=true" in self.stamped(self.ask(order, "SPIELBEFEHL"))

    def buy(self, ware, lots=1):
        """Buy lots (of five pieces each) of a ware at her market, one command each in one go, like so many clicks. How
        many of them the game took into its queue - which is not yet a purchase: her stock and her gold show that."""
        order = {"player": self.slot, "spielbefehl": {"nr": TRADE, "werte": [BUY, ware]}}
        lines = self.send([dict(order) for _ in range(lots)])
        self.stamped(lines)
        answers = [line for line in lines if "SPIELBEFEHL" in line]
        if not answers:
            raise NoAnswer("SPIELBEFEHL")
        return sum("abgesetzt=true" in line for line in answers)

    def wall(self, start, end, tiles):
        """Drag a high wall from one tile to another, like the click. True when the game took the command - which
        is not yet a wall: the game drops the whole drag when somebody stands on a tile of it or an enemy is near
        (read from its code on the PC, src/selfaware/macro/kornring.py). walls() tells."""
        values = [start[0], start[1], end[0], end[1], HIGH_WALL, tiles]
        order = {"player": self.slot, "spielbefehl": {"nr": WALL_ORDER, "werte": values}}
        return "abgesetzt=true" in self.stamped(self.ask(order, "SPIELBEFEHL"))

    def masonry(self, parts):
        """Queue parts of her ring (ring.Part) in one go: a drag of wall from its start to its end, or a gatehouse or a bridge with its
        corner at the start. How many of them the game took into its queue - what stands only the next map of ways tells: it
        drops a whole drag without a word when somebody stands on it or an enemy is near."""
        orders = []
        for part in parts:
            if part.kind in HOUSES_OF_A_RING:
                x, y = part.start
                side = LARGE_TOWERS.get(part.mapper, GATE_SIDE)
                build = {"mapper": part.mapper, "x": x, "y": y, "groesse": side}
                orders.append({"player": self.slot, "baue": dict(build, richtung=part.turn)})
            else:
                values = [*part.start, *part.end, part.mapper, part.tiles]
                wall = {"nr": WALL_ORDER, "werte": values}
                orders.append({"player": self.slot, "spielbefehl": wall})
        return self.queue(orders)

    def onto_tower(self, tile, height, engine):
        """Put an engine (its number as a unit: ballista 61, mangonel 41) on a large tower of hers: `tile` is the one two to the right and
        two below the tower's corner, `height` what the map of ways names for it. How many orders the game took into its queue.
        READ: the game's menu looks whether the tower is hers, bare of an engine and of anybody on that tile, the order only for the
        engine (ClickPlaceSiegeTent 0x004827E0) - so her brain has to look for the others."""
        x, y = tile
        values = [x * 8 + 4, y * 8 + 4, height, engine]
        return self.queue([{"player": self.slot, "spielbefehl": {"nr": ENGINE_ORDER, "werte": values}}])

    def mark_moat(self, strokes):
        """Queue strokes of the moat brush: [(the tile in the middle of its 3 by 3, 0 to mark or 1 to take back)]. How many of them the
        game took into its queue."""
        return self.queue(
            [
                {
                    "player": self.slot,
                    "spielbefehl": {"nr": MOAT_BRUSH, "werte": [x, y, 0, MOAT_BIT, back]},
                }
                for (x, y), back in strokes
            ]
        )

    def queue(self, orders):
        """Builds and game commands in one list: how many of them the game took into its queue. NoAnswer when the bridge did not
        answer for every one."""
        lines = self.send(orders)
        self.stamped(lines)
        answers = [line for line in lines if "BAUE" in line or "SPIELBEFEHL" in line]
        if len(answers) < len(orders):
            raise NoAnswer("SPIELBEFEHL")
        return sum("abgesetzt=true" in line for line in answers)

    def walls(self, read_file, low, high):
        """The tiles between two corners that carry a wall, read from the game's map of ways."""
        return wall_tiles(self.ground(read_file, low, high))

    def _next_dispatch_ref(self) -> str:
        self._dispatch_seq += 1
        return f"s{self.slot}-{self._dispatch_seq}"

    def dispatch_status(self, ref) -> DispatchOutcome | None:
        """Query `logik.lua` (`cmd.dispatchStatus`) for the actual dispatch outcome of `ref`."""
        ref_str = str(ref)
        lines = self.send([{"player": self.slot, "dispatchStatus": {"ref": ref_str}}])
        self.stamped(lines)
        matched = [row for row in parse_dispatch_results(lines) if row.ref == ref_str]
        return matched[-1] if matched else None

    def await_dispatch(self, ref, *, initial_lines=(), max_polls=24) -> DispatchOutcome:
        """Correlate delayed bridge dispatch execution for `ref` until a terminal outcome arrives.

        NEVER reports `ok=True` when Lua rejected the command or emitted zero engine commands.
        """
        ref_str = str(ref)
        for row in reversed(parse_dispatch_results(initial_lines)):
            if row.ref == ref_str and row.status in DISPATCH_TERMINAL_STATES:
                self.last_dispatch = row
                return row
        last_seen: DispatchOutcome | None = None
        for _ in range(max(1, int(max_polls))):
            row = self.dispatch_status(ref_str)
            if row is None:
                outcome = DispatchOutcome(
                    ok=False,
                    status="rejected",
                    reason="uncorrelated_dispatch",
                    ref=ref_str,
                    commands=0,
                )
                self.last_dispatch = outcome
                return outcome
            last_seen = row
            if row.status in DISPATCH_TERMINAL_STATES:
                self.last_dispatch = row
                return row
            if row.status == "unknown":
                outcome = DispatchOutcome(
                    ok=False,
                    status="rejected",
                    reason=row.reason or "not_found",
                    ref=ref_str,
                    commands=0,
                    tick=row.tick,
                )
                self.last_dispatch = outcome
                return outcome
        outcome = DispatchOutcome(
            ok=False,
            status="timeout",
            reason="dispatch_timeout",
            ref=ref_str,
            commands=0,
            tick=last_seen.tick if last_seen is not None else 0,
        )
        self.last_dispatch = outcome
        return outcome

    def _dispatch_correlated(self, payload, *, correlate=True, max_polls=24) -> DispatchOutcome:
        ref = str(payload.get("ref") or self._next_dispatch_ref())
        order_body = dict(payload)
        order_body["ref"] = ref
        order = {"player": self.slot, "angriff": order_body}
        lines = self.send([order])
        text = self.stamped(lines)
        parsed = [row for row in parse_dispatch_results(lines) if row.ref == ref]
        if not parsed and "ANGRIFF" not in text:
            raise NoAnswer("ANGRIFF")
        for row in reversed(parsed):
            if row.status in DISPATCH_TERMINAL_STATES:
                self.last_dispatch = row
                return row
        if "abgelehnt" in text:
            outcome = DispatchOutcome(
                ok=False,
                status="rejected",
                reason="bridge_rejected",
                ref=ref,
                commands=0,
                tick=self.tick or 0,
            )
            self.last_dispatch = outcome
            return outcome
        if correlate:
            return self.await_dispatch(ref, initial_lines=lines, max_polls=max_polls)
        outcome = DispatchOutcome(
            ok=False,
            status="queued",
            reason="pending_dispatch",
            ref=ref,
            commands=0,
            tick=self.tick or 0,
        )
        self.last_dispatch = outcome
        return outcome

    def attack_wall(
        self,
        units,
        tile=None,
        owner=None,
        *,
        exact=True,
        radius=0,
        tile_index=None,
        stance=None,
        correlate=True,
        max_polls=24,
    ) -> DispatchOutcome:
        """Order units/siege to attack an enemy wall tile (`UIT_ATTACK_WALL = 23`).

        When `exact=True` (default), targets the exact `(x, y)` / `tile_index` without silent
        redirection and correlates actual `logik.lua` dispatch outcome (`ok` is True ONLY when
        Lua actually emitted engine commands). Preserves 32-bit terrain indices (`> 65,535`).
        """
        unit_ids = [int(nr) for nr in units]
        if not unit_ids:
            outcome = DispatchOutcome(
                ok=False, status="rejected", reason="no_valid_units", art=23, commands=0
            )
            self.last_dispatch = outcome
            return outcome
        if tile is None and tile_index is None:
            outcome = DispatchOutcome(
                ok=False, status="rejected", reason="missing_wall", art=23, commands=0
            )
            self.last_dispatch = outcome
            return outcome
        wall_spec: dict[str, typing.Any] = {
            "exact": bool(exact),
            "radius": 0 if exact else max(0, int(radius)),
        }
        if tile is not None:
            wall_spec["x"] = int(tile[0])
            wall_spec["y"] = int(tile[1])
        if tile_index is not None:
            wall_spec["tile"] = int(tile_index)
        if owner is not None:
            wall_spec["owner"] = int(owner)
        payload: dict[str, typing.Any] = {"einheiten": unit_ids, "mauer": wall_spec}
        if stance is not None:
            payload["haltung"] = stance
        return self._dispatch_correlated(payload, correlate=correlate, max_polls=max_polls)

    def attack_building(
        self,
        units,
        building_id,
        *,
        target_uid=None,
        target_kind=None,
        stance=None,
        correlate=True,
        max_polls=24,
    ) -> DispatchOutcome:
        """Order units/siege to attack a building (`UIT_ATTACK_BUILDING = 9`) with optional
        dispatch-time UID/kind verification and correlated outcome reporting."""
        unit_ids = [int(nr) for nr in units]
        if not unit_ids:
            outcome = DispatchOutcome(
                ok=False, status="rejected", reason="no_valid_units", art=9, commands=0
            )
            self.last_dispatch = outcome
            return outcome
        payload: dict[str, typing.Any] = {
            "einheiten": unit_ids,
            "gebaeude": int(building_id),
        }
        if target_uid is not None:
            payload["ziel_uid"] = int(target_uid)
        if target_kind is not None:
            payload["ziel_art"] = int(target_kind)
        if stance is not None:
            payload["haltung"] = stance
        return self._dispatch_correlated(payload, correlate=correlate, max_polls=max_polls)

    def construct_siege(
        self,
        units,
        building_id,
        *,
        target_uid=None,
        target_kind=None,
        correlate=None,
        max_polls=24,
    ):
        """Order engineers to construct an own siege tent (`UIT_CONSTRUCT_SIEGE_EQUIPMENT = 15`)
        via `cmd.angriff` with `zelt` (OpenSHC `placeSiegeTentAtAttackAngle.cpp:46-48`).

        When `target_uid`, `target_kind`, or `correlate` is supplied, forwards UID/kind verification
        and returns a correlated `DispatchOutcome` (never reporting `ok=True` when Lua emitted zero
        engine commands). Legacy 2-argument calls keep backwards-compatible payload & `bool` return.
        """
        unit_ids = [int(nr) for nr in units]
        verified = target_uid is not None or target_kind is not None or correlate is not None
        if not unit_ids:
            if not verified:
                return False
            outcome = DispatchOutcome(
                ok=False, status="rejected", reason="no_valid_units", art=15, commands=0
            )
            self.last_dispatch = outcome
            return outcome
        payload: dict[str, typing.Any] = {"einheiten": unit_ids, "zelt": int(building_id)}
        if not verified:
            order = {"player": self.slot, "angriff": payload}
            lines = self.ask(order, "ANGRIFF")
            text = self.stamped(lines)
            parsed = parse_dispatch_results(lines)
            if parsed:
                self.last_dispatch = parsed[-1]
                return bool(parsed[-1].ok)
            return ("eingereiht" in text or "angenommen" in text) and "abgelehnt" not in text
        if target_uid is not None:
            payload["ziel_uid"] = int(target_uid)
        if target_kind is not None:
            payload["ziel_art"] = int(target_kind)
        do_correlate = True if correlate is None else bool(correlate)
        return self._dispatch_correlated(payload, correlate=do_correlate, max_polls=max_polls)

    def man_siege(
        self,
        units,
        engine_unit_id,
        *,
        target_uid=None,
        target_kind=None,
        correlate=None,
        max_polls=24,
    ):
        """Order engineers to man an own siege engine (`UIT_MAN_SIEGE_EQUIPMENT = 16`)
        via `cmd.angriff` with `besetzen` (OpenSHC `UpdateBallista.cpp:197`, `UpdateCatapult.cpp:214`).

        When `target_uid`, `target_kind`, or `correlate` is supplied, forwards UID/kind verification
        and returns a correlated `DispatchOutcome` (never reporting `ok=True` when Lua emitted zero
        engine commands). Legacy 2-argument calls keep backwards-compatible payload & `bool` return.
        """
        unit_ids = [int(nr) for nr in units]
        verified = target_uid is not None or target_kind is not None or correlate is not None
        if not unit_ids:
            if not verified:
                return False
            outcome = DispatchOutcome(
                ok=False, status="rejected", reason="no_valid_units", art=16, commands=0
            )
            self.last_dispatch = outcome
            return outcome
        payload: dict[str, typing.Any] = {
            "einheiten": unit_ids,
            "besetzen": int(engine_unit_id),
        }
        if not verified:
            order = {"player": self.slot, "angriff": payload}
            lines = self.ask(order, "ANGRIFF")
            text = self.stamped(lines)
            parsed = parse_dispatch_results(lines)
            if parsed:
                self.last_dispatch = parsed[-1]
                return bool(parsed[-1].ok)
            return ("eingereiht" in text or "angenommen" in text) and "abgelehnt" not in text
        if target_uid is not None:
            payload["ziel_uid"] = int(target_uid)
        if target_kind is not None:
            payload["ziel_art"] = int(target_kind)
        do_correlate = True if correlate is None else bool(correlate)
        return self._dispatch_correlated(payload, correlate=do_correlate, max_polls=max_polls)

    def targets(self, walks):
        """For each walk (units, tile) the tile nearest to `tile` that the game takes as a destination for the first of the
        units, or None when it takes none within WIDE rings. Asked of the bridge's way test, all walks in one question:
        the rings close by first, and the wide ones for those that found none there. The test puts the unit's own
        destination back when it is done."""
        found, left = [None] * len(walks), range(len(walks))
        for radius in (NEAR, WIDE):
            tiles = {i: rings(walks[i][1], radius) for i in left}
            lines = self.send(
                [
                    {
                        "player": self.slot,
                        "wegtest": {"nr": walks[i][0][0], "punkte": [list(t) for t in tiles[i]]},
                    }
                    for i in left
                ]
            )
            if not any("WEGTEST" in line for line in lines):
                raise NoAnswer("WEGTEST")
            for i in left:
                bits = way_bits(lines, walks[i][0][0]) or ""
                taken = (t for t, bit in zip(tiles[i], bits, strict=False) if bit == "1")
                found[i] = next(taken, None)
            left = [i for i in left if found[i] is None]
            if not left:
                break
        return found

    def look(self, units, fields):
        """(the game's tick, {unit: {field: the number there}}) straight from the game's list of units."""
        at = {(nr, field): UNITS + nr * UNIT_SIZE + field for nr in units for field in fields}
        asked = [GAME_TICK, *at.values()]
        read = read_back(self.send([{"peek": address, "worte": 1} for address in asked]))
        if any(address not in read for address in asked):
            raise NoAnswer("PEEK")
        found = {nr: {field: short(read, at[nr, field]) for field in fields} for nr in units}
        return int.from_bytes(read[GAME_TICK], "little"), found

    def in_the_middle(self, orders):
        """Whom of these an order finds in the middle of something, so that he has to stop first (order): who is to walk and has a unit of
        an enemy as his target, and who is to storm and walks. Not whoever hangs on a wall, for he hears nothing, nor a recruit who
        runs: told to stop he goes home. Who of them is at blows is kept for broken_off()."""
        asked = {nr: what for units, what, _ in orders if what in ("walk", "storm") for nr in units}
        self.at_blows = set()
        if not asked:
            return []
        _, found = self.look(sorted(asked), (SENT_AT, WALKS, STATE))
        self.at_blows = {nr for nr, his in found.items() if his[STATE] == FIGHTS}
        return [
            nr
            for nr, his in found.items()
            if his[STATE] not in (RALLIES, *HANGS)
            and (his[SENT_AT] == AT_A_UNIT if asked[nr] == "walk" else his[WALKS])
        ]

    def broken_off(self, whose, go):
        """The same commands (order), with two for those who are to walk and are at blows with somebody: first the game's own move command
        (AS_A_CLICK), then the direct way. READ in the game's code: only its own command takes a man out of a fight
        (giveTribeMoveInstruction: four times his speed in ticks he strikes nobody), the direct one gives him a goal and nothing
        else (setDestinationForUnit), and with an enemy within two tiles he strikes on at every tick (processMeleeInitiation 0x00549C70).
        The direct way behind it leads him over no wall. Who is held up on his way out later is Press.lead_out()'s."""
        numbers, commands = [], []
        for number, command in zip(whose, go, strict=True):
            order = command["angriff"]
            fights = [nr for nr in order["einheiten"] if nr in self.at_blows]
            if "lauf" not in order or AS_A_CLICK in order or not fights:
                parts = [order]
            else:
                others = [nr for nr in order["einheiten"] if nr not in self.at_blows]
                parts = [{**order, "einheiten": fights, AS_A_CLICK: True}]
                parts += [{**order, "einheiten": units} for units in (fights, others) if units]
            commands += [{**command, "angriff": part} for part in parts]
            numbers += [number] * len(parts)
        return numbers, commands

    def halt(self, units):
        """These stop, and she waits until each of them stands: the game ends the step he is in first. That takes about as many ticks as
        he needs for a tile. The order is the bridge's "angriff" with "halt" (the game's UIT_STOP, 0x00527C80): they are a group
        of their own from then on, without a target. How many ticks that took."""
        order = {"player": self.slot, "angriff": {"einheiten": list(units), "halt": True}}
        if not QUEUED.search(self.stamped(self.send([order]))):
            raise NoAnswer("ANGRIFF")
        begun = stopped = (
            None  # the tick of the first look, and the one at which all of them had heard it
        )
        for _ in range(QUESTIONS):
            tick, found = self.look(units, (SENT_AT, WALKS, STATE, WHO, DYING))
            begun = tick if begun is None else begun
            there = [his for his in found.values() if his[WHO] and not his[DYING]]
            if any(his[SENT_AT] == AT_A_UNIT for his in there):
                continue
            stopped = tick if stopped is None else stopped
            # who is at blows with somebody goes on with it
            walks = any(his[WALKS] and his[STATE] not in (FIGHTS, *HANGS) for his in there)
            if not walks or tick - stopped >= LONGEST_STEP:
                break
        self.stopped = list(units), tick - begun

    def order(self, orders):
        """Her orders for units, all in one list: [(units, what, aim)] - what is "walk" or "run" to a tile, attack a "unit", "storm" - go at
        a unit that stands among walls, a lord -, or attack a "building", each by its number, "dig" the moat marked at a tile or
        "fill" in the one that lies there. Those for siege engines are in engines.py: into a "tent", "man" an engine, "leave" it, shoot
        at the "ground" or a "wall". For each of them, in their order, what became of it (Told); NoAnswer when the bridge did
        not take every one of them into its queue.
        The bridge gives the game one of them a tick. Handed over one by one, each waited for the answer to the one
        before it: the last of six came 20 to 33 ticks after the first at 40 ticks a second (befehle_warten.txt in
        belege/2026-12-26_raubzug) - too late for men who are to be at their houses together.
        A walk goes straight to the nearest tile the game takes (targets). Whoever has been sent at a unit stops first (halt): his group
        keeps it as its target, and as soon as it walks somewhere else the game sends all of them at it again (READ,
        updateTribeCombatStanceBehavior 0x0052A7D0). Until 27.12.2026 she called her men back with the walk alone. Of 1,267 men
        seen on their way in ten records 87 had turned round to whom they had been sent at before (hinausgeworfen_weit.txt in
        belege/2026-12-26_raubzug), and in team probe 67 those of one place ran at the same two archers three times.
        Who is to storm stops first when he walks, and when all of them stand they hear it together. An order that finds a man in the
        middle of a step leads him one tile beside the way the game has found for him, all the way (READ, 0x0053D3D0), and where
        a wall stands on that tile an assassin climbs it (0x00497280). In 18 matches 109 of 429 who heard the order at a lord while
        they walked hung on a wall before him though a way on foot was open, and 2 of 38 who stood (stehend_laufend.txt in
        belege/2026-12-27_klettern/daten/marsch).
        To "run" is for men who were raised and have not been sent at an enemy yet. The game lets them run, and leads them home
        from whatever tile they come to, unless their owner has set the point there where his recruits assemble. The bridge does
        the like (its "halten"): it leads them to that tile again as soon as the game leads them away, until they hear another
        order. It is not queued.
        The "first" walk is for a shooter who was raised: it goes as the game's own move command (AS_A_CLICK), and from it on the
        game no longer leads him back to the post. Tried on 29.12.2026 with assassins; read in the code for the other kinds
        (DD-Berichte/SAI/belege/2026-12-29_probe-rekrut/BEFUND.txt).
        A building is attacked by its number in the game's list (the bridge's "angriff" with "gebaeude": game command
        36, kind 9). Measured 24.12.2026 (team probe 11): the game took the order for three slaves 114 tiles away, and
        they walked to the tiles before its door by themselves. A slave lights the building he attacks.
        A unit is attacked in parts of a few men (in_parts): only so all of them have it as their target."""
        self.stopped = None
        walks = [(units, aim) for units, what, aim in orders if what in TO_A_TILE]
        spots = iter(self.targets(walks) if walks else ())
        told, go, kept, goes = [], [], [], []
        whose = []  # for every command the number of the order it belongs to
        for units, what, aim in orders:
            if what in TO_A_TILE:
                aim = next(spots)
                if aim is None:
                    told.append(Told("no_way"))
                    continue
            goes.append((units, what, aim))
            told.append(Told("queued", aim if what in TO_A_TILE else None))
            if what == "run":
                kept.append({"halten": {"nr": list(units), "x": aim[0], "y": aim[1]}})
                continue
            to, value = AIMS[what], aim if what in (*AT_UNITS, *BY_NUMBER) else list(aim)
            kind = "building" if what == "building" else "unit"
            words = named(self.who.get((kind, aim))) if what in WITH_A_NAME else {}
            for part in in_parts(units) if what in AT_UNITS else [list(units)]:
                go.append({"player": self.slot, "angriff": {"einheiten": part, to: value, **words}})
                if what == "first":
                    go[-1]["angriff"][AS_A_CLICK] = True
                if what == "lord":
                    go[-1]["angriff"][OWN_LORD] = True
                whose.append(len(told) - 1)
        if not go and not kept:
            return told
        first = self.in_the_middle(goes)
        whose, go = self.broken_off(whose, go)
        # an order one of its men has to stop for goes out as a whole when he stands: they set off together. All others at once
        given = list(zip(whose, go, strict=True))
        waits = {at for at, c in given if not set(first).isdisjoint(c["angriff"]["einheiten"])}
        for late in (False, True):
            if late and first:
                self.halt(first)
            part = [(at, c) for at, c in given if (at in waits) == late]
            self._give(told, [] if late else kept, part)
        return told

    def _give(self, told, kept, part):
        """These orders go out together, [(the number of the order in `told`, the command)]: what became of each is told there."""
        whose, go = [at for at, _ in part], [command for _, command in part]
        if not go and not kept:
            return
        straight = [{"laufDirekt": True}] if any("lauf" in c["angriff"] for c in go) else []
        text = self.stamped(self.send(kept + straight + go))
        if len(KEPT.findall(text)) < len(kept):
            raise NoAnswer("HALTEN")
        places = [int(place) for place in QUEUED.findall(text)]
        # Daniel's rule of 11.10.2026 sits in the command channel (selfaware.execution.lordschutz): her own lord goes at no other
        # one without the word that he surely wins (OWN_LORD). An order for him alone is taken out of the list, and the channel names the lord it was against
        barred = {int(lord) for lord in BARRED.findall(text)}
        given = [c for c in go if c["angriff"].get("ziel") not in barred]
        if len(places) != len(given):
            raise NoAnswer("ANGRIFF")
        left = iter(places)
        for at, command in zip(whose, go, strict=True):
            refused = command["angriff"].get("ziel") in barred
            told[at] = Told("refused") if refused else told[at]._replace(place=next(left))

    def let_go(self, units):
        """The bridge keeps none of these at a tile any more."""
        if units:
            self.ask({"halten": {"los": sorted(units)}}, "HALTEN")

    def everything(self, read_file, around=None):
        """Every unit and every building of the map, as the texts of the bridge's two tables (abzug/lagebild.txt and
        abzug/gebaeude.txt). `around` is the tile from which the bridge reckons what her units can walk to.
        An all-knowing look: it is for the record of a match, never for what she decides."""
        look = {"lagebild": True, "fuer": self.slot}
        if around is not None:
            look["von"] = list(around)
        self.ask(look, "LAGEBILD")
        return read_file("lagebild.txt"), read_file("gebaeude.txt")

    def orchards(self, read_file):
        """{(x, y): stage} of every apple tree of the map, read anew (apple_trees)."""
        self.ask({"rohstoffkarte": {"x0": 0, "y0": 0, "x1": 0, "y1": 0}}, "ROHSTOFFKARTE")
        return apple_trees(read_file("baeume.txt"))

    def tree_kinds(self, read_file):
        """(x, y, state, kind) of every tree and shrub of the map, read anew."""
        self.ask({"rohstoffkarte": {"x0": 0, "y0": 0, "x1": 0, "y1": 0}}, "ROHSTOFFKARTE")
        return tree_rows(read_file("baeume.txt"), ("x", "y", "zustand", "art"))

    def tree_list(self, read_file):
        """All trees of the map. The bridge writes them into its folder abzug; read_file returns that file's text."""
        self.ask({"rohstoffkarte": {"x0": 0, "y0": 0, "x1": 0, "y1": 0}}, "ROHSTOFFKARTE")
        text = read_file("baeume.txt")
        self.logs = logs(text)
        return trees(text)


class Goal(typing.NamedTuple):
    """Whom or what a man of hers has been sent at: `what` - "unit" or "building" -, its number, and `past` - whether he leaves
    an enemy who still stands for it. Without that he goes on only when the one he fights has fallen. `to`: the tile where it is,
    for a man who runs there and has not heard yet that he is to strike (RALLIES): he hears it AT_HIM tiles before it, or as
    soon as somebody holds him up. `who`: (uid, kind) of the goal as her brain saw it, None when it does not know them (named)."""

    what: str
    number: int
    past: bool
    to: tuple | None = None
    who: tuple | None = None


class Levy(typing.NamedTuple):
    """Whom her quick hand raises for a place until her brain looks again: up to `number` men of `kind`, at `price` gold each, out of
    the peasants at her fire - but for `leaves` of them, whom the open workplaces get - and with `keeps` gold left. `after`: how
    many it had raised there in all when her brain reckoned that (Press.recruits). `told` is her brain's own note for its log."""

    kind: int
    number: int
    price: int
    leaves: int = 0
    keeps: int = 0
    after: int = 0
    told: object = None


class Raised(typing.NamedTuple):
    """Men the game has taken of an order of her quick hand: in which tick, how many, for which levy, and what it had seen then: her
    gold, the peasants at her fire, and how many the levy still lacked."""

    tick: int
    number: int
    levy: Levy
    gold: int
    fire: int
    missing: int


class Press:
    """Her quick hand: it keeps her men going while her brain thinks, and raises whoever comes to her fire meanwhile (raise_men).

    READ in the game's code (processMeleeInitiation 0x00549C70, giveTribeAnInstruction 0x00527C80): whoever walks and has an enemy
    within two tiles on his level stops and fights him, whatever he has been told, a peasant as well; when that one has
    fallen he stands on until the picture of his blow has run out. After a new order he is deaf to all that for a few ticks
    and gets on by about a tile. So he hears his order again as soon as he is held up, as a human clicks again and again.

    Her brain looks at the match every 40 to 50 ticks when it is fast, and tells here who is out for what (send_out). This hand looks
    only at those, straight in the game's list of units and with one question for all of her places, so that it can do it
    every few ticks; it decides nothing else. It runs beside the brain in a thread of its own (work); `send` must let one
    question through at a time."""

    def __init__(self, send):
        self.send = send
        self.out = {}  # place -> {number of a man: Goal}; her brain puts a whole new table there at every look
        self.held = {}  # number -> (place, Goal): who was held up at the last look
        self.heard = {}  # number -> the tick at which he last heard his order again
        self.looked = None  # the tick of the last look
        self.at_work = {}  # number -> (place, whom he struck at the last look: the one he was sent at)
        self.blows = {}  # place -> {whom they strike: for how many ticks, all of them together} since her brain asked last
        self.again = {}  # place -> {number: how often he has heard his order again since her brain asked last}
        self.unstamped = self.trouble = None  # what ended it, what went wrong: her brain says it
        # place -> {number: tile}: who is to walk to a tile or to wait on it; her brain puts a new table there at every look
        self.stays, self.sending = {}, threading.Lock()
        self.kept = None  # the tick at which it last looked whether they are there
        # place -> {number: the tiles on which he turns on his way out of fire}; her brain puts a new table there at every look
        self.weaves = {}
        self.turned = {}  # number -> (these tiles, how many of them he has been sent to)
        self.anew = (
            set()
        )  # whom her brain has sent somewhere since then: he goes on at the turn nearest to him
        self.wove = None  # the tick at which it last looked how far they are
        self.astray = {}  # number -> (the tile he stands on instead, for how many looks)
        self.kinds = {}  # number -> what kind of unit he was when it first looked whether he is there
        self.somebody, self.over = threading.Event(), False
        self.works = False  # whether its loop runs: without it her brain has to raise her men itself, at its looks
        self.levies = {}  # place -> Levy or None: whom to raise there; her brain puts a new one there at every look
        self.calls = {}  # place -> Raised: its last order to raise men, until the next count shows what the game took of it
        self.raised, self.total = (
            {},
            {},
        )  # place -> [Raised] since her brain asked last; how many it has raised there in all
        self.in_vain = {}  # place -> (her gold, the peasants at her fire) at which the game took nobody
        self.counted, self.books = (
            None,
            threading.Lock(),
        )  # the tick of the last count; for raised and total

    def send_out(self, place, goals):
        """Her brain tells who of this place is out for what, at every look anew."""
        self.out[place] = goals
        self._wake()

    def enlist(self, place, levy):
        """Her brain tells whom to raise for this place from now on, at every look anew; None: nobody."""
        self.levies[place] = levy
        self._wake()

    def stay(self, place, tiles):
        """Her brain tells who of this place is to walk to a tile or to wait on it, {number: tile}, at every look anew: they stay
        together."""
        with self.sending:
            self.stays[place] = dict(tiles)
        self._wake()

    def weave(self, place, turns):
        """Her brain tells who of this place leaves under fire and on which tiles he turns, {number: tiles}, at every look anew."""
        with self.sending:
            self.weaves[place] = {nr: tuple(map(tuple, tiles)) for nr, tiles in turns.items()}
        self._wake()

    def let_be(self, place, units):
        """Before her brain gives these of a place other orders: once this has returned, no order of this hand reaches them after those.
        Nobody of the place waits on a tile, and these are out for nothing any more, until her brain tells it anew at the end of
        its look. Until 28.12.2026 it took back the tiles alone: whom she called back from a lord and who had been held up at the
        last look, he heard behind that call that he was to go at the lord. In 40 of 40 calls back played with a stand-in for the
        game somebody did (repro1_attack_after_walk.py in belege/2026-12-27_klicken/pruefer14)."""
        with self.sending:
            self.stays[place] = {}
            turns = self.weaves.get(place, {})
            self.weaves[place] = {nr: tiles for nr, tiles in turns.items() if nr not in units}
            self.anew.update(nr for nr in units if nr in turns)
            goals = self.out.get(place, {})
            self.out[place] = {nr: goal for nr, goal in goals.items() if nr not in units}
        self._wake()

    def _wake(self):
        """Its loop sleeps while nobody is out, nobody waits anywhere and nobody is to be raised."""
        if any(any(those.values()) for those in (self.out, self.levies, self.stays, self.weaves)):
            self.somebody.set()
        else:
            self.somebody.clear()

    def recruits(self, place):
        """([Raised] since it was asked last, how many it has raised there in all): for her brain's books, before it gives the next
        levy."""
        with self.books:
            return self.raised.pop(place, []), self.total.get(place, 0)

    def told(self, place):
        """{number: how often he has heard his order again} since it was asked last, for the record of the match."""
        return self.again.pop(place, {})

    def struck(self, place):
        """{the number of whom her men of this place strike: for how many ticks, all of them together} since it was asked last. Her brain
        sees them every 50 to 300 ticks only, and in the last ones of a storm most of them fall: in probe 43 (27.12.2026) it thought
        that all 270,000 health of a lord were gone when he had 56,000 left, and sent five men where it took twenty
        (belege/2026-12-26_raubzug/lord_geglaubt.txt)."""
        with self.books:
            return self.blows.pop(place, {})

    def _count_blows(self, before, since):
        """Who struck at both looks did so all the time between them, who did at one of them for half of it."""
        if not 0 < since <= STEADY:
            return
        with self.books:
            for place, foe in [*before.values(), *self.at_work.values()]:
                there = self.blows.setdefault(place, {})
                there[foe] = there.get(foe, 0) + since / 2

    def turn(self, tick):
        """One question to the game: the order again for whom the last look found held up, and a look at everybody who is out."""
        with self.sending:  # nobody whom her brain is just giving another order (let_be)
            told = self._again(tick)
        if told:
            self._held_up(tick, *told)

    def _again(self, tick):
        """(who is out, the ticks since the last look, what the game shows of them) after that one question; None when nobody is out."""
        since = 0 if self.looked is None else tick - self.looked
        self.looked = tick
        men = {
            nr: (place, goal)
            for place, goals in list(self.out.items())
            for nr, goal in goals.items()
        }
        groups = {}
        for nr, goal in self.held.items():
            if men.get(nr) == goal:  # he may have fallen or have been sent elsewhere since
                groups.setdefault(goal, []).append(nr)
        self.heard = {nr: at for nr, at in self.heard.items() if nr in men}
        self.held, go = {}, []
        for (place, goal), units in groups.items():
            for part in in_parts(units) if goal.what == "unit" else [units]:
                order = {"einheiten": part, AIMS[goal.what]: goal.number, **named(goal.who)}
                go.append({"player": place, "angriff": order})
        for nr, (_place, goal) in men.items():
            at = UNITS + nr * UNIT_SIZE
            go.append({"peek": at + WHO, "worte": 3})
            go += [{"peek": at + field, "worte": 1} for field in (DYING, STATE, STRIKES_AT)]
            if goal.to is not None:
                go.append({"peek": at + PLACE, "worte": 1})
        if not go:
            return None
        lines = self.send(go)
        if any(UNSTAMPED in line for line in lines):
            raise NotStamped(" ".join(lines))
        for (place, _goal), units in groups.items():
            count = self.again.setdefault(place, {})
            for nr in units:
                self.heard[nr], count[nr] = tick, count.get(nr, 0) + 1
        return men, since, read_back(lines)

    def _held_up(self, tick, men, since, read):
        """Who of these is held up now, and who strikes the one he was sent at."""
        before, self.at_work = self.at_work, {}
        for nr, (place, goal) in men.items():
            at = UNITS + nr * UNIT_SIZE
            fields = (WHO, DYING, STATE, STRIKES_AT) + ((PLACE,) if goal.to is not None else ())
            if any(at + field not in read for field in fields):
                raise NoAnswer("PEEK")
            hers = short(read, at + WHO) and short(read, at + WHO, OWNER - WHO) == place
            if not hers or short(read, at + DYING):
                continue
            state, foe = short(read, at + STATE), short(read, at + STRIKES_AT)
            if goal.to is not None and nr not in self.heard:
                here = [short(read, at + PLACE, byte) // EIGHTHS for byte in (0, 2)]
                if state != RALLIES or distance(here, goal.to) <= AT_HIM:
                    self.held[nr] = place, goal
                continue
            if state != FIGHTS:
                continue
            at_work = goal.what == "unit" and foe == goal.number
            if at_work:
                self.at_work[nr] = place, foe
            if at_work or (foe and not goal.past) or tick - self.heard.get(nr, -EVERY) < EVERY:
                continue
            self.held[nr] = place, goal
        self._count_blows(before, since)

    def keep_together(self, tick):
        """Whoever stands on another tile than the one he is to share with others hears the order to walk there again.

        READ in the game's code: a man who has nothing to do goes through a row of pictures, 174 to 264 ticks long. When it is over,
        everybody who is not the first on his tile is sent to a free one near it (UpdateAssassin 0x005744D0, moveToFreeTileNearby
        0x0054C610). By the bridge's order a man walks as somebody who has nothing to do: his row runs on under way, and he is sent
        aside at any time. In ten matches of 27.12.2026 that happened to 66 of 1,267 men she had just sent somewhere, and of two
        who stood on one tile she had sent them to one was gone after 55 to 275 ticks (hinausgeworfen_teile.txt and entstacken.txt in
        belege/2026-12-26_raubzug).
        So she tells him again as soon as he stands, as a human clicks again (docs/FAIRNESS.md, R1 and R5); a look and a step later he is
        back. Nothing is written into the game (R2). Who walks is let go to the end of his step or his way first: in the middle of a
        step an order leads him one tile beside it (Hands.order). Who is to go there already may wait for those before him to
        set off, and hears it only when he has not moved since the last look. Who does not get there hears it less and less often."""
        self.kept, before, self.astray = tick, self.astray, {}
        men = {
            nr: (place, tuple(tile))
            for place, tiles in list(self.stays.items())
            for nr, tile in tiles.items()
        }
        self.kinds = {nr: kind for nr, kind in self.kinds.items() if nr in men}
        if not men:
            return
        go = []
        for nr in men:
            at = UNITS + nr * UNIT_SIZE
            go += [{"peek": at + WHO, "worte": 3}, {"peek": at + TILE, "worte": 2}]
            go += [{"peek": at + field, "worte": 1} for field in (DYING, STATE, WALKS)]
        read, back = read_back(self.send(go)), {}
        if any(one["peek"] not in read for one in go):
            raise NoAnswer("PEEK")
        for nr, (place, tile) in men.items():
            at = UNITS + nr * UNIT_SIZE
            hers = short(read, at + WHO) and short(read, at + WHO, OWNER - WHO) == place
            if not hers or short(read, at + DYING) or short(read, at + WALKS):
                continue
            kind = short(read, at + WHO, KIND - WHO)
            if self.kinds.setdefault(nr, kind) != kind:
                continue  # that one has fallen, and his number has gone to another one of hers
            x, y, *goes = (short(read, at + TILE, byte) for byte in (0, 2, 4, 6))
            here = x, y
            if here == tile or short(read, at + STATE) not in FREE:
                continue
            stood, looks = before.get(nr, (None, 0))
            looks = looks + 1 if stood == here else 1
            self.astray[nr] = here, looks
            # at the first of these looks, the second, the fourth, the eighth
            if looks & (looks - 1) == 0 and (looks > 1 or tuple(goes) != tile):
                back.setdefault((place, tile), []).append(nr)
        with self.sending:  # nobody whom her brain is just giving another order
            go = []
            for (place, tile), units in back.items():
                still = [nr for nr in units if tuple(self.stays.get(place, {}).get(nr, ())) == tile]
                if still:
                    order = {"einheiten": still, "lauf": list(tile)}
                    go.append({"player": place, "angriff": order})
            lines = self.send([{"laufDirekt": True}, *go]) if go else []
        if any(UNSTAMPED in line for line in lines):
            raise NotStamped(" ".join(lines))

    def raise_men(self, tick):
        """Whoever has come to her fires since the last count, for every place with a levy: one question how many sit there and what
        gold she has, and the order to raise them right after it.

        READ in the game's code: a new peasant walks to the fire and stretches there for some 150 ticks before he can be raised
        (UpdatePeasant 0x0053EAA0, states 4 and 5), and at the next hand-out of work, once in 200 ticks, he goes to a workplace. In the
        first 1500 ticks of the probes 25, 36 and 37 (27.12.2026) her brain raised 12 to 23 men at its looks; it never lacked
        gold for more, only peasants (belege/2026-12-26_raubzug/was_das_anwerben_bremst.txt)."""
        self.counted = tick
        places = sorted(
            {place for place, levy in list(self.levies.items()) if levy} | {*self.calls}
        )
        if not places:
            return
        go = [{"peek": GAME_TICK, "worte": 1}]
        for place in places:
            record = PLACES + place * PLACE_SIZE
            go += [{"peek": record + field, "worte": 1} for field in (AT_FIRE, GOLD)]
        read = {
            int(address, 16): peeked(words)[0]
            for line in self.send(go)
            for address, words in PEEKED.findall(line)
        }
        if len(read) < len(go):
            raise NoAnswer("PEEK")
        now, orders = read[GAME_TICK], []
        for place in places:
            fire, gold = (read[PLACES + place * PLACE_SIZE + field] for field in (AT_FIRE, GOLD))
            call = self.calls.get(place)
            if call:
                if 0 <= now - call.tick < WORKED_OFF:
                    continue
                self._booked(place, self.calls.pop(place), now, gold, fire)
            levy = self.levies.get(place)
            if not levy or self.in_vain.get(place) == (gold, fire):
                continue
            missing = levy.number - (self.total.get(place, 0) - levy.after)
            number = min(
                AT_ONCE, missing, fire - levy.leaves, (gold - levy.keeps) // max(1, levy.price)
            )
            if number > 0:
                self.calls[place] = Raised(now, number, levy, gold, fire, missing)
                order = {"player": place, "werbe": {"typ": levy.kind, "gebaeude": 0}}
                orders += [dict(order) for _ in range(number)]
        if orders:
            lines = self.send(orders)
            if any(UNSTAMPED in line for line in lines):
                raise NotStamped(" ".join(lines))

    def _booked(self, place, call, now, gold, fire):
        """What the game has taken of this order, from her gold and from the peasants gone from her fire, whichever says more. After a
        load of an earlier match nobody can tell."""
        paid = round((call.gold - gold) / max(1, call.levy.price))
        taken = min(call.number, max(0, paid, call.fire - fire)) if now >= call.tick else 0
        self.in_vain.pop(place, None)
        if not taken:
            self.in_vain[place] = gold, fire
            return
        with self.books:
            self.raised.setdefault(place, []).append(call._replace(number=taken))
            self.total[place] = self.total.get(place, 0) + taken

    def lead_out(self, tick):
        """Whoever leaves under fire is sent to the tile of his next turn as soon as he is one tile before this one: the game reads a new
        goal in the middle of a tile, and who hears it later stands until then (Ergebnis_Ausweichen.md, 08.11.2026). Once each, unless
        he stands: so no more orders go out than there are turns.
        Whoever is at blows on his way out is taken out of it, as often as somebody holds him up (Hands.broken_off): called back from
        right before a lord on 29.12.2026, 14 men came to blows only then, heard nothing more, and stood there until most of them had
        fallen (belege/2026-12-29_partie-zickzack, am_lord_zurueckgerufen.txt)."""
        self.wove, go, fights = tick, [], set()
        with self.sending:
            anew, self.anew = self.anew, set()
        men = {
            nr: (place, tiles)
            for place, those in list(self.weaves.items())
            for nr, tiles in those.items()
            if tiles
        }
        self.turned = {
            nr: one
            for nr, one in self.turned.items()
            if nr in men and men[nr][1] == one[0] and nr not in anew
        }
        for nr in men:
            at = UNITS + nr * UNIT_SIZE
            go += [{"peek": at + WHO, "worte": 3}, {"peek": at + TILE, "worte": 2}]
            go += [{"peek": at + field, "worte": 1} for field in (DYING, STATE, WALKS)]
        if not go:
            return
        read, next_ones = read_back(self.send(go)), {}
        if any(one["peek"] not in read for one in go):
            raise NoAnswer("PEEK")
        for nr, (place, tiles) in men.items():
            at = UNITS + nr * UNIT_SIZE
            hers = short(read, at + WHO) and short(read, at + WHO, OWNER - WHO) == place
            held = short(read, at + STATE) == FIGHTS
            if not hers or short(read, at + DYING) or not (held or short(read, at + STATE) in FREE):
                continue
            x, y, *goes = (short(read, at + TILE, byte) for byte in (0, 2, 4, 6))
            told = self.turned.get(nr, (tiles, None))[1]
            if held:
                fights.add(nr)
                told = None
            if told is None:
                # He may be on his way for long: her brain has sent him straight on, and that order leads him past his turns. Until
                # 29.12.2026 he was waited for at the turn told last, and turned no more (ucp3_2324.log, tick 2353)
                told = min(range(len(tiles)), key=lambda n: (distance((x, y), tiles[n]), -n))
                told += distance((x, y), tiles[told]) <= 1
            elif told and distance((x, y), tiles[told - 1]) > 1:
                if short(read, at + WALKS) or tuple(goes) == tiles[told - 1]:
                    continue  # he is on his way to it
                told -= 1
            if told < len(tiles):
                self.turned[nr] = tiles, told + 1
                next_ones.setdefault((place, tiles[told]), []).append(nr)
        with self.sending:  # nobody whom her brain is just giving another order
            go = []
            for (place, tile), units in next_ones.items():
                still = [nr for nr in units if nr in self.weaves.get(place, {})]
                if still:
                    order = {"einheiten": still, "lauf": list(tile)}
                    held = [nr for nr in still if nr in fights]
                    if held:
                        away = {**order, "einheiten": held, AS_A_CLICK: True}
                        go.append({"player": place, "angriff": away})
                    go.append({"player": place, "angriff": order})
            lines = self.send([{"laufDirekt": True}, *go]) if go else []
        if any(UNSTAMPED in line for line in lines):
            raise NotStamped(" ".join(lines))

    def bends(self, view):
        """The tick of this view when it is time to look how far those are who leave under fire, else None."""
        return self._time(view, any(self.weaves.values()), self.wove, EVERY // 2)

    def counts(self, view):
        """The tick of this view when it is time to count the peasants at her fires again, else None."""
        return self._time(view, self.calls or any(self.levies.values()), self.counted, COUNTS)

    def parts(self, view):
        """The tick of this view when it is time to look whether those who share a tile are there, else None."""
        return self._time(view, any(self.stays.values()), self.kept, ASIDE)

    @staticmethod
    def _time(view, wanted, last, every):
        """The tick of this view of a match when something she wants comes round again: `every` so many ticks, `last` at that one."""
        if not wanted or view is None or view.get("view") != MATCH_VIEW:
            return None
        since = None if last is None else view["tick"] - last
        # a tick before the last one is another match, or a saved game that was loaded
        return view["tick"] if since is None or since < 0 or since >= every else None

    def due(self, view):
        """The tick of this view when it is time for a question, else None: in a match, at once when somebody is held up, else
        when it has gone on far enough since the last look."""
        if view is None or view.get("view") != MATCH_VIEW:
            return None
        tick = view["tick"]
        since = None if self.looked is None else tick - self.looked
        # a tick before the last look is another match, or a saved game that was loaded
        soon = since is None or since < 0 or since >= EVERY // 2
        return tick if soon or (self.held and since) else None

    def work(self, next_view):
        """The loop of her quick hand, for a thread of its own, until close(). `next_view()` sleeps until the eye shows something new
        and gives it, or None. While nobody is out and nobody to be raised it sleeps. When a question goes wrong nobody hears
        anything again and nobody is raised until her brain has looked once more; a command without her place as its sender ends it."""
        self.works = True
        try:
            while self.somebody.wait() and not self.over:
                view = next_view()
                try:
                    for due, turn in (
                        (self.due, self.turn),
                        (self.counts, self.raise_men),
                        (self.parts, self.keep_together),
                        (self.bends, self.lead_out),
                    ):
                        tick = due(view)
                        if tick is not None:
                            turn(tick)
                except NotStamped as error:
                    self.unstamped = str(error)
                    return
                except Exception as error:  # her brain says it and goes on without this hand
                    self.trouble = "%s: %s" % (type(error).__name__, error)
                    self.out, self.held, self.levies, self.calls = {}, {}, {}, {}
                    self.stays, self.weaves = {}, {}
                    self.somebody.clear()
        finally:
            self.works = False

    def close(self):
        """Ends work()."""
        self.over = True
        self.somebody.set()
