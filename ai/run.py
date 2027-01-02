"""Start SamurAI and let her play.

Daniel 22.12.2026: "ein kleiner test im spiel ob ich selbstaendig ohne deine hilfe die samurai starten kann und sie kann
schon selbstaendig spiele und ich kann gegen sie spielen".

    py -3.11 ai/run.py                   starts the game if it is not running, then plays every skirmish she is chosen in
                                         - every place that shows SamurAI, as Daniel's ally or on the other side
    py -3.11 ai/run.py --attach          never starts the game
    py -3.11 ai/run.py --slot 2          she plays place 2 of the match that runs or is loaded - also a place that
                                         another computer player or a human played before
    py -3.11 ai/run.py --also 1          she plays every place that shows SamurAI and place 1 as well - for a probe
                                         match in which nobody sits on the human's place
    py -3.11 ai/run.py --aside 1         nobody goes at place 1 and nobody defends it - for a match its human only looks
                                         on at
    py -3.11 ai/run.py --instance NAME   another game than the base game (a name from VillageStudio/lib/instanzen.json)

Which game: --instance, else the instance in SHC_INSTANZ, else the base game "vanilla" (Daniel 20.12.2026: tests in the
base game). Before she starts or changes anything in a game she looks whether its bridge knows every command her hands
send and loads the eye; in a match she does not act when the eye and the game's own list disagree (#371).

Coming into a match (Daniel 24.12.2026: "es soll übernehmen können egal welches spiel geladne wird", #370): a fresh
match, a loaded one, one that ran before this window opened - always the same way. First the match's record: the game
marks a match with the second it was started and a saved game keeps that mark, so she finds the record of exactly this
match and goes on in it; without one she says so and starts from what stands. Then her place: the one named with
--slot, else the one that shows SamurAI, else the computer player's place the record names. Before she writes anything
she looks whether her keep stands in the game's own list. A computer place becomes hers by two writes, its human entry
and its AI type (ai/hands/hands.py says what each does). A load takes the entry away; the eye in the game puts it back
in the same tick, for the seats named in the bridge's seats.txt - an order this program writes and holds open while it
runs. A place she held that no starter keeps gets its built-in computer player back from the eye.

Her opening (Daniel 25.12.2026: move the stockpile in the first tick, then market, houses and woodcutters, a good ten
of them): before she builds anything she divides the ground around her keep (ai/brain/ground.py)
and moves her stockpile to where wood, stone and iron bring most (divide, moving). Then come the buildings of growth.py's
OPENING, as many in one go as her wood pays for, and what they lack she buys with the gold she starts with (build,
stock_up). In a castle that is under way she moves nothing.

How she plays: the eye in the game (ai/eye) writes a view every game tick. For each view her brain (ai/brain) puts one
picture together (situation.py: her castle, her allies and enemies by the teams, where every unit of the map stands)
and decides from it: the next building or none (economy.py over growth.py), the tax and the rations, whom to recruit
and what her fighters do (army.py: guard, defend her keep, help an ally, march and attack). The hands
(ai/hands/hands.py) send the commands through the bridge. A build counts only when the eye shows it, and a recruit
when her gold shows it; until then no second order goes out. Her fighters get an order only when it changes.

She sleeps until Windows reports a change in the game's folder or the game ends; this file sets no time of its own. Two
times from elsewhere act on her:
- the command channel (selfaware.game.ucp.shc, older code) gives up on an answer after its own cap. A command without an
  answer is not taken as an empty answer: she asks again at the next view. Only a wide place search that stays without
  an answer leaves that building out for the match, because asking again would run the same long search in the game.
- an order the eye does not confirm in time counts as failed, and she takes the next place. That limit is Daniel's
  decision: src/selfaware/limits.py, BUILD_ORDER_TICKS. Without that entry an order stays open.

She writes down every match (Daniel 24.12.2026: "Sie sollte immer mitschreiben"): one record per match in
data/research/matches, English only - the game and its balance, the places, every decision with the numbers it rests
on, what the game answered and whether the eye confirmed it (ai/record/record.py). As often as
src/selfaware/limits.py says (SNAPSHOT_TICKS, Daniel's to decide: at every tick she sees) she writes the list of every
unit and building of the map into a file next to the record - for the statistics, marked as all-knowing, and not looked
at for her play. Her lines in this window stay German; they are for Daniel to read.

Her castle so far: a wall around her granary with killing pits at its corners (fortify). What she does not do
yet: towers, gatehouses, stairs and moats (tried in the game on 25.12.2026, not built into her brain), siege
engines.
"""

import atexit
import contextlib
import copy
import ctypes
import datetime
import hashlib
import importlib.util
import inspect
import io
import json
import math
import os
import subprocess
import sys
import threading
import time
import uuid
from ctypes import wintypes

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
os.environ.setdefault("SHC_INSTANZ", "vanilla")
sys.path.insert(0, os.path.join(REPO, "src"))

from selfaware.game.ucp.shared_file import (  # noqa: E402 - after the path to it is known
    GENERIC_READ,
    Rewritten,
    kernel,
)


def building_names(say, page=None):
    """The game's German building names by type, from the lexicon (ai/eye/eye_page.py). {} when the game's German
    texts cannot be read on this machine: her lines then carry the German names of the building table and not the
    lexicon's English ones. On Daniel's laptop the lexicon reads the German texts from the Team-Liga game, which is
    not installed there - her lines said "Hovel", "Apple farm" and "Ox tether" (team probes 15 to 27, 25.12.2026)."""
    try:
        page = page or load("eye_page", "ai", "eye", "eye_page.py")
        if not page.german_texts():
            say(
                "Die deutschen Texte des Spiels kann ich auf diesem Rechner nicht lesen. Gebäude heißen in meinen "
                "Zeilen wie in der Gebäudetabelle."
            )
            return {}
        return page.names()[1]
    except (
        Exception
    ) as error:  # the lexicon is missing: she plays, the lines show the table's names
        say(
            "Die deutschen Gebäudenamen fehlen (%s). Es stehen die Namen aus der Gebäudetabelle da."
            % error
        )
        return {}


def load(name, *parts):
    existing = sys.modules.get(name)
    if existing is not None:
        return existing
    spec = importlib.util.spec_from_file_location(name, os.path.join(REPO, *parts))
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        if sys.modules.get(name) is module:
            del sys.modules[name]
        raise
    return module


_ACCEPTS_KWARG_CACHE: dict[tuple[int, str], tuple[object, bool]] = {}


def _accepts_kwarg(fn, name):
    """True when `fn` accepts keyword argument `name` (or **kwargs)."""
    target = getattr(fn, "__func__", fn)
    key = (id(target), name)
    hit = _ACCEPTS_KWARG_CACHE.get(key)
    if hit is not None and hit[0] is target:
        return hit[1]
    try:
        params = inspect.signature(target).parameters
    except (TypeError, ValueError):
        res = False
    else:
        res = name in params or any(
            p.kind == inspect.Parameter.VAR_KEYWORD for p in params.values()
        )
    if len(_ACCEPTS_KWARG_CACHE) > 2048:
        _ACCEPTS_KWARG_CACHE.clear()
    _ACCEPTS_KWARG_CACHE[key] = (target, res)
    return res


if REPO not in sys.path:
    sys.path.insert(0, REPO)

import ai.corpus as corpus  # noqa: E402 - after REPO is on sys.path

hands = load("samurai_hands", "ai", "hands", "hands.py")
wire = load("samurai_wire", "ai", "hands", "wire.py")
economy = load("samurai_economy", "ai", "brain", "economy.py")
growth = economy.growth
situation = load("samurai_situation", "ai", "brain", "situation.py")
army = load("samurai_army", "ai", "brain", "army.py")
raid = army.raid
roads = load("samurai_roads", "ai", "brain", "roads.py")
layout = load("samurai_layout", "ai", "brain", "layout.py")
forest = load("samurai_forest", "ai", "brain", "forest.py")
castle = load("samurai_castle", "ai", "brain", "castle.py")
mason = load("samurai_mason", "ai", "brain", "mason.py")
ditch = load("samurai_ditch", "ai", "brain", "ditch.py")
ground = load("samurai_ground", "ai", "brain", "ground.py")
works = economy.works
shops = load("samurai_shops", "ai", "brain", "shops.py")
ledger = load("samurai_ledger", "ai", "brain", "ledger.py")
tactics = load("samurai_tactics", "ai", "brain", "tactics.py")
watch = situation.watch
record = load("samurai_record", "ai", "record", "record.py")
taught = load("samurai_memory", "ai", "record", "memory.py")
yield_memory = load("samurai_yield_memory", "ai", "record", "yield_memory.py")

_VANILLA_BALANCE_FP = corpus.balance_fingerprint(corpus.VANILLA)
_VANILLA_PHYSICS_FP = corpus.physics_fingerprint(corpus.VANILLA)
_VANILLA_CANONICAL_KEY = economy.canonical_prior_key(corpus.VANILLA)
_YIELD_MEM_LOCK = threading.Lock()
ENGINEERS_GUILD = "BT_ENGINEERSGUILD"

MATCHES = os.path.join(
    REPO, "data", "research", "matches"
)  # one record per match (ai/record/record.py)
LEARNED = os.path.join(
    REPO, "data", "research", "lernen"
)  # what all her matches have taught (ai/record/memory.py)
SAMURAI = 17  # source: measured 22.12.2026, probe 1 - the eye shows aiType 17 on the abbot's place, which is SamurAI's
HER_COMPUTER = (
    SAMURAI - 1
)  # source: measured 24.12.2026 - the Rat read aiType 2 and computer player (currentAI) 1; hers by the same rule
# what an order for her units goes at, for hands.order; the verbs not named here are walks to a tile
WHAT = {
    "attack": "unit",
    "attack_building": "building",
    "attack_ground": "attack_ground",
    "burn": "building",
    "raze": "building",
    "dig": "dig",
    "fill": "fill",
}
# the parts of her council in which something may go wrong (army.Council._part)
PARTS = {
    "strike": "Schlag",
    "raid": "Raubzug",
    "moat": "Graben",
    "way home": "Heimweg",
    "lord": "Lord",
}
LORD_LINES = {
    "lord_fights": (
        "Takt %(tick)d: Ihr Lord geht selbst hinunter gegen die Kämpfer von Platz %(place)d an ihrer Burg. Er hat %(health)d "
        "Prozent seines Lebens. Nach ihrer Rechnung behält er mindestens die Hälfte, auch wenn es schlecht läuft."
    ),
    "lord_returns": (
        "Takt %(tick)d: Ihr Lord geht zurück auf den Bergfried. Er hat noch %(health)d Prozent seines Lebens."
    ),
}
# why her men leave a storm before it is over (strike.Press.why)
BREAKS_OFF = {
    None: "Weiterzugehen kostet mehr, als es bringt.",
    "moved": "Er steht jetzt woanders. Sie suchen den Weg zu ihm neu.",
    "stuck": "Sie kommen nicht an ihn heran.",
    "walled": "Er hat ihren Weg zugemauert, und kein anderer lohnt sich gerade.",
}
TURNS = {  # why they choose another way to a lord while they are on it (ai/brain/strike.py, _regather)
    "walled": "Platz %d hat ihren Weg zugemauert.",
    "seen": "Platz %d hat die ersten von ihnen entdeckt, bevor die anderen da sind.",
    "costs": "So geradeaus wird es bei Platz %d zu teuer.",
}
# What raids have cost her within so many ticks, three game months, says what they cost her from now on (Player.threat).
RAIDS_COUNT = 2400  # source: own choice SAI 27.12.2026, not measured - Daniel's to decide
SLOW_LOOK = 0.5  # source: own choice SAI 26.12.2026 - seconds: a look that took her so long is written down (slow)
# source: own choice SAI 26.12.2026, not measured - Daniel's to decide: ticks after which she looks at her fighters again while
# she is at work on a castle. Without such work the lists of a place lay 32 to 38 ticks apart (middle of each match,
# belege/2026-12-26_raubzug/blinde_zeit.txt), so that a look without much work is not interrupted
GLANCE = 40
# So much of the time her looks at her fighters took does her castle get before the next one, while men of hers go at an enemy's lord:
# a quarter. source: own choice SAI 27.12.2026 - Daniel's to decide. In the storms of the team probes 54 and 55 (27.12.2026) there lay 90
# and 139 ticks between two of her looks in the middle, 511 and 647 at most; with this it was 38 to 70 in the probes 57 to 60, and 306 in
# probe 61, where she looked only seven times (belege/2026-12-26_raubzug/blicke_im_sturm.txt)
IN_A_STORM = 0.25
SLOW_PART = 0.05  # source: own choice SAI 26.12.2026 - with the parts of it that took so long
SEATS = "seats.txt"  # next to the bridge; the same file ai/eye/eye.lua reads (SEATS there)
RECRUIT_SHOWN_WITHIN = (
    64  # source: measured 24.12.2026, team probes 2 to 7 (BEFEHLE.md section 7) - the eye shows a
)
# recruit 32 to 64 ticks after the command
BACK_OFF = 2  # source: own choice SAI 24.12.2026, not measured - after each list of everything that could not be had she lets twice as many views pass before she asks again
GENERIC_WRITE = 0x40000000  # source: WinNT.h GENERIC_WRITE
SHARE_READ = 0x1  # source: WinNT.h FILE_SHARE_READ
CREATE_ALWAYS = 2  # source: fileapi.h CREATE_ALWAYS
MATCH_VIEW = 14  # source: selfaware.game.ucp.shc IN_PARTIE; the bridge's state showed view 14 in every probe match
KEEPS = (
    40,
    41,
    42,
)  # source: shc-lexicon building_types.json, the types of M_MAPPER_KEEP1, KEEP2 and KEEP3
PLAN = (
    (
        growth.HUT,
        growth.GRANARY,
        growth.APPLE_FARM,
        growth.HOVEL,
        economy.POST,
        economy.MARKET,
    )
    + tuple(code for code in works.WORKS if code not in (growth.HUT, growth.APPLE_FARM))
    + (works.ARMOURY,)
)  # every building she can build: its type and its cost are asked of the game
STOCKPILE = (
    "BT_STOCKPILE"  # VillageStudio/lib/gebaeude.json, "laufzeitName" of the entry with mapper 52
)
FARMS = (
    growth.APPLE_FARM,
    works.DAIRY_FARM,
    works.WHEAT_FARM,
    works.HOP_FARM,
)  # a farm's door lies inside its own field
AT_THE_STOCKPILE = (
    works.WHEAT_FARM,
    works.HOP_FARM,
    works.MILL,
    works.BAKERY,
    works.BREWERY,
    works.FLETCHER,
    works.POLETURNER,
    works.BLACKSMITH,
    works.ARMOURER,
    works.TANNER,
    works.ARMOURY,
)  # what is worked up from her stockpile, or carried into it: the shorter the way, the more of it
IN_USE = (
    AT_THE_STOCKPILE
    + (
        works.QUARRY,
        works.IRON_MINE,
        works.OX_TETHER,
        growth.HUT,
    )
)  # what works from her stockpile or into it: with one of them standing she leaves the stockpile where it is (divide)
IN_THE_YARD = IN_USE + (STOCKPILE,)  # what may stand on the ground kept around her
# stockpile (ground.yard)
WORKSHOPS = {
    works.FLETCHER: works.BOWS,
    works.POLETURNER: works.SPEARS,
}  # the workshops that stand in blocks around her stockpile (ai/brain/shops.py) -> the ware their chain is named by
IN_BLOCKS = (*WORKSHOPS, works.ARMOURY)
ORE_FREE = 2  # source: own choice SAI 26.12.2026, not measured - Daniel's to decide: so many tiles around stone and iron
# ore stay free of workshops, for her quarries and mines
TOLD_BY = 10  # source: own choice SAI 26.12.2026, not measured - Daniel's to decide: once her workshops should have brought
# so many pieces in her last RECENT months, what did come in says how much of her reckoning she believes (delivered)
STONE_PILE = (
    21  # source: shc-lexicon building_types.json, seen beside every quarry of 25.12.2026 (belege/
)
# 2026-12-25_eroeffnung/joch_am_haufen.txt) - the pile a quarry's stone lies on until an ox fetches it
GROUND_WARES = (
    works.STONE,
    works.IRON,
    works.FRUIT,
)  # sold as they are: her ground is divided by their price
LEFT_BEHIND = 40  # source: own choice SAI 25.12.2026, not measured - Daniel's to decide: what lies in her stockpile is
# lost when she tears it down. The gold ten pieces of wood cost at the market: with more in it she builds first
FOE_NEAR = 15  # source: the game's rule for the mouse (isEnemyTooClose 0x004A15B0, read 25.12.2026): no building is
# torn down with an enemy within 15 tiles of it. The order itself does not look, so she does
LOOKS = 5  # source: own choice SAI 25.12.2026, not measured - so often she asks in one view whether the old stockpile
# is gone, or whether what she has just ordered stands. The game takes a building away the tick after it has carried
# the order out, and a question takes about two ticks
ROUNDS = 3  # source: own choice SAI 26.12.2026, not measured - so often she builds in one view while her stockpile is
# to move: in the 40 ticks of the first round ten more pieces of wood have come in
PURPOSE_OF = {
    "worth": "income",
    "trial": "trial",
    "food": "food",
    "wood": "wood",
}  # why her reckoning named a workplace (ai/brain/works.py, choose) -> the purpose in her record
SOURCES = {
    works.FRUIT: works.APPLE_FARM,
    works.IRON: works.IRON_MINE,
    works.STONE: works.QUARRY,
}  # the chains whose workplaces bring by their way to the store, and the workplace that makes the ware: ai/brain/ground.py has
# what was measured of each. Of a woodcutter forest.py reckons it
RECENT = 3  # source: own choice SAI 25.12.2026, not measured - Daniel's to decide: the month ends of a chain her
# reckoning looks back on
COMFORTS = (
    economy.INN,
    economy.CHAPEL,
)  # what she builds for popularity, where the game's table has it
SAFETY = (economy.WELL,)  # what she builds against fire, where the game's table has it
LOUDER = 1.5  # source: own choice SAI 27.12.2026 - how often she speaks, not what she does: of her lord's guard again when so many
# times as many are to stand there (in probe 17 she said it eight times in 1,500 ticks)
SIGHTED = 4  # source: own choice SAI 25.12.2026, not measured - Daniel's to decide: the fewest fighters in a band that
# heads for her castle for her to say "an army is coming". Fewer are a patrol or a raid; her defence answers them
# all the same
# what brings and carries nothing: it stands in her living quarter, away from her stockpile (layout.quarter)
QUARTER = (growth.HOVEL, economy.INN, economy.MARKET)
STORES = (
    STOCKPILE,
)  # what she builds so that her wares have somewhere to lie, where the table has it
PURCHASE_TRIES = (
    2  # source: own choice SAI 25.12.2026, not measured - Daniel's to decide: after so many
)
# lots of ale in a row that did not arrive in her store she leaves ale for this game month
ASKED_AGAIN = 9600  # source: own choice SAI 27.12.2026 - ticks, a game year: so often she asks for all of her own land (far_field)
DURABLE_MONTHS = 24  # source: own choice SAI 25.12.2026, not measured - Daniel's to decide: the game months within
# which the price of a building that costs gold has to come back - an inn, a workshop. Such a building stands for
# the rest of the match. By the base game's prices an inn that covers 30 people brings 9 to 16 gold a month beyond
# its ale and costs 180 (100 gold, 20 wood at 4): back in 11 to 20 months - with the 9 to 12 months she allows gold
# turned into wood (months_left) no inn would ever pay. A poleturner costs 140 and brought 1 to 3 gold a month in
# Daniel's match of 25.12.2026: back in 47 to 140 months - she built 31 of them on one place
# The ticks a tile takes the fastest who walk to a castle. source: ai/brain/raid.py, SLAVE_PACE
FASTEST = raid.SLAVE_PACE
FIRE = (
    24  # source: ai/brain/army.py, SPARE - so many peasants sit at her fire, then nobody new comes
)
COMERS = 16  # source: shc-lexicon popularity_rules.json, arrivals - one in 50 ticks at best, for a game month
# What lies ready for whom, from the gold beyond all of it down to the gold for the men of a strike and that for her defence
# (gold_to_spare: men, chest)
POTS = ((True, True), (False, True), (False, False))
PER_HEAD = 20  # source: DD-Berichte/SAI/belege/2026-12-26_werkstaetten/kosten_je_kopf.txt - what her houses and workplaces cost for
# each person who came, their wood at the market's 4 gold: 20 to 21 gold on all four places of probes 9 and 10
BOOKS = 2  # the version of her books. A month end she wrote down with other books says nothing to her now
# (experience): until 25.12.2026 her stockpile kept its four parts, and a chain whose ware found no part - ale,
# flour, hops, often iron - brought nothing she could count. 1820 such month ends lie in her file
WELL_TRIES = 2  # source: own choice SAI 25.12.2026, not measured - Daniel's to decide: after so many wells in a row
# that did not come about, or so many stockpile blocks, she leaves that building for this game month. One that never
# comes about would hold every other one back: both go before her other buildings
SEARCHES = 5  # source: own choice SAI 25.12.2026, not measured - Daniel's to decide: after so many searches of one view
# that found no place she looks on at the next one. Each step of a search takes about 47 ms (ucp3.log, 25.12.2026)
WOOD_IN_A_PART = 48  # source: shc-lexicon buildings/stockpile.json - pieces of wood one part of a stockpile holds
STONE_IN_A_PART = (
    48  # source: the lists of probe 17 (27.12.2026) name this limit for a part with stone
)
EXPERIENCE = "worths.jsonl"  # next to her records: one line for every month end she has counted (close_month)
PRIOR = os.path.join(
    HERE, "catalog", "worths.json"
)  # what she is told before she has month ends of her own
SELECTION = os.path.join(HERE, "samurai", "ai.json")  # her selection: whether she makes crossbows
WARES = {
    works.FRUIT: ("Äpfel", "Äpfeln"),
    works.WOOD: ("Holz", "Holz"),
    works.BREAD: ("Brot", "Brot"),
    works.CHEESE: ("Käse", "Käse"),
    works.MEAT: ("Fleisch", "Fleisch"),
    works.STONE: ("Stein", "Stein"),
    works.IRON: ("Eisen", "Eisen"),
    works.ALE: ("Bier", "Bier"),
    works.BOWS: ("Bögen", "Bögen"),
    works.SPEARS: ("Lanzen", "Lanzen"),
    works.HOPS: ("Hopfen", "Hopfen"),
    works.WHEAT: ("Getreide", "Getreide"),
    works.FLOUR: ("Mehl", "Mehl"),
    works.CROSSBOWS: ("Armbrüste", "Armbrüsten"),
    works.PITCH: ("Pech", "Pech"),
    works.PIKES: ("Piken", "Piken"),
    works.MACES: ("Streitkolben", "Streitkolben"),
    works.SWORDS: ("Schwerter", "Schwertern"),
    works.LEATHER: ("Lederrüstungen", "Lederrüstungen"),
    works.IRON_ARMOR: ("Eisenrüstungen", "Eisenrüstungen"),
}  # her lines name them in German: "5 Äpfel", "an Äpfeln"
HOUSES = {  # what she calls an enemy's house in her lines; the numbers are the game's building types (ai/brain/raid.py)
    1: "Hütte",
    3: "Holzfällerhütte",
    4: "Ochsenjoch",
    5: "Eisenmine",
    6: "Pechgrube",
    7: "Jägerhütte",
    8: "Söldnerposten",
    9: "Kaserne",
    11: "Waffenkammer",
    12: "Bogenmacher",
    13: "Schmied",
    14: "Lanzenmacher",
    15: "Rüstungsmacher",
    16: "Gerber",
    17: "Bäckerei",
    18: "Brauerei",
    19: "Kornspeicher",
    20: "Steinbruch",
    22: "Schenke",
    23: "Apotheker",
    24: "Ingenieursgilde",
    25: "Tunnelgräbergilde",
    26: "Markt",
    28: "Ölschmelze",
    30: "Weizenfarm",
    31: "Hopfenfarm",
    32: "Apfelplantage",
    33: "Milchfarm",
    34: "Mühle",
    35: "Ställe",
    36: "Kapelle",
    37: "Kirche",
    38: "Kathedrale",
    raid.CAMP: "Lagerplatz vor dem Bergfried",
}
RECRUITS = {  # her lines name them in German; the numbers are the game's unit types (ai/brain/army.py)
    army.ARAB_ARCHER: "arabische Bogenschützen",
    army.ARAB_SWORDSMAN: "arabische Schwertkämpfer",
    army.SLAVE: "Sklaven",
    army.ASSASSIN: "Meuchelmörder",
    army.riders.RIDER: "berittene Bogenschützen",
}
FOES = {  # what one enemy fighter is called in her lines
    22: "Bogenschütze",
    23: "Armbrustschütze",
    24: "Lanzenträger",
    25: "Pikenier",
    26: "Streitkolbenkämpfer",
    27: "Schwertkämpfer",
    28: "Ritter",
    37: "Mönch",
    army.ARAB_ARCHER: "arabischer Bogenschütze",
    army.SLAVE: "Sklave",
    72: "Schleuderer",
    army.ASSASSIN: "Meuchelmörder",
    74: "berittener Bogenschütze",
    army.ARAB_SWORDSMAN: "arabischer Schwertkämpfer",
    76: "Feuerwerfer",
    5: "Tunnelgräber",
    39: "Katapult",
    40: "Tribock",
    41: "Mange",
    58: "Belagerungsturm",
    59: "Rammbock",
    60: "Schutzschild",
    61: "Balliste",
    77: "Feuerballiste",
}
LORD_HEALTH = army.FIGHT["health"][army.LORD]
# So much at most does a house that does not burn lose from one look to the next without a blow: a fire stands beside it. source:
# DD-Berichte/SAI/belege/2026-12-26_raubzug/schaden_an_haeusern.txt - 1,090 such looks in the matches of 26. and 27.12.2026
HEAT = 8
LEVELS = {"tax": "die Steuer", "rations": "die Rationen"}
# what a strike goes at (ai/brain/aims.py) in her lines, as who is there and as whom they go at
AIMS = {
    "lord": ("der Lord", "den Lord"),
    "houses": ("die Gebäude", "die Gebäude"),
    "moat": ("sein Burggraben", "seinen Burggraben"),
}
PEASANT_TEXT = {"work": "Arbeit", "houses": "Überfall", "lord": "Angriff auf den Lord"}
PURPOSE_TEXT = {  # what a purpose is called in her lines (ai/record/record.py PURPOSES)
    "defence": "Abwehr gegen Platz %d (sein Heer auf dem Weg zu ihr oder seine Brandstifter an ihren Gebäuden)",
    "lord_guard": "Wache neben ihrem Lord, denn Platz %d kann Meuchelmörder schicken",
    "escort": "Schützen, die beim Angriff auf Gebäude von Platz %d mitgehen",
    "raid": "Raubzug gegen Platz %d",
    "harry": "berittene Bogenschützen gegen die Arbeiter von Platz %d",
    "moat": "einen Graben an ihrer Burg ausheben",
    "strike": "Schlag gegen Platz %d",
    "wood": "Holz zum Bauen",
    "food_store": "Lager für ihre Nahrung",
    "food": "Nahrung für ihre Leute",
    "room": "Wohnraum, damit mehr Leute kommen",
    "recruiting": "Kämpfer anwerben",
    "selling": "Überschuss verkaufen",
    "income": "Waren zum Verkauf",
    "trial": "Probe: was ein Arbeiter dieser Kette bringt",
    "weapon_store": "Lager für die Waffen, die sie verkauft",
    "gold": "Gold für die Kämpfer, die sie braucht",
    "reserve": "Rücklage an Gold - gerade ist kein Bedarf offen",
    "castle": "Schutz für ihren Kornspeicher",
    "fire_watch": "Feuerwache für ihre Gebäude - nur sie löscht, wenn eines brennt",
    "popularity": "Beliebtheit, die die Steuer trägt",
    "goods_store": "Platz im Lager - jedes Feld fasst nur eine Ware, und was keinen Platz findet, kommt nicht an",
}
NO_MESSAGES = (
    0  # source: WinUser.h, wake mask 0 - only the handles end the sleep, no window message
)
ALREADY_EXISTS = 183  # source: WinError.h ERROR_ALREADY_EXISTS
LOG_NAME = "SAI_samurai_lauf.txt"
LOGS = os.environ.get(
    "SAMURAI_LOGS"
)  # the package for other people's PCs keeps them beside itself (tools/windows/play_package)
LOG = os.path.join(LOGS or os.path.expanduser("~/Documents/DD-Berichte/SAI"), LOG_NAME)
# what the command channel prints for every order to units ("BEFEHL Tick ..."): into a file of its own, not into
# her window - a quarter of the lines there were such lines (the second checker's P17, team probe 13)
COMMAND_LOG = LOG.replace("_lauf.txt", "_befehle.txt")


def building_table():
    """{code name: {"mapper", "b", "laufzeit", ...}} from VillageStudio's building table."""
    path = os.path.join(os.path.dirname(REPO), "VillageStudio", "lib", "gebaeude.json")
    table = json.load(io.open(path, encoding="utf-8"))["gebaeude"]
    return {v["laufzeitName"]: v for v in table.values() if v.get("laufzeitName")}


class Player:
    """SamurAI in the running game. step() takes one view of the eye; everything she does goes through `send`.

    Whenever she comes into a match - a fresh one, a loaded one, one that ran before her window opened - she goes the same
    way (Daniel 24.12.2026: "es soll übernehmen können egal welches spiel geladne wird"): find the match's record or begin
    one, which place is hers, whether her keep stands in the game's own list, make the place hers, take stock of what
    stands, play. Nothing is kept from the match before; what she knew of this match comes back from its record.

    `journal` keeps the match's record (record.Journal); without one she plays the same and writes nothing down.
    `since` is the second, by this computer's clock, from which she has been watching: a match that began later she has
    seen from its start (the game marks a match with the second it was started, the view's "seed").
    `snapshot_ticks` is how many ticks lie between two lists of every unit and building in the record; None: no list.
    `release` takes back the order her starter gave the eye in the game (which seat to keep hers); she calls it when
    she finds that she cannot play in this game.
    `slot` is the place she is to play and `how` the way it came to her: "told" (Daniel named it) or "shown" (the game
    shows SamurAI there and her program plays every such place, Seats). Without a slot she looks for her place.
    `lock(tick, units, place)` is told the units of every view she leads fighters in, before her orders go out: the
    command channel's lord lock needs them to know the lords (her starter hands in selfaware.execution.lordschutz).
    `seat_kept` is False when her starter could not give the eye its order: then the eye would hand every computer
    place she takes back to its computer player at once, and she takes none.
    `fills`: the bridge of this game knows the order for slaves to fill in a moat (hands.fills_moats).
    `ring_plans`: her starter has the plan of her ring worked out beside her looks (mason.aside)."""

    _MAX_PROBE_ATTEMPTS = 3

    def __init__(
        self,
        send,
        table,
        read_file,
        say,
        names=None,
        order_ticks=None,
        slot=None,
        journal=None,
        since=None,
        snapshot_ticks=None,
        release=None,
        how="told",
        lock=None,
        seat_kept=True,
        experience=None,
        game_key=None,
        known=None,
        learnt=None,
        retool=False,
        board=None,
        clock=time.perf_counter,
        aside=(),
        fills=False,
        ring_plans=mason.planned,
        rules=None,
        probe_rules=False,
        frozen=False,
        yield_memory_path=None,
        frozen_prior=None,
    ):
        self.aside = frozenset(aside)  # places that are nobody to her, whoever sits there (--aside)
        self.send, self.table, self.read_file, self.say = self.watched(send), table, read_file, say
        self.seat_kept = seat_kept
        self._explicit_rules = rules is not None
        self._initial_rules = corpus.VANILLA if rules is None else rules
        self._probe_rules = bool(probe_rules)
        self._rules_probed = False
        self._balance_verified = False
        self._probe_attempts = 0
        self.frozen = bool(frozen)
        self._frozen_prior = copy.deepcopy(frozen_prior) if frozen_prior is not None else None
        self._frozen_prior_applied = False
        self._frozen_prior_mismatch = None
        self.yield_memory_path = None if self.frozen else yield_memory_path
        self.yield_mem = (
            yield_memory.YieldMemory.load(yield_memory_path)
            if (not self.frozen and yield_memory_path and os.path.exists(yield_memory_path))
            else yield_memory.YieldMemory()
        )
        self._yield_mem_base = self._snapshot_yield_mem(self.yield_mem)
        self.ledger = ledger.ResourceLedger()
        self._cached_rules_obj = None
        self._cached_rules_key = None
        self._non_vanilla = False
        self.rules = self._initial_rules
        # how long the parts of this look took her, and (how many questions she put to the game, how long she waited for it)
        self.clock, self.took, self.waited = clock, {}, (0, 0.0)
        # what is done before each question she puts to the game while she is at work on her castle (Seats.glance), and
        # how long that has taken her in this look
        self.between, self.at_work, self.glanced, self.mustering = None, False, 0.0, False
        self.press = None  # her quick hand (hands.Press), one for all her places; without it nobody hears an order twice
        # what the storms of her earlier matches cost against what she had reckoned (aims.Aims.learn): one list for all her
        # places, so that what one of them learns the others know at once
        self.learnt = [] if learnt is None else learnt
        self._shared_learnt = self.learnt
        self._initial_learnt = list(self.learnt)
        # whether she may set her fletchers to crossbows (ai/samurai/ai.json, "retool_fletchers"; crossbows_pay)
        self.retool = retool
        # whether this game's bridge knows the order to fill in a moat (hands.fills_moats): only then slaves open a castle for her
        self.fills = fills
        self.ring_plans = ring_plans  # who works out the plan of her ring (mason.Mason, reckon)
        # place of hers -> {house its slaves go to light: how likely it is lit}: shared by all her places of a match,
        # so that what one of them goes at counts in what the others plan. A Player of its own has a board of its own
        self.board = {} if board is None else board
        # place of hers -> what the others have to know of its assassins (strike.Front): shared in the same way
        self.fronts = {}
        # the game's map of ways (ai/brain/roads.py): one for all her places, too
        self.roads = roads.Roads()
        # the file her month ends are written to (her experience for later matches) and what tells this game and
        # its balance from another one in it
        self.experience, self.game_key = experience, game_key
        # what she is told a worker of each chain brings before she has a month end of her own: ware -> gold
        self._initial_told_worth = dict(known or {})
        self.told_worth = dict(self._initial_told_worth)
        self.snapshot_ticks = snapshot_ticks
        self.release = release or (lambda: None)
        self.lock = lock or (lambda tick, units, place: None)
        self.names = names or {}
        self.order_ticks = order_ticks
        self.types = {name: table[name]["laufzeit"] for name in PLAN}
        self.types.update(
            {name: table[name]["laufzeit"] for name in COMFORTS + SAFETY + STORES if name in table}
        )
        self._base_types = dict(self.types)
        # her wells, the corner tile of every building of hers (None without the list), the tile her next well goes to
        self.wells, self.own_tiles, self.well_at = [], None, None
        self.not_come = {}  # a well or a stockpile block -> how often in a row it did not come about
        self.pile_type = table[STOCKPILE]["laufzeit"]
        self.sizes = {b["laufzeit"]: b["b"] for b in table.values() if "laufzeit" in b and "b" in b}
        self.fixed_slot, self.fixed_how = slot, how
        self.journal = journal
        self.since = since
        self.met = {}  # the matches she came into while this program ran: mark -> the latest tick she saw there
        self.last = None
        self.outside = False
        self.new_match()

    @property
    def balance_verified(self):
        """True once live RAM probing succeeded with usable verified balance evidence."""
        return self._balance_verified

    @staticmethod
    def _snapshot_yield_mem(mem):
        """Capture per-cell sufficient statistics snapshot for delta-based concurrent merge."""
        return {
            key: (
                float(cell.weight_sum),
                float(cell.weighted_yield_sum),
                int(cell.clean_months),
                int(cell.rejected_months),
            )
            for key, cell in mem._cells.items()
        }

    def _policy_fingerprint(self):
        """Stable fingerprint for pinned priors (extended by custom policy packs in later PRs)."""
        pack = getattr(self, "mind_pack", None)
        if pack is None:
            return "packless"
        payload = pack.to_dict() if hasattr(pack, "to_dict") else {"id": getattr(pack, "id", "")}
        encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
        return hashlib.sha256(encoded).hexdigest()

    def _set_rules(self, rules):
        """Set active `LiveRuleset` and cache its O(1) non-vanilla flag and fingerprint key."""
        self.rules = rules
        self._cached_rules_obj = rules
        if rules is corpus.VANILLA:
            self._non_vanilla = False
            self._cached_rules_key = None
        else:
            bal_fp = corpus.balance_fingerprint(rules)
            self._non_vanilla = bal_fp != _VANILLA_BALANCE_FP
            self._cached_rules_key = "%s:%s" % (corpus.physics_fingerprint(rules), bal_fp)
        cutting = getattr(self, "cutting", None)
        if cutting is not None:
            cutting.rules = rules
        council = getattr(self, "council", None)
        if council is not None and hasattr(council, "riders"):
            council.riders.set_rules(rules)

    def _is_non_vanilla(self):
        """True when active `self.rules` diverges from Vanilla 1.41 balance fingerprint (O(1) cached)."""
        if self.rules is not self._cached_rules_obj:
            self._set_rules(self.rules)
        return self._non_vanilla

    def _eco_rules(self):
        """Active `LiveRuleset` when non-vanilla, else `None` (preserves Vanilla defaults)."""
        return self.rules if self._is_non_vanilla() else None

    def rules_key(self):
        """Balance-isolated `(physics_fp, balance_fp)` key for YieldMemory & experience."""
        if self.rules is not self._cached_rules_obj or self._cached_rules_key is None:
            bal_fp = corpus.balance_fingerprint(self.rules)
            self._cached_rules_obj = self.rules
            self._non_vanilla = bal_fp != _VANILLA_BALANCE_FP
            self._cached_rules_key = "%s:%s" % (corpus.physics_fingerprint(self.rules), bal_fp)
        return self._cached_rules_key

    def effective_game_key(self):
        """Return `(physics_fp, balance_fp)` key when non-vanilla/probed rules are active, else `self.game_key`."""
        if self._is_non_vanilla() or self._explicit_rules or self.game_key is None:
            return self.rules_key()
        return self.game_key

    def active_chains(self):
        return works.chains_for(self._eco_rules())

    def active_works(self):
        return works.works_for(self._eco_rules())

    def active_names(self):
        return works.ALL_NAMES if self._is_non_vanilla() else works.NAMES

    def _sync_types_for_rules(self):
        """Register extended production building codes present in `self.table` when rules diverge."""
        if not self._is_non_vanilla():
            return
        for code in (*works.EXTENDED_WORKS, economy.BARRACKS, ENGINEERS_GUILD):
            if code in self.table:
                self.types[code] = self.table[code]["laufzeit"]

    def _pinned_prior_matches(self, prior):
        """True iff `prior` is an explicitly pinned immutable prior matching active
        `(balance_fingerprint, policy_fingerprint)` (plus optional `balance_key`/`rules_key`)."""
        if not isinstance(prior, dict):
            return False
        bal_fp = corpus.balance_fingerprint(self.rules)
        pol_fp = self._policy_fingerprint()
        if prior.get("balance_fingerprint") != bal_fp or prior.get("policy_fingerprint") != pol_fp:
            return False
        if prior.get("balance_key") is not None and prior.get("balance_key") != self.rules_key():
            return False
        if prior.get("rules_key") is not None and prior.get("rules_key") != self.rules_key():
            return False
        return True

    def _apply_frozen_prior(self, *, tick=None, report_mismatch=False):
        """Apply pinned immutable `self._frozen_prior` (`yield_memory`, `learnt`, `known`) when
        `self.frozen` is True and fingerprints match `(balance_fingerprint, policy_fingerprint)`."""
        prior = getattr(self, "_frozen_prior", None)
        if not self.frozen or prior is None:
            self._frozen_prior_mismatch = None
            return False
        if not self._pinned_prior_matches(prior):
            if self._frozen_prior_applied:
                self.learnt[:] = []
                council = getattr(self, "council", None)
                if council is not None and getattr(council, "strikes", None) is not None:
                    council.strikes.aims.learnt = self.learnt
                self.told_worth = {}
                if hasattr(self, "known"):
                    self.known = {}
                self.yield_mem = yield_memory.YieldMemory()
                self._yield_mem_base = self._snapshot_yield_mem(self.yield_mem)
                self._frozen_prior_applied = False
            if report_mismatch:
                bal_fp = corpus.balance_fingerprint(self.rules)
                pol_fp = self._policy_fingerprint()
                t = int(tick) if tick is not None else 0
                mismatch = {
                    "expected_balance_fingerprint": bal_fp,
                    "prior_balance_fingerprint": prior.get("balance_fingerprint")
                    if isinstance(prior, dict)
                    else None,
                    "expected_policy_fingerprint": pol_fp,
                    "prior_policy_fingerprint": prior.get("policy_fingerprint")
                    if isinstance(prior, dict)
                    else None,
                    "rules_name": getattr(self.rules, "name", None),
                    "tick": t,
                }
                self._frozen_prior_mismatch = mismatch
                self._frozen_prior_applied = False
                if getattr(self, "journal", None) is not None:
                    self.note(
                        "event",
                        t,
                        name="frozen_prior_mismatch",
                        expected_balance_fingerprint=mismatch["expected_balance_fingerprint"],
                        prior_balance_fingerprint=mismatch["prior_balance_fingerprint"],
                        expected_policy_fingerprint=mismatch["expected_policy_fingerprint"],
                        prior_policy_fingerprint=mismatch["prior_policy_fingerprint"],
                        rules_name=mismatch["rules_name"],
                    )
                if hasattr(self, "said_for") and self.once_for(
                    "frozen_prior_mismatch", (bal_fp, pol_fp)
                ):
                    self.say(
                        "Frozen prior fingerprint mismatch for %s (prior=%s != live=%s); "
                        "refusing to apply mismatched prior."
                        % (
                            mismatch["rules_name"] or "live_rules",
                            mismatch["prior_balance_fingerprint"],
                            bal_fp,
                        )
                    )
            return False
        self._frozen_prior_mismatch = None
        ym_data = prior.get("yield_memory")
        if isinstance(ym_data, yield_memory.YieldMemory):
            self.yield_mem = yield_memory.YieldMemory.from_dict(ym_data.to_dict())
            self._yield_mem_base = self._snapshot_yield_mem(self.yield_mem)
        elif hasattr(ym_data, "to_dict") and callable(ym_data.to_dict):
            self.yield_mem = yield_memory.YieldMemory.from_dict(ym_data.to_dict())
            self._yield_mem_base = self._snapshot_yield_mem(self.yield_mem)
        elif isinstance(ym_data, dict):
            self.yield_mem = yield_memory.YieldMemory.from_dict(ym_data)
            self._yield_mem_base = self._snapshot_yield_mem(self.yield_mem)
        if prior.get("learnt") is not None:
            self.learnt[:] = [float(x) for x in prior["learnt"]]
            council = getattr(self, "council", None)
            if council is not None and getattr(council, "strikes", None) is not None:
                council.strikes.aims.learnt = self.learnt
        if prior.get("known") is not None:
            parsed_known = {int(k): float(v) for k, v in (prior.get("known") or {}).items()}
            self.told_worth = dict(parsed_known)
            if hasattr(self, "known"):
                self.known = dict(parsed_known)
        self._frozen_prior_applied = True
        return True

    def probe_balance(self, view):
        """Run a Tick-0 batched RAM probe to populate `self.rules` when `probe_rules` is enabled.

        Requires usable parsed PEEK evidence (non-empty hex rows and decoded balance capabilities)
        before marking `_rules_probed = True` and `_balance_verified = True`. Empty or incomplete
        bridge replies (e.g. `PEEK: no data`) are retried up to `_MAX_PROBE_ATTEMPTS` times while
        keeping `_balance_verified = False`.
        """
        if (
            self.stopped
            or not self._probe_rules
            or self._rules_probed
            or self._probe_attempts >= self._MAX_PROBE_ATTEMPTS
            or self.hands is None
            or self.slot is None
        ):
            return self.rules

        saw_peek_data = False

        def _peek_ram(batch):
            nonlocal saw_peek_data
            if not batch:
                return {}
            lines = self.hands.send([dict(command) for command in batch])
            if hasattr(self.hands, "stamped"):
                self.hands.stamped(lines)
            parsed = {addr: data for addr, data in hands.read_back(lines).items() if data}
            if not parsed:
                raise hands.NoAnswer("PEEK")
            saw_peek_data = True
            return parsed

        try:
            probed = corpus.probe_live(_peek_ram, player_slot=self.slot, base=corpus.VANILLA)
        except hands.NotStamped:
            self.halt(view.get("tick", 0), "Das Prüfen der Spielwerte")
            return self.rules
        except hands.NoAnswer:
            self._probe_attempts += 1
            return self.rules

        self._probe_attempts += 1
        caps = probed.capabilities
        parsed_ok = saw_peek_data and (
            caps.building_costs
            or caps.market_prices
            or caps.unit_costs
            or caps.trampoline_hooks
            or caps.resource_delivery
            or caps.unit_ranges
            or caps.peasant_clock
            or caps.start_resources
            or caps.no_rush_table
        )
        if not parsed_ok:
            return self.rules

        self._rules_probed = True
        self._balance_verified = True
        probe_tick = view.get("tick", 0)
        was_non_vanilla = self._is_non_vanilla()
        self._set_rules(probed)
        self._sync_types_for_rules()
        if self.frozen:
            self._apply_frozen_prior(tick=probe_tick, report_mismatch=True)
        elif self._is_non_vanilla() and not was_non_vanilla:
            self.told_worth = told(PRIOR, self.game_key, rules=self.rules)
            if self.experience is not None:
                mod_learnt = lessons(self.experience, self.effective_game_key(), rules=self.rules)
                self.learnt = list(mod_learnt)
                if getattr(self, "council", None) is not None:
                    self.council.strikes.aims.learnt = self.learnt
            if self.costs_noted:
                self.learn(probe_tick)
        return self.rules

    def _open_yield_memory_file_lock(self):
        """Acquire an OS kernel exclusive file lock alongside `yield_memory_path`."""
        lock_path = f"{self.yield_memory_path}.lock"
        lock_dir = os.path.dirname(os.path.abspath(lock_path))
        if lock_dir:
            os.makedirs(lock_dir, exist_ok=True)
        fh = open(lock_path, "a+b")
        try:
            fh.seek(0)
            if os.name == "nt":
                import msvcrt

                msvcrt.locking(fh.fileno(), msvcrt.LK_LOCK, 1)
            else:
                import fcntl

                fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
        except Exception:
            fh.close()
            raise
        return fh

    @staticmethod
    def _close_yield_memory_file_lock(fh):
        """Release and close an OS kernel lock handle acquired by `_open_yield_memory_file_lock`."""
        if fh is None:
            return
        try:
            if os.name == "nt":
                import msvcrt

                fh.seek(0)
                msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl

                fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
        except OSError:
            pass
        finally:
            try:
                fh.close()
            except OSError:
                pass

    def _save_yield_memory_merged(self):
        """Reload concurrent `yield_memory.json` entries from disk, merge only this seat's
        newly observed sufficient statistics, and persist atomically."""
        if self.frozen or not self.yield_memory_path or self.yield_mem.cell_count() == 0:
            return
        deltas = {}
        for key, cell in self.yield_mem._cells.items():
            base_w, base_wy, base_clean, base_rej = self._yield_mem_base.get(key, (0.0, 0.0, 0, 0))
            dw = float(cell.weight_sum) - base_w
            dwy = float(cell.weighted_yield_sum) - base_wy
            dclean = int(cell.clean_months) - base_clean
            drej = int(cell.rejected_months) - base_rej
            if dw != 0.0 or dwy != 0.0 or dclean != 0 or drej != 0:
                deltas[key] = (dw, dwy, dclean, drej)
        with _YIELD_MEM_LOCK:
            lock_fh = self._open_yield_memory_file_lock()
            try:
                file_exists = os.path.exists(self.yield_memory_path)
                if not deltas and file_exists:
                    return
                merged = yield_memory.YieldMemory.load(self.yield_memory_path, k0=self.yield_mem.k0)
                if merged.cell_count() == 0:
                    merged.bucket_width = self.yield_mem.bucket_width
                if deltas:
                    for key, (dw, dwy, dclean, drej) in deltas.items():
                        target = merged._cells.setdefault(key, yield_memory.YieldCell())
                        target.weight_sum = max(0.0, target.weight_sum + dw)
                        target.weighted_yield_sum = max(0.0, target.weighted_yield_sum + dwy)
                        target.clean_months = max(0, target.clean_months + dclean)
                        target.rejected_months = max(0, target.rejected_months + drej)
                else:
                    for key, cell in self.yield_mem._cells.items():
                        target = merged._cells.setdefault(key, yield_memory.YieldCell())
                        target.weight_sum = float(cell.weight_sum)
                        target.weighted_yield_sum = float(cell.weighted_yield_sum)
                        target.clean_months = int(cell.clean_months)
                        target.rejected_months = int(cell.rejected_months)
                merged.save(self.yield_memory_path)
                self.yield_mem = merged
                self._yield_mem_base = self._snapshot_yield_mem(merged)
            finally:
                self._close_yield_memory_file_lock(lock_fh)

    def watched(self, send):
        """`send` with a look at every answer. The bridge stamps an order for units only when it works its queue off,
        a tick or more after it answered the command - so the warning that a command went in without her place as its
        sender can stand in the answer to ANY later command, also another place's (the checker's finding R8 of
        24.12.2026). Whatever she had asked: NotStamped."""

        def sent(commands):
            began = self.clock()
            if self.at_work and self.between is not None:
                waited = self.waited
                self.between()  # raises NotStamped when that stops one of her places: then this is not sent either
                now, self.waited = self.clock(), waited
                self.glanced, began = self.glanced + now - began, now
            try:
                lines = send(commands)
            finally:
                self.waited = self.waited[0] + 1, self.waited[1] + self.clock() - began
            if any(hands.UNSTAMPED in line for line in lines):
                raise hands.NotStamped(" ".join(lines))
            return lines

        return sent

    def new_match(self):
        self.unclaim()
        self.slot = self.how = self.hands = self.home = self.trees = None
        self._rules_probed = False
        self._balance_verified = False
        self._probe_attempts = 0
        self._frozen_prior_applied = False
        self._frozen_prior_mismatch = None
        self.types = dict(self._base_types)
        self.told_worth = dict(self._initial_told_worth)
        if self.frozen:
            self.learnt = list(self._initial_learnt)
            self.yield_mem = yield_memory.YieldMemory()
            self._yield_mem_base = self._snapshot_yield_mem(self.yield_mem)
        else:
            self.learnt = self._shared_learnt
        self._set_rules(self._initial_rules)
        self._sync_types_for_rules()
        # the buildings she has ordered and the eye has not shown yet, in the order she gave them; the corner tiles of
        # her buildings by type, from the list of this view (None without it); whether her opening is still under way
        self.orders, self.corners, self.opening = [], None, False
        self.opening_strategy = None
        self._opening_start_sig = None
        self._opening_start_gold = 0
        self._start_gold_seen = 0
        self._opening_midgame_join = False
        self.settled = False  # whether it has stood once: a hovel may be due again at any look
        # corner tile of each building of hers at her last look -> (its type, whether it burned); what raids have cost her since the
        # match began: [(tick, the building's type, whether it burned)]
        self.stood, self.raided = {}, []
        self.trees_read, self.known_places = False, {}
        self.reach = hands.MAP_TILES
        # places for apple farms on her own land beyond that, the nearest first, and the tick at which she asked for them (far_field)
        self.outlying, self.outlying_at = [], None
        self.stopped = self.watching = self.leaving = self.taking = self.sat = self.costs_noted = (
            False
        )
        self.came, self.memory, self.snapped = "fresh", [], None
        # the tick at which her fighters were led last, and the picture her council had of it
        self.led = self.pictured = None
        self.lists_failed = self.views_to_wait = 0
        self.cost, self.no_place, self.bad, self.told = {}, set(), set(), set()
        # everything a building costs, by its code name; what a piece of each ware sells for; where stone and iron
        # ore lie in her reach - asked of the game once per match (supplied)
        self.price, self.prices, self.deposits = {}, None, None
        # what a piece of each ware costs at the market; the pieces she bought in the month that runs; her wood and
        # her gold when the game took her last purchase (no second one before the eye shows the first)
        self.buying, self.bought, self.bought_at = None, {}, None
        self.held_back = 0  # the wood of her workshops, while she builds (build)
        # her count of the month that runs: ware -> pieces that came into her store; her stock at her last view
        # and at the month's start; ware -> the people who worked in its chain at the month's start
        self.made, self.seen_goods, self.month_goods, self.staff = {}, None, None, None
        # ware -> (gold a worker of its chain brought, summed over the months counted in this match; how many
        # months); and what her earlier matches say (learn)
        self.sums, self.known = {}, {}
        # the piles that grew in her last month with no new workshop at them, the piles she fed a new one from in
        # this month, and the month she last began a new chain in
        self.piled, self.fed, self.trial_month = set(), set(), None
        # the ring around her granary: (side, tick) of the drag she waits for, side -> the month a drag of it came
        # to nothing, whether it is finished; and its pits: where they lie, tile -> tick of an order, tiles the
        # game put none on
        self.ring_asked, self.ring_waits, self.ring_done = None, {}, False
        # the granary her ring belongs to, whether its wall is whole, the game month she last looked at it
        self.ring_at, self.ring_whole, self.ring_looked = None, False, None
        # ware -> the whole months a chain has been staffed and brought nothing; the game month in which the
        # market took no purchase of hers; the gold that lay ready for her defence at her last view with the lists
        self.barren, self.shut, self.chest_seen = {}, {}, 0
        self.peasant_for = "work"  # what the next peasant is for (weighed)
        self.inn_pays, self.next_code = (
            None,
            None,
        )  # the same for her next inns alone, and what her next building is
        self.next_pays = None  # within how many ticks the gold of her next building comes back, whoever has it now (held_up)
        self.back = None  # within how many ticks her castle would bring back the gold her fighters hold back (held_up)
        # the parts of her stockpile in the list of this view (None without it); whether a ware she wanted to
        # buy found no room there at her last view; lots in a row that did not arrive, by ware; whether a
        # building of hers has burned in this match; the buildings she found no place for a well at this month
        self.slots, self.no_room, self.missed, self.burned, self.dry = None, False, {}, False, set()
        # what she chose her rations by (economy.household); the pieces of food a month her farms leave open
        # at that level
        self.fed_by = None
        # her fletchers in the list of this view - (number, uid) each -, the ones of them she has set to
        # crossbows, and whether the game refused that command in this match
        self.fletchers, self.retooled, self.retool_off = [], set(), False
        # her workshops (lay_out): the blocks and the ways of their places (shops.Plan), the game month she last asked
        # for their ground, what her record says of them after a restart (blocks, the armoury's place); the places
        # the game had no room at this month; the place that waits for huts of hers to go; ware -> the gold a month
        # the next workshop of its chain brings by its place; what a piece of wood cost her in the month that ended
        # place -> the ways of it as they were last reckoned: what stands is no longer among the plan's places
        self.shop_plan, self.shop_month, self.shop_told, self.shop_ways = None, None, [], {}
        self.pile_next = None  # the place kept for another block of her stockpile (lay_out)
        self.shop_refused, self.to_clear, self.place_worth = set(), None, {}
        # place -> the gold a month she reckoned with when she ordered the workshop there
        self.place_gold = {}
        # since when each of them stands, and ware -> [(pieces that came in, pieces reckoned)] of her month ends
        self.shop_since, self.shop_months = {}, {}
        self.wood_cost = None
        # from the list of this view: her huts (corner -> number), the corners of her workshops and armouries, the
        # doors of everything but those and her huts, the tiles her people fetch wood at
        self.hut_numbers, self.shop_sites, self.far_doors, self.wood_at = {}, set(), set(), []
        # the ring around her castle (rampart): what is planned of it and what stands, the tick she last reckoned with it, what is
        # worth doing now (mason.Work), and how many slaves at home her next raid waits for
        self.mason = mason.Mason(reckon=self.ring_plans)
        self.no_close_ring = False  # there is no room for one around her keep alone
        self.castle_gold = 0  # what her castle has a use for now (castle_wants)
        self.strike_first = (
            False  # whether the men of a strike come before that (strike.Strikes.first)
        )
        self.ring_stone = (
            mason.SMALL_STONE
        )  # what her ring still takes, before it is planned what it took elsewhere
        self.ring_tick, self.ring_work, self.raid_size = None, None, 0
        self._building_meta = {}
        self._last_dispatch_outcomes = []
        self.water = None  # the moat around her granary (ditch.Ditch)
        # enemy -> the kinds of the largest army he has had in the field in this match (army.watch_chest)
        self.field_most = {}
        self.lord_guards = 0  # the most swordsmen beside her lord she has spoken of
        # where every unit stood at her view before (how they move), and the armies she has said are coming:
        # (enemy, game month) each
        self.watch, self.sightings = watch.Watch(), set()
        self.quarter_at = (
            None  # the middle of her living quarter, once she knows where her stockpile lies
        )
        # how the ground around her keep is divided (divide, once a match): whether she has looked, where her wares
        # are carried to, the ground kept around it, where her granary goes; and the move of her stockpile while it
        # is not done: the building's number, where it goes, the tick it was torn down at
        self.foes = []  # the tiles of her enemies' keeps
        self.divided, self.depot_at, self.yard, self.granary_at = False, None, None, None
        self.stockpile_stood = False  # whether the last list she read showed a stockpile of hers
        self.move = None
        self.fields = (
            None  # the places kept for her first apple farms (None: she has not divided the ground)
        )
        self.food_low = None  # the least food in her store at her views of the game month that runs
        self.no_place_said = set()  # the buildings she has said "no free place" of in this match
        self.pit_tiles, self.pit_asked, self.pit_bad = None, {}, set()
        # the buildings the map had no place for in this game month (a part of no_place), and those whose last place search
        # stayed without an answer
        self.full, self.unanswered = set(), set()
        self.defending = (
            0,
            0,
        )  # at this view: her men sent at enemies at her keep, and at how many of them
        self.raids_told = (
            None  # (game month, what her raids had come to) of her last line about them
        )
        self.strikes_told = None  # the same for her strikes
        self.riders_told = 0, (0, 0, 0)  # and for her mounted archers
        # (tick, gold) of everything her gold rose by from one view to the next in the last game month, and her gold then
        # for her income: (tick, what her gold and her goods are worth) at her looks of the last game month, and (tick, gold) she has
        # paid in that time for men, wood, stone and buildings
        self.wealth, self.paid = [], []
        self.over_at = (
            set()
        )  # the enemies at whose castle no wave of hers is worth it any more, as she has said
        self.failed = {}  # part of her army -> what last went wrong in it, as she has said it
        # trees no place is left at; her stockpiles and her quarries
        # in the list of this view; ware -> the pieces she keeps of it
        self.full_trees, self.piles, self.quarries, self.keep = set(), [], [], {}
        # the wood around her castle as she last reckoned it, with what it hangs on (woods), and the trees worth a hut (hut_trees)
        self.woods_seen, self.best_trees = None, None
        # ware -> (what the answer hangs on, the way from the place of its next workplace to its store) (look_ahead); since when
        # her workplaces stand, and the pieces they should bring in the month that runs (expected)
        self.next_way, self.work_since, self.should_bring = {}, {}, {}
        self.cutting = forest.Season(
            rules=self.rules
        )  # her woodcutters as they should have worked so far
        self.ledger = ledger.ResourceLedger()
        self.iron_cost = None
        # (gold, wood) of the best workplace beside a hut at this view's choice; the month in which she gave up a hut whose man
        # has not been seen at her fire yet; (the wood it was reckoned for, what each hut of hers adds to it) (hut_losses)
        self.elsewhere, self.thinned, self.lost = None, None, (None, ())
        self.said_for = {}  # what a line was last said for, by the kind of line (once_for)
        self.castles = {}  # place -> the tile of its keep, asked of the game once per match
        # of this view, from the list of every building: the tile in front of every door, every building's footprint,
        # and where her granaries and her woodcutters' huts stand
        self.doors, self.other_doors, self.built = None, None, []
        self.stores, self.huts = [], []
        # what her fighters were last told; what she last said of each thing they do - mode -> (reason, place,
        # building) -; what her council played first of all at her last view; the tick of her last line about her guard
        self.council = army.Council(self.learnt)
        if hasattr(self.council, "riders"):
            self.council.riders.set_rules(self.rules)
        self.said_of, self.top, self.guard_said = {}, None, None
        self.lord_line = None  # what she said last about her own lord (lord_goes)
        self.mustered = (
            0  # the recruits she asked for at this view: their peasants are no workplace's
        )
        self.levels = {}  # "tax" / "rations" -> (the level the eye showed, the level she asked for)
        # her books by the game's month: what stood at her first view of the month that runs, whether her castle grew
        # in the month before, and the ration level she has settled on for this month
        self.month, self.growing, self.rations = None, True, None
        # the pieces of food her farms brought in the month that ended (None: no whole month yet), the gold a month
        # her household leaves by her reckoning, the inns that pay now, and for
        # each ware she bought beside wood the stock, the tick and the pieces of a purchase that has not shown in
        # her store yet
        self.food_brought, self.gold_left, self.inns_due = None, None, 0
        self.awaited = {}
        # her apple farms (eco.seasoning): the first farm of the group she is planting; what she last found - (week
        # and number of farms, may she plant, does that begin a group) -; and what she last said about it
        self.group_first, self.season, self.season_said = None, None, None
        # whether she holds back the other half of her opening's farms for the trees of the first (room_in_first): her brain
        # then asks for them at any size of her castle (growth.opening)
        self.farms_owed = False
        # what she sold: ware -> her stock when the game took her last lot (no second lot before the eye shows the
        # first one gone), the pieces of food and of every ware sold in the month that runs, and the wares she has
        # said she sells
        self.sold, self.sold_food, self.sales, self.selling = {}, 0, {}, set()
        # the wood her builds of the month that runs took, and of the month before (None: no month behind her)
        self.wood_built, self.wood_most = 0, None
        self.wood_used = []  # the wood her builds took in each month that has ended
        self.ended = None  # the month that ended with this view (books)
        self.asked = (
            None  # her last recruit order until her next view tells what the game took of it
        )
        # unit type -> recruits the game took that the eye does not show yet / the eye's count at her last view / how many of
        # them have come in this match
        self.coming, self.shown, self.had = {}, {}, {}
        # the assassins of her enemies: number -> whose, of those her last view showed, and of all she has seen and not seen fall;
        # enemy -> how many she has met in this match; enemy -> (how many she had met, how many he had at his castle) when a
        # soldier of hers last stood before his lord
        self.his_shown, self.his_known = {}, {}
        self.his_met, self.his_home = {}, {}
        self.posts = set()  # the enemies who have or had a mercenary post: only they can have assassins (army.hunted)
        self.lords = set()  # the enemies whose lord she has seen (situation.read)
        # the houses of hers that lost health with nobody to be seen there: [(tick, tile, how much)] of the last round of blows,
        # and what each had at her view before
        self.struck_houses, self.struck_at = [], []
        self.houses_were = {}, None  # her houses at her last look, and its tick (struck_unseen)
        # a recruit order of which neither her gold nor her fire showed anything, until the eye tells (settle)
        self.doubt = None
        self.open_needs = []  # what she needs fighters for at this view (army.needs); empty while she is blind
        self.no_way = {}  # (verb, tile) of an order the game took no tile for -> (first unit, its tile) at that time
        # (unit type, free peasants, units of that type) of a recruit order nobody came of
        self.turned_down = None
        if self.frozen and self._frozen_prior is not None:
            self._apply_frozen_prior(report_mismatch=(not self._probe_rules or self._rules_probed))

    def name(self, code):
        """The game's German name; where the lexicon has none (it then hands back the code name), the building table's."""
        name = self.names.get(self.types.get(code), code)
        return self.table[code].get("name", code) if name.startswith("BT_") else name

    def once(self, text):
        """Say a line once per match. True when it was said now."""
        if text in self.told:
            return False
        self.told.add(text)
        self.say(text)
        return True

    def note(self, kind, tick, **fields):
        """One line into the match's record, if she keeps one."""
        if self.journal is not None:
            self.journal.note(kind, tick=tick, **fields)

    def places(self, view):
        """The places that hold a keep, as the record's header names them."""
        held = set()
        for key, number in view["buildings"].items():
            owner, kind = (int(part) for part in key.split(":"))
            if kind in KEEPS and number > 0:
                held.add(owner)
        return [
            {
                "place": p["slot"],
                "team": p.get("team"),
                "ai_type": p["ai_type"],
                "current_ai": p[
                    "current_ai"
                ],  # on a place that is hers the AI type reads 0; this names who sat there
                "population": p["population"],
                "housing": p["housing"],
            }
            for p in view["players"]
            if p["slot"] in held
        ]

    def her(self, view):
        """Her place as this view shows it, or None."""
        return ([p for p in view["players"] if p["slot"] == self.slot] or [None])[0]

    def leave(self):
        """The game left the match she was in (a menu, a load, the end) - or her place is no longer hers to play."""
        if self.last is not None and not self.outside:
            self.note("event", self.last["tick"], name="match_left")
        self.outside = True
        self.unclaim()

    def unclaim(self):
        """Her place gives the buildings its slaves went at free: it has left the match, lost its keep, or begins a
        new match - the game gives a building's number to the next building, and a place that is gone raids nothing."""
        place = getattr(self, "slot", None)
        if place is not None:
            self.board.pop(place, None)
            self.fronts.pop(place, None)
            self.rest_hand()

    def rest_hand(self):
        """Her quick hand has nobody of this place to look after any more, and nobody to raise for it."""
        if self.press is not None:
            self.press.send_out(self.slot, {})
            self.press.stay(self.slot, {})
            self.press.weave(self.slot, {})
            self.press.enlist(self.slot, None)

    def closing(self):
        """The game has ended: the last line of the record of the match she was in, and the end of its snapshots."""
        if self.last is not None:
            self.note("event", self.last["tick"], name="game_closed")
        if not self.frozen and self.yield_memory_path and self.yield_mem.cell_count() > 0:
            try:
                self._save_yield_memory_merged()
            except OSError:
                pass
        if self.journal is not None:
            self.journal.close()

    def step(self, view):
        """One view of the eye. A command that went in without her stamp stops her, whichever answer told of it."""
        try:
            return self.take(view)
        except hands.NotStamped:
            self.halt(view.get("tick", 0), "Ein Befehl")
            return None

    def take(self, view):
        # Only a view from a running match counts. The eye also writes when the tick counter moves in the lobby or a menu
        # (measured 23.12.2026, probe 3: a view with tick 419798 while the lobby was open - she sent the take-over there).
        if "view" not in view:
            self.once(
                "Das Auge im Spiel nennt den Bildschirm nicht (älterer Stand von eye.lua). SamurAI spielt erst, wenn das "
                "Spiel mit dem neuen Auge neu gestartet ist."
            )
            return None
        if view["view"] != MATCH_VIEW:
            self.leave()
            return None
        if self.came_in(view):
            self.enter(view, self.load_seen(view))
        self.outside = False
        self.last = view
        self.met[view.get("seed")] = view["tick"]
        if view.get("dodge_failed"):
            self.once(
                "Takt %d: Das Ausweichen vor Pfeilen im Spiel bricht mit einem Fehler ab."
                % view["tick"]
            )
        if self.leaving:
            self.let_go(view)
        if self.stopped or self.watching:
            return None
        if self.slot is None and not self.find_place(view):
            return None
        # nothing is asked of a game and nothing written into it for a place that is nobody's, and nothing is written
        # before her keep is found in the game's own list
        if not (self.fits(view) and self.located(view)):
            return None
        sat = self.sat
        if not (self.seated(view) and sat and self.supplied(view)):
            return None  # the view that shows the place as hers ends with that: she takes stock and plays from the next
        if self.stopped:
            return None
        self.took, self.waited, self.glanced, began = {}, (0, 0.0), 0.0, self.clock()
        try:
            with self.part("lists"):
                seen, trouble = self.look(view)
                self.snapshot(seen)
            built = self.play(view, seen)
        finally:
            self.slow(view["tick"], self.clock() - began - self.glanced)
        if trouble is not None:
            raise trouble  # said like any other trouble of a view - after she has played what needs no list
        return built

    @contextlib.contextmanager
    def part(self, name):
        """A part of a look: how long it took her is added to `took`, without the looks at her fighters in between."""
        began, glanced = self.clock(), self.glanced
        try:
            yield
        finally:
            took = self.clock() - began - (self.glanced - glanced)
            self.took[name] = self.took.get(name, 0.0) + took

    def slow(self, tick, seconds):
        """A look that took her long is written down with what took the time (without the looks at her fighters in between:
        `fighters` says how long those took)."""
        if seconds >= SLOW_LOOK:
            parts = sorted(self.took.items(), key=lambda part: -part[1])
            self.note(
                "event",
                tick,
                name="slow_look",
                seconds=round(seconds, 2),
                questions=self.waited[0],
                waited=round(self.waited[1], 2),
                fighters=round(self.glanced, 2),
                parts={name: round(took, 2) for name, took in parts if took >= SLOW_PART},
            )

    def leads(self, view):
        """True while the eye shows fighters of hers or a post to recruit some at: only then is there anybody to lead
        or to wait for."""
        mine = situation.owned(view["units"], self.slot)
        if any(mine.get(kind) for kind in situation.MELEE + situation.RANGED):
            return True
        return bool(situation.owned(view["buildings"], self.slot).get(army.POST_TYPE))

    def look(self, view):
        """(lists, trouble): every unit and every building of the map as the game holds them now - two tables with
        English column names, the tick they are of, and whether a snapshot is due - or no lists, and why not.
        She asks for them when a snapshot for the record is due (once when she has come into a match, then whenever the
        set number of ticks has passed: limits.SNAPSHOT_TICKS, Daniel's to set; without that entry none), and at every
        view while she has fighters to lead. For her play only what anybody sees of a unit is taken from them
        (situation.units_seen); everything else is for the record, where it is marked as all-knowing.
        A list that cannot be had (no answer, or a table she cannot read) is not asked for again at the next view: an
        unanswered command holds her up for as long as the command channel waits. She lets views pass first - twice as
        many after every further failure."""
        tick = view["tick"]
        recording = self.journal is not None and self.snapshot_ticks is not None
        if not (recording or self.leads(view)):
            return None, None
        if self.views_to_wait > 0:
            self.views_to_wait -= 1
            return None, None
        due = recording and (self.snapped is None or tick - self.snapped >= self.snapshot_ticks)
        if not (due or self.leads(view)):
            return None, None
        if due:
            self.snapped = tick
        try:
            seen = self.lists(tick)
        except (hands.NoAnswer, ValueError) as error:
            self.lists_failed += 1
            self.views_to_wait = BACK_OFF**self.lists_failed
            return None, error
        self.lists_failed = 0
        return dict(seen, due=due), None

    def lists(self, tick):
        """Every unit and every building of the map as the game holds them at this moment, the tiles that burn - as the bridge
        writes them down with the two -, and the tick they are of."""
        units, buildings = self.hands.everything(self.read_file, self.home)
        taken, units = record.tables.table(units, record.tables.UNIT_COLUMNS)
        buildings = record.tables.table(buildings, record.tables.BUILDING_COLUMNS)[1]
        flames = self.read_file("feuer.txt")
        taken = tick if taken is None else taken
        return {"tick": taken, "units": units, "buildings": buildings, "flames": flames}

    def snapshot(self, seen):
        """Beside the record: the lists she has just had, when a snapshot is due. They hold what no player sees."""
        if seen and seen["due"]:
            self.note(
                "snapshot",
                seen["tick"],
                all_knowing=True,
                units=seen["units"],
                buildings=seen["buildings"],
            )

    def came_in(self, view):
        """True when this view is her first of a match - or of the match as a load left it."""
        last = self.last
        if last is None or self.outside:
            return True
        if view.get("seed") != last.get("seed") or view.get("map") != last.get("map"):
            return True  # another match
        return self.load_seen(view)

    def load_seen(self, view):
        """True when this view shows that the match she last saw was loaded since: it stands at an earlier tick, or -
        she sat - her seat was gone, which only a load does: either the eye has put it back in that very tick (its
        count went up), or the place reads as the computer player's again. False says nothing: on a human's place, or
        while the eye keeps no seat for her, a load to a later tick leaves no sign."""
        last = self.last
        if (
            last is None
            or view.get("seed") != last.get("seed")
            or view.get("map") != last.get("map")
        ):
            return False
        if view["tick"] < last["tick"]:
            return True
        if not self.sat:
            return False
        if view.get("seats_kept", 0) != last.get("seats_kept", 0):
            return True
        return hands.seat(self.her(view) or {}) in ("computer", "orphan")

    def enter(self, view, loaded=False):
        """She comes into a match. Whatever she knew of the one before is dropped, and the record is settled first: the
        one that tells of this very match, found by the mark the game gives a match, or a new one.
        self.came says how she came: "fresh" (she sees the match from its start), "unrecorded" (it was under way and she
        has no record of it), "resumed" (she has its record) or "loaded" (she has its record, and the match stood further
        once than it does now, or she has seen the load: `loaded`). Which part of the record the match goes on from she
        reckons here, once, and writes it down (record.coming_back)."""
        seed, tick = view.get("seed"), view["tick"]
        before = self.met.get(seed)
        self.new_match()
        self.say("Gefecht auf der Karte „%s“ (Takt %d)." % (view.get("map"), tick))
        found = self.journal.find(seed, view.get("map")) if self.journal is not None else None
        if found:
            path, lines = found
            try:  # everything is reckoned from the record before a line is added to it
                parent, memory, went_back = record.coming_back(lines, tick, loaded, before)
                halted = record.stopped(lines)
            except (AttributeError, KeyError, TypeError, ValueError) as error:
                found = None
                self.say(
                    "Die Aufzeichnung dieser Partie kann ich nicht lesen (%s: %s). Ich beginne eine neue."
                    % (type(error).__name__, error)
                )
        if found:
            self.came, self.memory = ("loaded" if went_back or loaded else "resumed"), memory
            self.journal.resume(path, lines, tick, parent)
            if halted:
                self.stopped = True
                self.say(
                    "HALT aus der Aufzeichnung: In diesem Gefecht ging ein Bauauftrag ohne SamurAIs Absender ins Spiel. "
                    "Sie sendet hier weiter nichts."
                )
            return
        from_start = self.since is None or (seed is not None and seed >= self.since)
        self.came = "fresh" if before is None and from_start else "unrecorded"
        if self.journal is not None:
            self.journal.enter(view, self.places(view))

    def find_place(self, view):
        """Which place is hers: the one Daniel named when he started her, else the one that shows SamurAI, else the one
        the match's record names. True when she has one. A place she is not sure of is never guessed - she could build
        for the human's castle. For the same reason the record gives her back only a computer player's place: a human's
        place she plays only when Daniel names it, each time. The place that shows SamurAI goes before the record's: it
        is the one the eye in the game keeps hers (her starter's order "*:16"), so no other castle is silenced for her."""
        players = {p["slot"]: p for p in view["players"]}
        old = any("human_entry" not in p or "team" not in p for p in players.values())
        if old or "seed" not in view:
            self.once(
                "Das Auge im Spiel nennt die Plätze nicht genau genug (älterer Stand von eye.lua). SamurAI spielt erst, "
                "wenn das Spiel mit dem neuen Auge neu gestartet ist."
            )
            return False
        mine = sorted(slot for slot, p in players.items() if p["current_ai"] == HER_COMPUTER)
        noted = record.her_place(self.memory)
        if self.fixed_slot is not None:
            self.slot, self.how = self.fixed_slot, self.fixed_how
        elif mine:
            # her starter makes one Player for each place that shows SamurAI and names it its place (Seats): a
            # Player that looks for its place on its own takes the first of them
            self.slot, self.how = mine[0], "shown"
        elif noted in players and hands.seat(players[noted]) in hands.COMPUTER_SEATS:
            self.slot, self.how = noted, "record"
        else:
            if self.once(
                "Ich finde meinen Platz in dieser Partie nicht. Sag mir den Platz, dann übernehme ich ihn. Bis dahin "
                "schaue ich nur zu."
            ):
                self.note("event", view["tick"], name="place_unknown")
            return False
        self.hands = hands.Hands(self.send, self.slot)
        return True

    def fits(self, view):
        """True when her place reads as a human's or a computer player's (hands.seat). A place that is neither is left
        alone: she says so once, writes nothing and only watches."""
        if hands.seat(self.her(view) or {}) is not None:
            return True
        if self.once(
            "Platz %d ist für das Spiel weder der Platz eines Menschen noch der eines Computerspielers. Ich schreibe "
            "nichts und schaue nur zu." % self.slot
        ):
            self.note("event", view["tick"], name="place_refused", place=self.slot, how=self.how)
        return False

    def seated(self, view):
        """Make her place hers; True once the eye shows it so.

        A computer place is hers when its human entry is 1 and its AI type 0 (hands.seat, "held"): the built-in
        computer player is silent, the game leaves tax, rations and units to her, and the place stays in the match. She
        sends both writes at every view that shows one of them missing; after a load the eye in the game has usually
        put the entry back before she looks (ai/eye/eye.lua, keep_seats). A human's place needs no write."""
        tick = view["tick"]
        player = self.her(view) or {}
        reads = hands.seat(player)
        if reads in hands.COMPUTER_SEATS and not self.seat_kept:
            if self.once(
                "Platz %d ist der Platz eines Computerspielers. Ich kann dem Auge im Spiel meine Plätze nicht nennen; "
                "es gäbe ihn sofort an den Computerspieler zurück. Ich spiele ihn nicht."
                % self.slot
            ):
                self.note("event", tick, name="seat_not_kept", place=self.slot, how=self.how)
            self.watching = True
            return False
        if reads in ("computer", "half", "orphan"):
            if not self.taking:
                self.taking = True
                self.say("SamurAI sitzt auf Platz %d und übernimmt ihn." % self.slot)
                self.note("event", tick, name="place_taking", place=self.slot, how=self.how)
            self.hands.take_over()
            return False
        if self.sat:
            return True
        self.sat = True
        goes_on = record.her_place(self.memory) == self.slot
        if self.came == "unrecorded":
            line = "Zu dieser Partie habe ich keine Aufzeichnung. Ich übernehme Platz %d und fange mit dem an, was dasteht."
        elif goes_on and self.came == "loaded" and reads == "held":
            line = "Diese Partie wurde geladen. Ich habe Platz %d wieder als besetzt eingetragen und spiele weiter."
        elif goes_on and self.came == "loaded":
            line = "Diese Partie wurde geladen. Ich spiele Platz %d weiter."
        elif goes_on:
            line = "Diese Partie kenne ich aus meiner Aufzeichnung. Ich spiele Platz %d weiter."
        elif reads == "human":
            line = "SamurAI spielt Platz %d. Dort sitzt kein Computerspieler; es war nichts umzustellen."
        else:
            line = "Platz %d übernommen (im Spiel bestätigt)."
        self.say(line % self.slot)
        self.note(
            "event",
            tick,
            name="place_taken",
            place=self.slot,
            how=self.how,
            human_entry=player["human_entry"],
            current_ai=player["current_ai"],
        )
        if self.came == "unrecorded":
            self.note("event", tick, name="no_record", place=self.slot)
        if goes_on:
            try:
                self.recall(self.memory)
            except (AttributeError, KeyError, TypeError, ValueError) as error:
                self.orders, self.bad, self.no_place = [], set(), set()
                self.say(
                    "Die Aufzeichnung dieser Partie kann ich nicht ganz lesen (%s: %s). Ich fange mit dem an, was "
                    "dasteht." % (type(error).__name__, error)
                )
        return True

    def recall(self, lines):
        """What the record tells her of the match as it stands now: the places that did not work, the buildings the map
        had no place for, and the orders the eye had not confirmed yet - of the time she held THIS place. A record can tell
        of several places (she was started with one, later with another); what she decided for one says nothing about
        the other."""
        waiting, holding = {}, None  # (tick of the order, tile) -> the line that gave it
        of_the_ground = {}
        for line in lines:
            if line.get("name") == "place_taken":
                holding = line["place"]
            if line["kind"] == "event" and holding == self.slot:
                of_the_ground[line["name"]] = line
            if line["kind"] not in ("decision", "outcome"):
                continue
            left_out = set() if line.get("wanted") in IN_BLOCKS else self.bad  # as leave_out
            if holding != self.slot:
                continue
            spot = tuple(line["place"]) if line.get("place") else None
            if line["kind"] == "decision":
                if line["answer"] == "queued":
                    if line["wanted"] in self.types:
                        waiting[line["tick"], spot] = line
                elif line["answer"] == "refused" or line["wanted"] in IN_BLOCKS:
                    left_out.add(spot)
                elif line["answer"] in ("no_place", "no_answer") and line["wanted"] in self.types:
                    self.no_place.add(line["wanted"])
                    # asked again the next month, as in the match itself (the third checker's P13: after a
                    # restart or a load "no place" held for the rest of the match)
                    self.full.add(line["wanted"])
            elif (
                line["kind"] == "outcome" and "wanted" in line
            ):  # of a build; a recruit order's names no building
                waiting.pop((line["order_tick"], spot), None)
                if line["result"] == "not_built":
                    left_out.add(spot)
        self.orders = [
            {
                "code": line["wanted"],
                "place": spot,
                "tick": tick,
                "count": line["because"]["have"].get(line["wanted"], 0) + 1,
            }
            for (tick, spot), line in waiting.items()
        ]
        self.recall_ground(of_the_ground)

    def recall_ground(self, told):
        """How she divided the ground around her keep earlier in this match (divide), after a restart or a load. `told`:
        the name of an event of her record -> its last line. Without it she took a castle with ten huts for one that has
        just begun, and tore down the stockpile they carry their wood to (the tenth checker's V2: 23 of 26 restarts).
        A move she had reckoned and not carried out yet is not taken up again: while nothing works from her
        stockpile she divides the ground anew, and with something at work it stays.
        The blocks of her workshops are laid out again around the ones her record names (lay_out), and the ring around her castle
        with the gate it names (rampart)."""
        laid = told.get("workshops_laid")
        if laid is not None:
            self.shop_told = [tuple(block) for block in laid["blocks"]]
        begun = told.get("ring_begun")
        if begun is not None:
            tile, out, bridge = begun["gate"]
            gate, small = (tuple(tile), out, bool(bridge)), bool(begun.get("small"))
            self.mason = mason.Mason(gate, self.ring_plans, small)
        plan, stays = told.get("ground_divided"), "stockpile_stays" in told
        moves = plan is not None and plan["worth"] != plan["before"]
        if plan is None or (moves and not stays and "stockpile_torn_down" not in told):
            return
        self.divided = True
        self.quarter_at = tuple(plan["quarter"])
        self.granary_at = tuple(plan["granary"]) if plan["granary"] else None
        self.fields = [tuple(field) for field in plan["fields"]]
        if not stays:
            self.depot_at = tuple(plan["stockpile"])
            self.yard = ground.yard(self.depot_at)

    def keep_types(self, view, slot=None):
        """The keep types the eye shows: for one place, or for anyone."""
        owners = {}
        for key, number in view["buildings"].items():
            owner, kind = (int(part) for part in key.split(":"))
            if kind in KEEPS and number > 0:
                owners.setdefault(kind, set()).add(owner)
        return sorted(kind for kind, who in owners.items() if slot is None or slot in who)

    def let_go(self, view):
        """She does not play in this game. The eye must keep no seat for her there any more, and a place it has already
        made hers goes back to its built-in computer player - else that castle would stand with nobody playing it. She
        comes here at every view until the eye shows the place as given back: the write can stay without an answer."""
        self.release()
        hers = self.her(view) or {}
        if hands.seat(hers) not in hands.SILENT:
            self.leaving = False
            return
        self.hands.let_go(self.council.given)
        self.hands.give_back(hers["current_ai"])
        if self.once("Platz %d gebe ich dem eingebauten Computerspieler zurück." % self.slot):
            self.note("event", view["tick"], name="place_given_back", place=self.slot)

    def located(self, view):
        """Her keep and how far she may look for a place - asked once per match, and before she writes anything: the
        keep the eye shows has to stand in the game's own list. Where it does not, her addresses do not fit this game."""
        if self.home is None:
            mine = self.keep_types(view, self.slot)
            if not mine:
                if self.once("SamurAI hat keinen Bergfried und baut nicht."):
                    self.note("event", view["tick"], name="no_keep", place=self.slot)
                return False
            keeps = self.hands.where(mine[0])
            if not keeps:
                # the eye and the game's own list do not agree: her addresses do not fit this game (another program,
                # another balance). She must not act on a view she cannot trust.
                if self.once(
                    "Auge und Spiel widersprechen sich: Das Auge zeigt auf Platz %d einen Bergfried, die Liste des "
                    "Spiels nennt dort keinen. Ich spiele in diesem Spiel nicht." % self.slot
                ):
                    self.note("event", view["tick"], name="eye_mismatch", place=self.slot)
                self.watching = self.leaving = True
                self.let_go(view)
                return False
            home = keeps[0][2:]
            everyone = [
                b for kind in self.keep_types(view) for b in self.hands.where(kind, everyone=True)
            ]
            self.castles = {owner: (x, y) for number, owner, x, y in everyone}
            self.castles[self.slot] = home
            others = [tile for owner, tile in self.castles.items() if owner != self.slot]
            if others:
                # no farther than the nearest other castle is away (own rule SAI 23.12.2026). Half that way was too
                # little: in probe 3 the castles stood 62 tiles apart and the next place for an apple farm lay 33 away.
                # Measured there: a search that checks 4374 places is answered within the channel's usual round trip.
                self.reach = max(hands.BRIDGE_RADIUS, min(hands.distance(home, o) for o in others))
            self.home = home
            self.say(
                "Ihr Bergfried steht bei (%d,%d). Sie sucht Bauplätze bis %d Felder weit."
                % (home + (self.reach,))
            )
            self.note(
                "event",
                view["tick"],
                name="keep_found",
                place=self.slot,
                home=list(home),
                reach=self.reach,
            )
        return True

    def supplied(self, view):
        """The trees of the map, what her buildings cost, what the market pays and where stone and iron ore lie -
        asked once per match, when the place is hers. Nothing of it is a guess (Daniel 25.12.2026): the costs and the
        prices are the game's own tables, the trees and the deposits the game's own map."""
        if self.stopped:
            return False
        tick = view["tick"]
        if (
            self._probe_rules
            and not self._rules_probed
            and self._probe_attempts < self._MAX_PROBE_ATTEMPTS
        ):
            self.probe_balance(view)
            if self.stopped:
                return False
        if self.trees is None:
            self.trees = self.hands.tree_list(self.read_file)
            self.say("%d Bäume auf der Karte gelesen." % len(self.trees))
            self.note("event", tick, name="trees_read", trees=len(self.trees))
        codes = tuple(self.types)
        unknown = [code for code in codes if code not in self.price]
        if unknown:
            prices = self.hands.costs([self.types[code] for code in unknown])
            for code in unknown:
                price = prices.get(self.types[code])
                if price is None:
                    self.once("Das Spiel nennt keine Baukosten für %s." % self.name(code))
                    return False
                self.price[code], self.cost[code] = price, price["wood"]
        if self.prices is None:
            lots = self.hands.prices()
            if not lots:
                self.once(
                    "Das Spiel nennt keine Verkaufspreise. Ohne sie kann SamurAI nicht rechnen, was sich lohnt, und "
                    "baut nicht."
                )
                return False
            self.prices = {ware: gold / economy.LOT for ware, gold in lots.items()}
            self.buying = {w: gold / economy.LOT for w, gold in self.hands.buying_prices().items()}
        if self.deposits is None:
            self.deposits = self.hands.resources(self.read_file, self.home, self.reach)
        if not self.costs_noted:
            self.costs_noted = True
            self.note("event", tick, name="costs_read", costs=dict(self.cost))
            known = {works.NAMES[w]: self.prices[w] for w in works.NAMES if w in self.prices}
            self.note("event", tick, name="prices_read", prices=known)
            stone, iron = (len(self.deposits[kind]) for kind in ("stone", "iron"))
            self.note("event", tick, name="deposits_read", stone=stone, iron=iron)
            sold = ", ".join(
                "%s %g" % (WARES[ware][0], self.prices[ware])
                for ware in sorted(works.CHAINS, key=lambda w: -self.prices.get(w, 0))
                if ware in self.prices
            )
            self.say(
                "Marktpreise gelesen, Gold je Stück: %s. In ihrer Reichweite liegen %d Felder Stein und %d Felder "
                "Eisenerz." % (sold, stone, iron)
            )
            self.learn(tick)
        return True

    def learn(self, tick):
        """What a worker of each chain brought in a month in her earlier matches of this game: from the file her month
        ends are written to, next to her records. Said once, also when she has none."""
        if self.frozen:
            if self._pinned_prior_matches(getattr(self, "_frozen_prior", None)):
                prior_known = {
                    int(k): float(v) for k, v in (self._frozen_prior.get("known") or {}).items()
                }
                months = int(self._frozen_prior.get("months", 0) or 0)
                self.known = prior_known
            else:
                months = 0
                self.known = {} if self._frozen_prior is not None else dict(self.told_worth)
        else:
            counted, months = experience(
                self.experience, self.effective_game_key(), rules=self.rules
            )
            self.known = {**self.told_worth, **counted}
        active_names = self.active_names()
        told_log = {
            active_names[ware]: round(gold, 1)
            for ware, gold in self.known.items()
            if ware in active_names
        }
        self.note("event", tick, name="experience_read", months=months, worth=told_log)
        if not self.known:
            self.say(
                "Aus früheren Partien in diesem Spiel hat sie noch keine Zahlen, was ein Arbeiter bringt. Jede Kette "
                "baut sie einmal und zählt selbst."
            )
            return
        best = sorted(self.known, key=lambda ware: -self.known[ware])
        where = (
            "%d Monaten früherer Partien" % months
            if months
            else "früheren Messungen in diesem Spiel"
        )
        numbers = ", ".join(
            "%s %d Gold" % (WARES.get(w, (active_names.get(w, str(w)),))[0], round(self.known[w]))
            for w in best
        )
        self.say("Aus %s weiß sie, was ein Arbeiter im Monat bringt: %s." % (where, numbers))

    def _estimate_chain_distance(self, ware):
        """Estimate candidate placement distance `way` (tiles) for the next workplace of `ware`."""
        next_way = self.way_of_next(ware)
        if next_way is not None:
            return max(1.0, float(next_way))
        depot = self.depot() if self.home else None
        granary = self.stores[0] if getattr(self, "stores", None) else depot
        if ware == works.STONE and depot is not None:
            tiles = (self.deposits or {}).get("stone") or ()
            if tiles:
                return max(4.0, float(hands.distance(hands.nearest(tiles, depot), depot)))
        if ware == works.IRON and depot is not None:
            tiles = (self.deposits or {}).get("iron") or ()
            if tiles:
                return max(4.0, float(hands.distance(hands.nearest(tiles, depot), depot)))
        if ware == works.PITCH and depot is not None:
            tiles = (self.deposits or {}).get("pitch") or ()
            if tiles:
                return max(4.0, float(hands.distance(hands.nearest(tiles, depot), depot)))
        if ware == works.WOOD and depot is not None:
            return 10.0 + 2.0 * float(len(getattr(self, "huts", None) or ()))
        if ware in (works.FRUIT, works.CHEESE, works.BREAD, works.ALE):
            anchor = granary if ware in (works.FRUIT, works.CHEESE) else depot
            if anchor is not None and getattr(self, "fields", None):
                return max(6.0, float(hands.distance(hands.nearest(self.fields, anchor), anchor)))
            return 12.0
        if ware in WORKSHOPS.values() and self.shop_plan is not None:
            place = self.next_shop(ware)
            if place is not None and place in getattr(self.shop_plan, "ways", {}):
                w_pair = self.shop_plan.ways[place]
                return max(4.0, float(sum(w_pair)) / max(1, len(w_pair)))
        return 14.0

    def _candidate_tile_distance(self, ware):
        """Return concrete candidate tile distance `way` (tiles) when a real candidate site exists,
        else `None` (so callers fall back cleanly to `self.value(ware)`)."""
        next_way = self.way_of_next(ware)
        if next_way is not None:
            return max(1.0, float(next_way))
        if self.home is None:
            return None
        depot = self.depot()
        granary = self.stores[0] if getattr(self, "stores", None) else depot
        if ware == works.STONE and depot is not None:
            tiles = (self.deposits or {}).get("stone") or ()
            if tiles:
                return max(4.0, float(hands.distance(hands.nearest(tiles, depot), depot)))
            return None
        if ware == works.IRON and depot is not None:
            tiles = (self.deposits or {}).get("iron") or ()
            if tiles:
                return max(4.0, float(hands.distance(hands.nearest(tiles, depot), depot)))
            return None
        if ware == works.PITCH and depot is not None:
            tiles = (self.deposits or {}).get("pitch") or ()
            if tiles:
                return max(4.0, float(hands.distance(hands.nearest(tiles, depot), depot)))
            return None
        if ware in (works.FRUIT, works.CHEESE, works.BREAD, works.ALE):
            anchor = granary if ware in (works.FRUIT, works.CHEESE) else depot
            if anchor is not None and getattr(self, "fields", None):
                return max(6.0, float(hands.distance(hands.nearest(self.fields, anchor), anchor)))
            return None
        return None

    def _value_by_way_live(self, ware, dist, *, fear_level=0):
        """Evaluate balance-agnostic marginal gold/worker/month at distance `dist` via
        `YieldMemory` (when empirical cells exist) + `economy.value_by_way` with live prices."""
        d = max(1.0, float(dist))
        sell_p = (self.prices or {}).get(ware)
        cell = (
            self.yield_mem.cell(self.rules, ware, d) if getattr(self, "yield_mem", None) else None
        )
        if cell is not None and cell.weight_sum > 0.0:
            est = float(self.yield_mem.estimate(self.rules, ware, d, fear_level=fear_level))
            if d > 50.0:
                v_at_50 = economy.value_by_way(
                    ware,
                    50.0,
                    rules=self.rules,
                    sell_price=sell_p,
                    buy_prices=self.buying,
                    fear_level=fear_level,
                    payback_months=economy.PAYBACK_MONTHS,
                )
                v_at_d = economy.value_by_way(
                    ware,
                    d,
                    rules=self.rules,
                    sell_price=sell_p,
                    buy_prices=self.buying,
                    fear_level=fear_level,
                    payback_months=economy.PAYBACK_MONTHS,
                )
                if v_at_50 > 0.0:
                    est *= min(1.0, v_at_d / v_at_50)
            return est
        return economy.value_by_way(
            ware,
            d,
            rules=self.rules,
            sell_price=sell_p,
            buy_prices=self.buying,
            fear_level=fear_level,
            payback_months=economy.PAYBACK_MONTHS,
        )

    def _distance_aware_value(self, ware, *, way=None):
        """Evaluate `self.value(ware, way=...)` when a concrete candidate distance is available
        and `self.value` accepts `way`, falling back cleanly to `self.value(ware)` otherwise."""
        if not _accepts_kwarg(self.value, "way"):
            return self.value(ware)
        if way is not None:
            return self.value(ware, way=way)
        cand_way = self._candidate_tile_distance(ware)
        if cand_way is not None and self._is_non_vanilla():
            months_hist = self.sums.get(ware)
            if months_hist and sum(months_hist[-RECENT:]) <= 0.0:
                return 0.0
            return self.value(ware, way=cand_way)
        return self.value(ware)

    def value(self, ware, *, way=None):
        """The gold a worker of the chain that ends in this ware brings in a month. Where the place of its next workplace is
        known: what that one brings (by_its_way) - a chain's mean says nothing about it, the nearest places go first. When
        `way` is passed explicitly, evaluates distance-adjusted marginal value via `economy.value_by_way` & `YieldMemory`."""
        if way is not None:
            return self._value_by_way_live(ware, way)
        if ware in WORKSHOPS.values() and self.shop_plan is not None:
            place = self.next_shop(ware)
            if place is not None:
                self.place_worth[ware] = self.shop_gold(ware, place)
            if ware in self.place_worth:
                return self.place_worth[ware]
        by_way = self.by_its_way(ware)
        if by_way is not None:
            return by_way
        months = self.sums.get(ware)
        if months:
            recent = months[-RECENT:]
            return sum(recent) / len(recent)
        if ware in self.known:
            return self.known[ware]
        if self._is_non_vanilla():
            return self._value_by_way_live(ware, self._estimate_chain_distance(ware))
        return None

    def decided(self, tick, code, numbers, around, place, answer, chosen=None):
        """Into the record: what her brain asked for and what for, the numbers it looked at, where, and what the game
        answered. `chosen` is (code, ware, why) when the building is the workplace her reckoning named."""
        because, purpose = dict(numbers), None
        if chosen:
            ware, why = chosen[1:]
            purpose = PURPOSE_OF[why]
            because.update(chain=works.ALL_NAMES.get(ware, str(ware)), why=why)
            worth = self.place_gold.get(place, self.value(ware))
            if worth is not None:
                because["worth"] = round(worth, 1)
        self.note(
            "decision",
            tick,
            wanted=code,
            purpose=purpose or economy.purpose(code, self.selling),
            because=because,
            around=list(around),
            place=None if place is None else list(place),
            answer=answer,
        )

    def what_for(self, code, chosen, place=None):
        """The purpose of a build in her line for Daniel."""
        if code == STOCKPILE and self.without_stockpile():
            return "ein neues Vorratslager - ohne eines hat nichts, was sie holt und kauft, einen Platz"
        if not chosen:
            return PURPOSE_TEXT[economy.purpose(code, self.selling)]
        ware, why = chosen[1:]
        if why == "worth" and code == works.ARMOURY:
            return (
                "%s zum Verkauf - die Werkstätten dafür kommen gleich danach"
                % (WARES[self.made_of(ware)][0])
            )
        if why == "worth" and code in WORKSHOPS:
            return (
                "%s zum Verkauf - an diesem Platz bringt ein Arbeiter gerechnet %d Gold im Monat"
                % (
                    WARES[self.made_of(ware)][0],
                    round(self.place_gold.get(place, self.value(ware))),
                )
            )
        if why == "worth":
            return "%s zum Verkauf - ein Arbeiter dieser Kette bringt %d Gold im Monat" % (
                WARES[ware][0],
                round(self.value(ware)),
            )
        if why == "trial":
            return (
                "Probe - sie hat noch keine Zahl, was ein Arbeiter mit %s bringt" % WARES[ware][1]
            )
        return PURPOSE_TEXT[PURPOSE_OF[why]]

    def came_of(self, tick, order, result):
        """Into the record: whether the eye showed the building of an order."""
        self.note(
            "outcome",
            tick,
            order_tick=order["tick"],
            wanted=order["code"],
            place=list(order["place"]),
            result=result,
        )

    def standing(self, view):
        """place -> the tile of its keep, for the keeps that stand now. The tiles were asked of the game once
        (located); which of them still stand the eye shows at every view. A place left aside counts as if none stood there."""
        return {
            place: tile
            for place, tile in self.castles.items()
            if place not in self.aside and self.keep_types(view, place)
        }

    def play(self, view, seen=None):
        """One view of the match as her place: the picture of it and what her fighters do, then her castle - what she builds,
        the tax and the rations, whom she recruits. `seen` are the lists of this view (look), or None - then she is
        blind for the units and her fighters keep the orders they have.
        Her fighters come first, and between two questions about her castle they are looked at again (glance): the game
        runs on while she asks it - 23 to 38 questions of about 0.07 seconds at the beginning of a game month. Her
        fighters came last until 26.12.2026. In the 14 records of that night the lists of a place lay more than 80
        ticks apart for 12 to 59 of 100 ticks, 376 at most, and 483 of 953 slaves fell in such a gap (blinde_zeit.txt
        and fragen_ans_spiel.txt in belege/2026-12-26_raubzug)."""
        tick = view["tick"]
        if self.stopped:
            return None
        if not self.keep_types(view, self.slot):
            if self.once("SamurAIs Bergfried steht nicht mehr. Sie baut nicht weiter."):
                self.note("event", tick, name="keep_lost", place=self.slot)
            self.unclaim()
            return None
        with self.part("fighters"):
            picture, trouble = self.sight(view, seen), None
            try:
                self.lead(view, picture)
            except hands.NotStamped:
                raise
            except Exception as error:
                # said like any other trouble of a view, but after the rest of it: she does not stop building for it
                trouble = error
        if self.stopped:
            return None
        self.at_work = True
        try:
            built = self.work(view, picture, seen)
        finally:
            self.at_work = False
        if trouble is not None:
            raise trouble
        return built

    def glance(self, view):
        """Her fighters once more, while she or another place of hers is at work on a castle. `view` is what the eye shows by
        now. Only in the match she plays and only when GLANCE ticks have passed since they were led last: a load, the end of
        the match, her keep lost - all that is for her next look (take)."""
        if not self.due(view):
            return
        self.led = view["tick"]
        seen, _trouble = self.look(view)  # when it cannot be had, her next look says so
        if seen is None:
            return
        self.last = view
        self.snapshot(seen)
        picture = self.sight(view, seen)
        self.lead(view, picture)
        if not self.mustering and picture["buildings"].get(army.POST_TYPE):
            # a peasant stays at her fire until the game hands out work, once in 200 ticks: whoever comes there while she
            # builds is raised before that (probe 21, 27.12.2026: 85 ticks from one look at place 2 to the next)
            self.muster(view, picture)

    def due(self, view):
        """True when her fighters are to be looked at again in the match this view shows."""
        last = self.last
        return bool(
            self.led is not None
            and view["tick"] - self.led >= GLANCE
            and view.get("view") == MATCH_VIEW
            and (view.get("seed"), view.get("map")) == (last.get("seed"), last.get("map"))
            and not (self.outside or self.load_seen(view))
            and self.keep_types(view, self.slot)
            and self.leads(view)
        )

    def sight(self, view, seen):
        """The picture of this view for her fighters, and for what she reckons with on her castle (situation.read)."""
        tick = view["tick"]
        # the list is looked at for her play only while there is somebody to lead or to wait for
        leading = seen is not None and self.leads(view)
        units = situation.units_seen(seen["units"], self.slot) if leading else None
        # how everybody has moved since her view before: only a view with the list of units tells
        # - by the list's own tick: it is read some ticks after the view (the seventh checker's U16)
        moves = self.watch.look(seen["tick"], units) if units else None
        stuck = self.watch.stuck
        keeps = self.standing(view)
        picture = situation.read(view, units, keeps, self.slot, moves, stuck, self.lords)
        self.lords.update(picture["lord_tiles"])
        self.sighted(tick, picture)
        self.foes = [self.castles[place] for place in picture["enemies"] if place in self.castles]
        # the army of each enemy that would have taken most of her men, of all he has had in the field in this
        # match, by kind: what her defence reckons with (army.watch_need)
        for place, kinds in picture["field_kinds"].items():
            if army.harder(kinds, self.field_most.get(place)):
                self.field_most[place] = dict(kinds)
        picture["field_most"] = self.field_most
        if units:
            self.lock(tick, units, self.slot)
            self.see_fall(picture, units)
        if seen and isinstance(seen.get("buildings"), dict):
            picture["building_meta"] = self._update_building_meta(seen["buildings"])
        if seen and picture["home"] is not None:
            listed = seen["buildings"]
            standing = [enemy for enemy in picture["enemies"] if enemy in picture["keeps"]]
            picture["houses"] = raid.houses(listed, standing)
            mine = layout.tiles_of(listed, self.slot)
            picture["estate"] = mine
            picture["struck_unseen"] = self.struck_unseen(tick, picture, listed)
            picture["mine"] = self.houses_were[0]
            picture["doors"] = layout.doors_of(listed, self.slot)
            picture["struck_lately"] = [tile for _tick, tile in self.struck_at]
        picture["posted"] = self.council.afield()
        # what the slaves and assassins of her other places on her side go at counts in her plans: no house is gone for twice
        # (Daniel's critique of 25.12.2026)
        picture["claimed"] = {}
        for place in picture["allies"]:
            for house, chance in self.board.get(place, {}).items():
                none = 1 - picture["claimed"].get(house, 0.0)
                picture["claimed"][house] = 1 - none * (1 - chance)
        # what the assassins of the other places on her side do (strike.heard). And how many of all her places are out against
        # each enemy
        ours = {
            place: front
            for place, front in self.fronts.items()
            if place in picture["allies"] or place == self.slot
        }
        picture.update(army.strike.heard(ours, self.slot))
        picture["lords_full"] = self.lords_full(view)
        picture["rulers"] = self.rulers(view)
        if not picture["blind"] and self.press is not None and self.press.works:
            picture["blows"] = self.press.struck(self.slot)
        out, struck = self.council.strikes.struck(), picture["struck"]
        picture["out"] = {
            enemy: struck.get(enemy, 0) + out.get(enemy, 0) for enemy in {**struck, **out}
        }
        picture["stake"] = self.stake(picture, seen)
        self.posts |= {
            enemy
            for enemy in picture["enemies"]
            if view["buildings"].get("%d:%d" % (enemy, army.POST_TYPE))
        }
        picture["posts"] = self.posts
        picture["his_assassins"] = self.his_assassins(picture)
        # no assassin gets to him while her ring is closed
        safe = self.mason.safe(picture["tick"])
        picture["lord_guard"] = None if safe else army.guard.wanted(picture)
        picture["moat"] = self.moat()
        picture["means"] = self.means(view, picture)
        picture["fills"], picture["spades"] = self.fills, self.council.spades(picture)
        picture["rules"] = self.rules
        self.survey(view, picture, seen)
        return picture

    def _update_building_meta(self, listed):
        """Record live building UID, type, and owner per slot from the snapshot building table."""
        cols = listed.get("columns") or () if isinstance(listed, dict) else ()
        if not all(name in cols for name in ("number", "owner", "type")):
            return {}
        i_nr, i_own, i_typ = cols.index("number"), cols.index("owner"), cols.index("type")
        i_uid = cols.index("uid") if "uid" in cols else None
        i_hp = cols.index("health") if "health" in cols else None
        i_st = cols.index("state") if "state" in cols else None
        building_meta = {}
        for row in listed.get("rows") or ():
            if i_st is not None and row[i_st] == 3:
                continue
            if i_hp is not None and int(row[i_hp]) <= 0:
                continue
            bnr = int(row[i_nr])
            buid = int(row[i_uid]) if (i_uid is not None and row[i_uid] is not None) else 0
            building_meta[bnr] = {
                "uid": buid,
                "type": int(row[i_typ]),
                "owner": int(row[i_own]),
            }
        self._building_meta = building_meta
        return building_meta

    @staticmethod
    def rulers(view):
        """{place: who plays it - the number the game gives this computer lord}: how many soldiers one has when is known from the
        matches against him (garrison.py). Everybody sees who it is by his name."""
        return {p["slot"]: p["current_ai"] for p in view["players"] if hands.seat(p) == "computer"}

    @staticmethod
    def lords_full(view):
        """The health the lord of each place has as long as nobody has struck at him: the game gives those of its computer players more
        or less than a human's (ai/catalog/fight.json, "lords"). Who plays a place everybody sees by its name. A place that is hers
        by both writes was no computer player's any more when its lord appeared."""
        shares = army.FIGHT["lords"]
        return {
            p["slot"]: LORD_HEALTH * shares.get(p["current_ai"], 100) // 100
            if hands.seat(p) == "computer"
            else LORD_HEALTH
            for p in view["players"]
        }

    def see_fall(self, picture, units):
        """Keeps the assassins of her enemies whom she has seen, until they fall before the eyes of her soldiers: her view before
        showed them, and they are gone."""
        living = {unit["nr"]: unit["owner"] for unit in units if unit["type"] == army.ASSASSIN}
        for nr, enemy in self.his_shown.items():
            if living.get(nr) != enemy:
                self.his_known.pop(nr, None)
        self.his_shown = {nr: living[nr] for nr in picture["hostile"] if nr in living}
        for nr, enemy in self.his_shown.items():
            if self.his_known.get(nr) != enemy:
                self.his_known[nr] = enemy
                self.his_met[enemy] = self.his_met.get(enemy, 0) + 1

    def struck_unseen(self, tick, picture, listed):
        """(the tile, how many men) where somebody tears her houses down whom nobody sees, or None. A house that loses health by blows,
        does not burn and has no enemy near it has an assassin at it: anybody can see the damage. Each of them strikes once in
        a round (assassin.py), so the blows of the last one tell how many they are. In probe 17 (27.12.2026) single ones of
        them took one of her farms after the other, and she did nothing. What a fire near by takes is no blow (HEAT): she had
        sent men against assassins who were none (the thirteenth checker).
        A house that is gone and did not burn has had its last blows since her look before: two of them fell a farm, in 186 ticks. In
        probe 34 her looks were farther apart than that, 24 of her farms went, and she saw one of these blows. Of all places those
        who are nearest to her keep count, and whoever is with them there."""
        blows, (were, then) = army.strike.assassin, self.houses_were
        hers = raid.houses(listed, [self.slot])
        rounds = max(1.0, (tick - then) / blows.ROUND) if then is not None else 1.0
        found = []
        for number, house in were.items():
            now = hers.get(number)
            struck, rest = divmod(house.health - (now.health if now else 0), blows.BLOW)
            if now is None:
                # her huts she takes away herself when their trees are gone
                struck = 0 if house.kind == self.types[growth.HUT] else blows.blows_for(house)
                rest = 0
            if struck <= 0 or rest > HEAT or (now or house).burns:
                continue
            seen = any(
                army.distance(at, house.corner) <= army.CLASH for at in picture["hostile"].values()
            )
            if not seen:
                found.append((tick, house.corner, struck / rounds))
        self.houses_were = hers, tick
        self.struck_at += [(tick, tile) for _tick, tile, _struck in found]
        self.struck_at = [one for one in self.struck_at if 0 <= tick - one[0] < RAIDS_COUNT]
        self.struck_houses = [
            one for one in self.struck_houses + found if 0 <= tick - one[0] < blows.ROUND
        ]
        if not self.struck_houses:
            return None
        near = min(
            self.struck_houses, key=lambda one: (army.distance(one[1], picture["home"]), one)
        )[1]
        there = sum(
            struck
            for _tick, tile, struck in self.struck_houses
            if army.distance(tile, near) <= army.lookout.COVERS
        )
        return near, max(1, round(there))

    def his_assassins(self, picture):
        """enemy -> how many assassins he has as far as she knows (aims.Unseen): those her soldiers have seen, less those she has seen
        fall. The same for every enemy, a human or a computer player: she knows what a player at the screen knows
        (docs/FAIRNESS.md). As soon as a soldier of hers stands before his lord she sees who is there: those, and as many as she
        has met since.
        Until 30.12.2026 a human was given as many as she had raised herself, which nothing she saw spoke for - with every assassin
        of hers the guard of her own lord grew -, and a computer player what the game's own file on its lords lets him take
        along, which no player can see."""
        aims, found = army.strike.aims, {}
        for enemy in picture["enemies"]:
            number = sum(whose == enemy for whose in self.his_known.values())
            met, lord = self.his_met.get(enemy, 0), picture["lord_tiles"].get(enemy)
            if lord and any(
                aims.apart(at, lord) <= aims.SEES for at in picture["positions"].values()
            ):
                there = picture["defence_kinds"].get(enemy, {}).get(army.ASSASSIN, 0)
                self.his_home[enemy] = met, there
            then, there = self.his_home.get(enemy, (0, number))
            found[enemy] = aims.Unseen(number, min(number, there + met - then))
        return found

    def means(self, view, picture):
        """What she has for the men a strike waits for (aims.wait): the "gold" beyond her reserve and beyond what the guard and the
        defence of her keep take before them; what comes in for a tick (income);
        all peasants at her "fire"; and the ticks between two who come to her ("arrivals"). And what it
        costs her that they come first (aims.holds_up, strike.first): the peasants at her fire no work waits for ("idle"), how many
        workplaces are "open", and the gold all of those together would bring in a tick ("jobs"). Most of that income is there for men who come first: 140 of 184 gold a month in the middle of 30 records, when
        only the wood for new buildings waits for them (einkommen_fuer_maenner.txt, 27.12.2026)."""
        gold, income = picture["gold"], self.income()
        self.wealth.append((view["tick"], gold + self.goods_worth(picture["goods"])))
        s = economy.counted(picture, view, self.slot, self.types)
        return {
            "gold": max(
                0,
                gold
                - army.GOLD_RESERVE
                - self.price_of_men("defence", "lord_guard")
                - (0 if self.strike_first else self.castle_gold),
            ),
            "income": income,
            "fire": s["peasants"],
            "open": s["open_jobs"],
            "jobs": self.would_bring(picture, growth.waiting(view, self.slot, self.types)),
            "idle": army.at_hand(picture, s["peasants"], s["open_jobs"]),
            "arrivals": army.ticks_per_peasant(picture["popularity"]),
            "back": self.back,
            "pays": self.next_pays,
            "wants": self.castle_gold,
            "stands": mason.stands(view["tick"]),
        }

    def goods_worth(self, goods):
        """What the market pays for all that lies in her stores."""
        return sum(pieces * (self.prices or {}).get(ware, 0) for ware, pieces in goods.items())

    def pays(self, tick, gold):
        """She has ordered something for so much gold: men, wood, stone, a building. What her people eat and drink is not paid from
        what she earns: it lowers it."""
        self.paid.append((tick, gold))

    def income(self):
        """The gold that comes in for a tick, over the game month before her last look: what her gold and her goods were worth then,
        and all she has paid in between, against what they were worth at its beginning. What she sells was hers before, so the goods
        of the start are no income. Up to 27.12.2026 she counted only by how much her gold rose from look to look; what came in
        and was spent before the next one she never saw. In probe 43 she thought at tick 5,916 that 26 more men took 127,381
        ticks, and went with those she had (belege/2026-12-26_raubzug/einkommen_geglaubt.txt)."""
        if len(self.wealth) < 2:
            return 0.0
        last, has = self.wealth[-1]
        old = [at for at, (tick, _) in enumerate(self.wealth) if last - tick >= economy.MONTH_TICKS]
        self.wealth = self.wealth[old[-1] if old else 0 :]
        since, had = self.wealth[0]
        self.paid = [paid for paid in self.paid if paid[0] >= since]
        # what was ordered at the last look or later it does not show yet
        paid = sum(gold for tick, gold in self.paid if tick < last)
        return max(0.0, has - had + paid) / max(last - since, economy.MONTH_TICKS)

    def would_bring(self, picture, waiting):
        """The gold so many workplaces ({code name: how many}) would bring in a tick, by what a worker of their chain brings (value). A
        woodcutter at the price she buys wood at (dear); an inn or a well nothing."""
        worths = {ware: self.value(ware) or 0.0 for ware in works.CHAINS}
        worths.update(self.dear(picture, worths))
        best = {}
        for ware, chain in works.CHAINS.items():
            for code in chain:
                best[code] = max(best.get(code, 0.0), worths[ware])
        month = sum(best.get(code, 0.0) * number for code, number in waiting.items())
        return month / economy.MONTH_TICKS

    def stake(self, picture, seen):
        """The gold all she has is worth: what lies in her chest, her houses and her fighters (aims.prize)."""
        houses = raid.houses(seen["buildings"], [self.slot]) if seen else {}
        prices = army.strike.aims.SOLDIER
        men = sum(prices.get(kind, 0) for kind in picture["kinds"].values())
        return picture["gold"] + sum(house.worth for house in houses.values()) + men

    def price_of_men(self, *purposes):
        """The gold for those who are missing for these purposes (army.needs)."""
        return sum(
            need["missing"] * army.PRICE[need["unit_type"]]
            for need in self.open_needs
            if need["purpose"] in purposes
        )

    def work(self, view, picture, seen):
        """What this view brings for her castle: her books, her stockpile, whom she recruits, what she builds, her market."""
        # her trees and the places the game has named are asked for once a view
        self.trees_read, self.known_places = False, {}
        self.doors, self.other_doors, self.built = None, None, []
        self.stores, self.huts, self.farms = [], [], None
        self.wells, self.own_tiles, self.corners = [], None, None
        self.piles, self.quarries, self.slots = [], [], None
        self.fletchers, self.stone_piles, self.tethers, self.blocks = [], [], [], []
        self.hut_numbers, self.shop_sites, self.far_doors, self.wood_at = {}, set(), set(), []
        self.to_clear, self.elsewhere = None, None
        if seen:
            self.castle_seen(seen["buildings"])
            self.since_when(view["tick"])
            self.losses(view["tick"], seen["buildings"])
        with self.part("books"):
            self.settle_builds(view)
            self.books(view, picture)
        self.open_needs, self.mustered = [], 0
        with self.part("ground"):
            self.divide(view, picture)
            moving = self.moving(view, picture, seen)
        if moving:
            return None  # her old stockpile is torn down and not gone yet: the wood the eye still shows is gone with it
        with self.part("recruits"):
            self.muster(view, picture)
        with self.part("workshops"):
            self.lay_out(view, picture)
        with self.part("building"):
            built = self.build_and_move(view, picture)
            self.clear_ground(view, picture, seen)
            self.empty_huts(view, picture, seen)
            self.tools(view, picture)
        with self.part("defences"):
            self.fortify(view, picture, built)
            self.settled = self.settled or not self.opening
            self.rampart(view, picture, seen)
            self.granary_moat(view, picture)
        with self.part("market"):
            self.provide(view, picture)
            self.supply(view, picture)
            self.trade(view, picture)
        return built

    def survey(self, view, picture, seen):
        """The map of ways for her raids and her strikes, as far as it is due, and what they have to fear on it. When the game
        does not answer, nobody sets off until she asks again, a game month later."""
        tick, picture["scene"] = view["tick"], None
        # with the last of them beaten those who are out against him are still to hear it (Strikes.decide)
        goals = (
            any(e in picture["keeps"] for e in picture["enemies"]) or self.council.strikes.squads
        )
        if picture["houses"] is None or not goals:
            return
        if self.roads.map is None:
            # Whom she raises goes by what there is to have (ai/brain/aims.py): so from the post on where they are raised, and once
            # there is something to go at. Not before: for the whole map the game stands still for 0.4 seconds, and she reckons
            # on it for longer (BEFEHLE.md, wegkarte)
            men = any(kind in (army.ASSASSIN, army.SLAVE) for kind in picture["kinds"].values())
            post = situation.owned(view["buildings"], self.slot).get(army.POST_TYPE)
            if not (men or post) or not (picture["houses"] or picture["lord_tiles"]):
                return

        def ask(low, high):
            return self.hands.ground(self.read_file, low, high)

        stands = {*self.standing(view), *self.aside}
        gone = [tile for place, tile in self.castles.items() if place not in stands]
        picture["gone"] = len(gone)
        try:
            self.roads.look(tick, seen["buildings"], self.foes, ask, seen.get("flames"), gone)
            if self.roads.map is not None:
                for (
                    sides
                ) in self.council.strikes.ground:  # where her slaves fill in a moat at this moment
                    self.roads.again(sides, ask)
        except (hands.NoAnswer, ValueError):
            self.note("event", tick, name="ways_unknown")
        if self.roads.map is None:
            return
        reckoned = []

        def scene():
            """What her men have to fear at this picture: reckoned once, and only when one of them needs it."""
            if not reckoned:
                # one tile does for all who stand so near to it: it says only which shooters are looked at
                men = {
                    tuple(at // 8 * 8 for at in picture["positions"][nr])
                    for nr, kind in picture["kinds"].items()
                    if kind in (army.ASSASSIN, army.SLAVE) and nr in picture["positions"]
                }
                keeps = [picture["keeps"][e] for e in picture["enemies"] if e in picture["keeps"]]
                lords = list(picture["lord_tiles"].values())
                reckoned.append(
                    self.roads.scene(
                        picture["hostile"],
                        picture["hostile_kinds"],
                        lords,
                        [*men, *keeps],
                        self.slot,
                        {self.slot, *picture["allies"]},
                    )
                )
            return reckoned[0]

        picture["scene"] = scene

        def ground(tiles):
            """For each tile the one where a shooter of hers can stand who walks there from her keep, None when he cannot."""
            road, team = self.roads.map, {self.slot, *picture["allies"]}
            on_map = roads.ways.on_map
            stand = [
                road.footing(t, self.home, army.ARAB_ARCHER) if on_map(t) else None for t in tiles
            ]
            start = road.footing(army.beside(self.home), self.home, army.ARAB_ARCHER)
            goals = {t for t in stand if t is not None}
            found = road.ways(army.ARAB_ARCHER, start, goals, team=team) if goals else {}
            return [t if t is not None and found[t] is not None else None for t in stand]

        picture["ground"] = ground

    def divide(self, view, picture):
        """Once a match, before she builds anything: how the ground around her keep is divided (ai/brain/ground.py) -
        where her stockpile, her granary and her living quarter go. Only while nothing of hers works from her
        stockpile yet: in a castle that is under way it stays where it is, and her houses go where they went before.
        Three questions about the whole ground at once. One that stays without an answer is not asked again - it is as
        wide as the widest place search -, and she builds as she did without it."""
        if self.divided or not self.slots or self.trees is None or not self.deposits:
            return
        self.divided = True
        tick, bare = view["tick"], all(not self.count(view, code) for code in IN_USE)
        if not bare or len(self.slots) != ground.PARTS:
            return
        today = tuple(min(tile[axis] for *_rest, tile in self.slots) for axis in (0, 1))
        reach = min(self.reach, ground.MAPPED)
        hut, farm = self.table[growth.HUT], self.table[growth.APPLE_FARM]
        try:
            low, places = self.hands.free_ground(
                self.read_file, hut, ground.STOCKPILE_SIDE, self.home, reach
            )
            orchards = self.hands.free_ground(self.read_file, farm, farm["b"], self.home, reach)[1]
            areas = self.hands.areas(self.read_file, self.home, reach)[1]
        except hands.NoAnswer:
            self.say(
                "Takt %d: Die Frage nach allen freien Plätzen blieb ohne Antwort. Ihr Vorratslager bleibt, wo es "
                "steht." % tick
            )
            self.note("event", tick, name="ground_unknown")
            return
        stone, ore = self.deposits["stone"], self.deposits["iron"]
        middle = tuple(today[axis] + ground.STOCKPILE_SIDE // 2 for axis in (0, 1))
        land = ground.Land(low, places, orchards, stone + ore, areas, middle)
        others = [tile for place, tile in self.castles.items() if place != self.slot]
        worker = max((v for v in map(self.value, works.CHAINS) if v is not None), default=0)
        prices = {works.NAMES[w]: self.prices.get(w, 0) for w in GROUND_WARES}
        prices["wood"] = self.buying.get(works.WOOD, self.prices.get(works.WOOD, 0))
        trees = layout.hers_to_fell(self.trees, self.home, self.reach)
        worth = ground.Worth(trees, stone, ore, prices, worker)
        granary = (self.stores + self.ordered_at(growth.GRANARY) + [None])[0]
        archers = [(keep, max(situation.RANGE.values())) for keep in self.foes]
        plan = ground.divided(land, worth, today, self.home, others, granary, archers)
        self.depot_at, self.quarter_at = plan["stockpile"], plan["quarter"]
        self.granary_at, self.fields = plan["granary"], plan["fields"]
        self.yard = ground.yard(self.depot_at)
        gold = [round(plan["before"]), round(plan["gold"])]
        if plan["moves"]:
            self.move = {"number": self.blocks[0][0], "from": today, "torn": None, "gold": gold}
            self.move["empties"] = False
        else:
            self.say(
                "Takt %d: Ihr Vorratslager bleibt, wo es steht: Kein freier Platz bis %d Felder um ihren Bergfried "
                "bringt bei Holz, Eisen und Stein genug mehr." % (tick, ground.SEARCH)
            )
        self.note(
            "event",
            tick,
            name="ground_divided",
            stockpile=list(self.depot_at),
            granary=list(self.granary_at) if self.granary_at else None,
            quarter=list(self.quarter_at),
            fields=[list(field) for field in self.fields],
            worth=gold[1],
            before=gold[0],
        )

    def moving(self, view, picture, seen):
        """Her stockpile goes to the place she has reckoned: the old one is torn down, and the new one is ordered
        before anything else (pile_due) - at this view, as soon as the game offers its place: beside a stockpile
        that stands it takes no other one. True while the old one is torn down and still there: then she waits.
        She does not tear it down while more lies in it than she cares to lose: wood she builds with first, and with
        other wares in it, or once her opening stands, it stays for good. Nor with an enemy near."""
        move = self.move
        if move is None:
            self.where_it_stands()
        if move is None or self.slots is None:
            return False
        tick, still = view["tick"], move["number"] in [number for number, _uid in self.blocks]
        if move["torn"] is None:
            if not still:
                self.move = None  # gone without her: a new one goes to the place she has reckoned (pile_due)
                return False
            worth = {}  # what lies in it, by ware, in gold
            for ware, pieces, _limit, _tile in self.slots:
                if pieces:
                    price = max(self.prices.get(ware, 0), (self.buying or {}).get(ware, 0))
                    worth[ware] = worth.get(ware, 0) + pieces * price
            lying = sum(worth.values())
            if lying - worth.get(works.WOOD, 0) > LEFT_BEHIND:
                self.stays(tick, "Im Lager liegt Ware, mit der sie nicht baut")
                return False
            # and what she has bought and not seen come in yet would be lost with it
            coming = self.on_the_way(picture["goods"], tick)
            near = self.foe_near(view, picture, seen, move["from"])
            # with only wood in the way she builds with it, and buys none until the stockpile has moved (build)
            move["empties"] = not near
            if lying > LEFT_BEHIND or coming or near:
                if move.get("begun") and not self.opening:
                    self.stays(tick, "Ihre ersten Gebäude stehen, und im Lager liegt zu viel")
                move["begun"] = True
                return False
            return self.tear_down(tick, picture, lying)
        if still:
            if self.order_ticks is not None and tick - move["torn"] > self.order_ticks:
                self.stays(tick, "Das Spiel hat es nicht abgerissen")
                return False
            return True
        self.move = None
        return False

    def castle_seen(self, listed):
        """Everything she draws from a list of buildings: where hers stand, and which ground is taken. Each look into the
        list renews all of it, the second look of a view too (look_again): with her stockpile alone renewed there she
        ordered onto the ground of what had just come to stand (rehearsals of 26.12.2026). The places the game has named
        are older than the list and forgotten: nothing else says that one of them is taken by now."""
        self.known_places = {}
        self.doors = layout.doors(listed)
        self.built = layout.footprints(listed, self.sizes)
        self.stores = layout.owned(listed, self.slot, self.types[growth.GRANARY])
        self.huts = layout.owned(listed, self.slot, self.types[growth.HUT])
        self.farms = layout.by_age(listed, self.slot, self.types[growth.APPLE_FARM])
        self.stock_seen(listed)
        self.quarries = layout.by_age(listed, self.slot, self.types[works.QUARRY])
        self.own_tiles = layout.tiles_of(listed, self.slot)
        self.corners = layout.corners(listed, self.slot)
        self.stone_piles = layout.heaps(listed, self.slot, STONE_PILE)
        self.tethers = layout.owned(listed, self.slot, self.types[works.OX_TETHER])
        self.fletchers = layout.marked(listed, self.slot, self.types[works.FLETCHER])
        self.hut_numbers = layout.numbered(listed, self.slot, self.types[growth.HUT])
        in_blocks = [self.types[code] for code in IN_BLOCKS]
        self.shop_sites = {at for kind in in_blocks for at in layout.owned(listed, self.slot, kind)}
        self.other_doors = layout.doors(listed, set(in_blocks))
        self.far_doors = (
            layout.doors(listed, {self.types[growth.HUT], self.pile_type, *in_blocks}) or set()
        )
        self.wood_at = layout.fetched_at(listed, self.slot, self.pile_type, works.WOOD)
        if layout.burning(listed, self.slot):
            self.burned = True
        if economy.WELL in self.types:
            self.wells = layout.owned(listed, self.slot, self.types[economy.WELL])
        pit = self.table.get(castle.PIT)
        self.pit_tiles = layout.owned(listed, self.slot, pit["laufzeit"]) if pit else None

    def since_when(self, tick):
        """Notes since when each workplace has stood whose ware is reckoned by its way: until its first load is in, nothing
        that is missing speaks against it (expected)."""
        since, codes = self.work_since, (growth.HUT, *SOURCES.values())
        self.work_since = {
            (code, at): since.get((code, at), tick)
            for code in codes
            for at in self.corners.get(self.types[code], ())
        }

    def losses(self, tick, listed):
        """Which of her buildings are gone since her last look: she herself tears down nothing but her stockpile. One that burned then
        has burned down, any other fell to somebody's hands."""
        stand = layout.standing(listed, self.slot)
        self.raided += [
            (tick, kind, burned)
            for at, (kind, burned) in sorted(self.stood.items())
            if at not in stand and kind in raid.WORTH
        ]
        self.stood = stand

    def stock_seen(self, listed):
        """Her stockpile as this list of buildings shows it: its parts and what lies in them. Once it is gone, what the
        game said of the place for a further block - that one has to touch a block that stands - says nothing of a new
        one: she had waited for it until the next month (the tenth checker's V10)."""
        stood = self.stockpile_stood
        self.piles = layout.owned(listed, self.slot, self.pile_type)
        self.slots = layout.parts(listed, self.slot, self.pile_type)
        self.blocks = layout.marked(listed, self.slot, self.pile_type)
        self.stockpile_stood = bool(self.piles)
        if stood and not self.piles:
            self.no_place.discard(STOCKPILE)

    def build_and_move(self, view, picture):
        """What she orders at this view - and while her stockpile is to move, the move right behind it.
        The wood of her start comes in a piece every four ticks: at a view 42 ticks after the one before there lies more
        than she cares to lose (moving), and at the next one again, until her opening stands and the stockpile stays.
        With the gaps between the views of Daniel's slowest match of 25.12.2026 it moved in 11 of 20 openings on place 2
        and in 5 of 20 on place 3 (the tenth checker's V3). So she builds with what lies there, looks into the store
        again, and tears it down in the same view once that wood is used."""
        built = self.build(view, picture)
        for _round in range(ROUNDS):
            if self.move is None or self.move["torn"] is not None:
                break
            view, seen = self.look_again(view, picture)
            if seen is None or self.moving(view, picture, seen):
                break
            more = self.build(view, picture)
            built = built + more
            if not more:
                break
        return built

    def look_again(self, view, picture):
        """(the view, the lists) once the game has carried out what she ordered at this view, or after LOOKS looks: her
        buildings and her store as they are then, in the picture too, and the orders that came about settled. No lists
        when an answer stays out - her next view goes on from there."""
        for _look in range(LOOKS):
            try:
                seen = self.lists(view["tick"])
            except (hands.NoAnswer, ValueError):
                return view, None
            listed = seen["buildings"]
            stand = set(layout.tiles_of(listed, self.slot))
            if all(order["place"] in stand for order in self.orders):
                break
        self.castle_seen(listed)
        hers = {"%d:%d" % (self.slot, kind): len(at) for kind, at in self.corners.items()}
        view = dict(view, buildings={**view["buildings"], **hers})
        self.settle_builds(view)
        picture["buildings"] = situation.owned(view["buildings"], self.slot)
        picture["wood"] = sum(n for ware, n, *_ in self.slots or () if ware == works.WOOD)
        picture["goods"] = {**picture["goods"], works.WOOD: picture["wood"]}
        return view, seen

    def where_it_stands(self):
        """Her stockpile may have come to stand beside the tile she had reckoned: what she carries goes to the one that
        stands, and the ground around that one is kept."""
        corners = layout.blocks(self.piles) or self.piles
        if self.depot_at is None or not corners or self.depot_at in corners:
            return
        self.depot_at = hands.nearest(corners, self.depot_at)
        if self.yard is not None:
            self.yard = ground.yard(self.depot_at)

    def tear_down(self, tick, picture, lying):
        """The order itself, and the look whether the old stockpile is gone (moving)."""
        move = self.move
        try:
            taken = self.hands.tear_down(move["number"])
        except hands.NotStamped:
            self.halt(tick, "Der Abriss ihres Vorratslagers")
            return True
        if not taken:
            self.stays(tick, "Das Spiel hat den Abriss nicht angenommen")
            return False
        move["torn"] = self.given(tick)
        self.say(
            "Takt %d: reißt ihr Vorratslager bei (%d,%d) ab und setzt es neu nach (%d,%d). Zweck: kürzere Wege für "
            "Holz, Eisen und Stein - gerechnet %d statt %d Gold im Monat, wenn alles in ihrer Reichweite genutzt wird. "
            "Was darin lag, ist verloren: Ware für %d Gold."
            % ((tick,) + move["from"] + self.depot_at + (move["gold"][1], move["gold"][0], lying))
        )
        self.note(
            "event",
            tick,
            name="stockpile_torn_down",
            stockpile=list(move["from"]),
            lost=round(lying),
        )
        # the game's own list says when it is gone. A free place for the new one does not: right beside a stockpile
        # that stands it lets a further block stand at any time
        for _look in range(LOOKS):
            listed = self.hands.where(self.types[STOCKPILE])
            if move["number"] not in [number for number, *_rest in listed]:
                break
        else:
            return True
        # it is gone, and with it what lay in it: the eye shows that at her next view
        for ware, pieces, _limit, _tile in self.slots:
            if ware in picture["goods"]:
                picture["goods"][ware] = max(0, picture["goods"][ware] - pieces)
        picture["wood"] = picture["stone"] = 0
        self.move, self.piles, self.slots = None, [], []
        return False

    def stays(self, tick, why):
        """Her stockpile stays where it is after all: what she carries goes there."""
        self.depot_at, self.yard, self.move = self.move["from"], None, None
        self.say("Takt %d: %s. Ihr Vorratslager bleibt, wo es steht." % (tick, why))
        self.note("event", tick, name="stockpile_stays")

    def foe_near(self, view, picture, seen, corner):
        """Whether an enemy's fighter stands within FOE_NEAR tiles of the building with this corner. Her picture holds
        the units only while she has somebody to lead (play): without, the list of this view is read for this alone."""
        hostile = picture["hostile"]
        if seen is not None and not self.leads(view):
            units = situation.units_seen(seen["units"], self.slot)
            told = situation.read(view, units, self.standing(view), self.slot, None)
            hostile = told["hostile"]
        near = FOE_NEAR + ground.STOCKPILE_SIDE
        return any(layout.distance(at, corner) <= near for at in hostile.values())

    def count(self, view, code):
        """How many buildings of this kind the eye shows for her."""
        return view["buildings"].get("%d:%d" % (self.slot, self.types.get(code, -1)), 0)

    def depot(self):
        """The tile her wares are carried to: the place she has chosen for her stockpile, else where it stood when she
        first saw it in the list - a view without the list must not send a hut to other trees -, else her keep."""
        if self.depot_at is None and self.piles:
            self.depot_at = hands.nearest(self.piles, self.home)
        return self.depot_at or self.home

    def sighted(self, tick, picture):
        """Her line when an army is heading for her castle: whose it is, how many, and when it is there if it goes
        on as it goes - once a game month for each enemy. Two men are no army: a band of at least SIGHTED fighters.
        She knows it from how they have moved since her view before (watch.py), not from an order she reads."""
        month = tick // economy.MONTH_TICKS
        for band in picture["bands"]:
            size = len(band["units"])
            if band["heads_for"] != self.slot or size < SIGHTED:
                continue
            if band["ticks"] > situation.alarm(size):
                continue  # still so far off that its course may turn: her picture does not count it yet either
            key = (band["owner"], month)
            if key in self.sightings:
                continue
            self.sightings.add(key)
            self.say(
                "Takt %d: Ein Heer von Platz %d hält auf ihre Burg zu: %d Kämpfer. Bei diesem Tempo steht es in "
                "rund %d Takten vor ihrem Bergfried." % (tick, band["owner"], size, band["ticks"])
            )

    def halt(self, tick, what):
        """A command went into the game without her place as its sender: it may act for another player - spend his
        gold, move his units. She sends nothing more in this match."""
        if self.stopped:
            return
        self.stopped = True
        self.rest_hand()
        self.say(
            "Takt %d: HALT. %s ging ohne SamurAIs Absender ins Spiel und kann für einen anderen Spieler gelten. Sie "
            "sendet in diesem Gefecht nichts mehr." % (tick, what)
        )
        self.note("event", tick, name="stopped", place=self.slot)

    def month_ended(self, view, picture):
        """At her first view of a new game month: by how much her food stock and her people changed since her first
        view of the month before - {"food": ..., "people": ..., "whole": ...}. "whole" is False for the month she
        came into the match in: she did not see its beginning, and in a fresh match the start goods arrive in it
        (BEFEHLE.md section 16: 2000 gold at about tick 800). Else None; also at her first view of a match and after
        a load to an earlier month."""
        now = {
            "index": view["tick"] // economy.MONTH_TICKS,
            "food": picture["food"],
            "people": picture["population"],
        }
        before, self.month = self.month, now
        if before is None or now["index"] < before["index"]:
            now["first"] = True
            return None
        if now["index"] == before["index"]:
            self.month = before
            return None
        return {
            "food": now["food"] - before["food"],
            "people": now["people"] - before["people"],
            "whole": not before.get("first"),
        }

    def books(self, view, picture):
        """Her books by the game's month, closed at her first view of a new month and before anything else is done
        in it: whether her castle grew, what she sold, the wood she built with, what a worker of each chain brought
        (close_month), and - from a month she saw begin - the ration level for the month that begins. `self.ended`
        holds the month that has just ended for this view (month_ended), None at every other view and for the month
        she came into the match in: the start goods that trickle in then are no harvest.
        Between two views she counts what came into her store: every piece by which her stock of a ware is higher
        than at her view before. A sale and what her people eat make a stock smaller and take nothing from that count."""
        goods = picture["goods"]
        again = self.month is None or view["tick"] // economy.MONTH_TICKS < self.month["index"]
        ended = self.month_ended(view, picture)
        if (
            again
        ):  # her first view of the match, or a load to an earlier month: nothing to count on from
            self.made, self.seen_goods, self.staff, self.month_goods = {}, None, None, None
            self.piled, self.fed = set(), set()
        if self.seen_goods is not None:
            for ware, pieces in goods.items():
                gain = pieces - self.seen_goods.get(ware, 0)
                if gain > 0:
                    self.made[ware] = self.made.get(ware, 0) + gain
        self.seen_goods = dict(goods)
        if self.bought_at is not None and self.stock(goods, works.WOOD) > self.bought_at[0]:
            self.bought_at = (
                None  # it has come: what she builds with it makes her store no "still on its way"
            )
        # of the month that ends with this view, before close_month empties her counts: the food she saw
        # come in and the food she bought - what she has bought
        # and not seen come in yet is not in her store, and belongs to the month in which it comes
        food_in = sum(self.made.get(ware, 0) for ware in works.FOOD)
        came = self.bought_and_come(goods, view["tick"])
        food_bought = sum(came.get(ware, 0) for ware in works.FOOD)
        low = picture["food"] if self.food_low is None else min(self.food_low, picture["food"])
        month_low = low  # the least food in her store at her views of the month that ends
        if ended or self.staff is None:
            # the view that closes the month counts for it too (the fifth checker's S9: a store empty at the close
            # still read as "never empty")
            self.food_low = low
            if self.huts:
                self.read_trees()  # what the huts bring from now on hangs on the trees that are left
            self.close_month(view, picture, bool(ended and ended["whole"]), ended)
            low = picture["food"]  # the least food in her store at her views of the month that runs
        self.food_low = low
        if ended:
            # settled once a month, like the rations: while it also followed the free room in her houses at every
            # view, each new hovel turned it on and full houses turned it off again - five tax changes within 200
            # ticks in team probe 12 (the second checker's P9, 24.12.2026)
            self.growing = ended["people"] > 0 or picture["population"] < picture["housing"]
            ended["food"] += self.sold_food  # what she sold of it she had grown too
            if self.sales:
                sold = ", ".join(
                    "%d %s" % (n, WARES[ware][0]) for ware, n in sorted(self.sales.items())
                )
                self.say("Takt %d: Im letzten Monat am Markt verkauft: %s." % (view["tick"], sold))
            self.sold_food, self.sales = 0, {}
            # what the map had no place for a month ago she asks for again: fire and the axe make room
            self.no_place -= self.full
            self.full, self.shop_refused = set(), set()
            self.full_trees = set()  # trees fall and huts go: places come free
            self.dry = set()
            # the wood of an order that is still open leaves her store in the month that begins
            still = self.committed()
            most = max(self.wood_most or 0, self.wood_built - still)
            self.wood_used.append(self.wood_built - still)
            self.wood_built, self.wood_most = still, most
            if not ended["whole"]:
                ended = None
        if self.rations is None or ended:
            made = None
            if ended:
                # what her farms brought: what her stock grew by and what she sold of it (ended["food"]) and what
                # her people ate meanwhile, by the game's food clock - less what she bought, which is no harvest.
                # A store that stood empty at one of her views: her people did not eat their fill, and all she
                # knows is what she saw come in (the sixth checker's T4: with no farm at all her books said
                # 17 pieces brought, she was "not hungry" and lived on bought food)
                people = picture["population"] - ended["people"] / 2
                eaten = economy.eaten_a_month(people, picture["rations"], rules=self._eco_rules())
                grown = ended["food"] + eaten if month_low > 0 else max(ended["food"], food_in)
                made = max(0, grown - food_bought)
            self.food_brought = made
            self.rations, _tax, gold, self.fed_by = economy.household(
                picture,
                self.growing,
                self.food_price(picture),
                made=made,
                buy=self.food_cost(picture),
                gold=max(0, picture["gold"] - army.GOLD_RESERVE),
                rules=self._eco_rules(),
            )
            # only a level she reckoned from a month of her own names its gold
            self.gold_left = None if made is None else gold
        self.ended = ended

    def on_the_way(self, goods, tick):
        """ware -> the pieces of her last purchase of it that have not shown in her store yet and whose time is not
        over."""
        bought = dict(self.awaited)
        if self.bought_at is not None:
            bought[works.WOOD] = self.bought_at
        return {
            ware: pieces
            for ware, (before, since, pieces) in bought.items()
            if self.stock(goods, ware) <= before
            and (self.order_ticks is None or tick - since <= self.order_ticks)
        }

    def committed(self):
        """The wood of the buildings she has ordered and the eye does not show yet: it still lies in her store."""
        return sum(self.cost[order["code"]] for order in self.orders)

    def stock(self, goods, ware):
        """Her stock of a ware at this view, without the wood her open orders will take."""
        return goods.get(ware, 0) - (self.committed() if ware == works.WOOD else 0)

    def bought_and_come(self, goods, tick):
        """ware -> the pieces she bought in the month that runs, without the ones still on their way."""
        waiting = self.on_the_way(goods, tick)
        return {w: max(0, pieces - waiting.get(w, 0)) for w, pieces in self.bought.items()}

    def food_price(self, picture):
        """What the market pays for a piece of the food she has most of. 0 without a market or before she has read
        its prices: food she cannot sell costs her nothing to eat."""
        if not self.prices or not picture["buildings"].get(economy.MARKET_TYPE):
            return 0
        goods = picture["goods"]
        kind = max(works.FOOD, key=lambda ware: (goods.get(ware, 0), ware))
        return self.prices.get(kind, 0)

    def close_month(self, view, picture, whole, ended=None):
        """What a worker of each chain brought in the game month that has ended: the pieces of the chain's ware that
        came into her store, at the price the market pays, shared among the people who worked in the chain - the
        mean of their number at the month's start and at its end. Only a month she saw whole counts, and a chain
        only from the first month in which its ware came in: a wheat farm whose first corn still grows is not a
        chain that brings nothing. Into the record, into the file of her month ends (her experience for later
        matches), and said.
        And which piles have grown in that month though no new workshop began to take from them (`piled`): only
        from such a pile she feeds another workshop (works.stage) - in team probe 17 (25.12.2026) 18 bakeries stood
        at the flour of one wheat farm, built while that pile was above its level of the month's start."""
        tick = view["tick"]
        have = economy.numbers(view, self.slot, self.types)["have"]
        workers = situation.owned(view["units"], self.slot)
        # a purchase that has not shown in her store yet comes in in the month that begins: it is bought there. Until
        # the seventh checker's U10 (25.12.2026) it was taken off this month's harvest and off the next one's too -
        # and wood was bought a second time at once
        waiting = self.on_the_way(picture["goods"], tick)
        self.bought = self.bought_and_come(picture["goods"], tick)
        eco_rules = self._eco_rules()
        chains = self.active_chains()
        active_names = self.active_names()
        staff = {ware: works.staffed(ware, have, workers, rules=eco_rules) for ware in chains}
        worth, people, made = {}, {}, {}
        wood_due = self.wood_due(tick, have, workers)
        raided_month = any(tick - r_tick <= economy.MONTH_TICKS for r_tick, *_ in self.raided)
        if whole and self.staff is not None and self.prices:
            # the wood a workshop took from her stockpile, at what wood costs her: what she pays at the market in
            # a month in which she bought wood, else what the market would have paid her for it
            wood_price = self.prices.get(works.WOOD, 0)
            if self.bought.get(works.WOOD) and self.buying:
                wood_price = self.buying.get(works.WOOD, wood_price)
            iron_price = self.prices.get(works.IRON, 0)
            if self.bought.get(works.IRON) and self.buying:
                iron_price = self.buying.get(works.IRON, iron_price)
            self.wood_cost = wood_price
            self.iron_cost = iron_price
            for code, ware in WORKSHOPS.items():
                reckoned = self.shop_pieces(code, tick - economy.MONTH_TICKS)
                came = [
                    max(0, self.made.get(made, 0) - self.bought.get(made, 0))
                    for made in (ware, *works.ALSO_MADE.get(ware, ()))
                ]
                if reckoned:
                    self.shop_months.setdefault(ware, []).append((sum(came), reckoned))
            food = self.food_made(picture, ended, workers)
            should = dict(self.should_bring)
            if wood_due is not None:
                should[works.WOOD] = wood_due
            for ware in chains:
                # what she bought came into her store too: it is no harvest
                pieces = max(0, self.made.get(ware, 0) - self.bought.get(ware, 0))
                if ware == works.WOOD:
                    pieces = max(pieces, self.wood_made(picture))
                pieces = max(pieces, food.get(ware, 0))
                if ware in should:
                    self.shop_months.setdefault(ware, []).append((pieces, should[ware]))
                if not self.staff.get(ware) or ware not in self.prices:
                    continue
                if not pieces and not works.complete(ware, workers, rules=eco_rules):
                    continue
                if not pieces and ware not in self.sums:
                    self.barren[ware] = self.barren.get(ware, 0) + 1
                    if self.barren[ware] < RECENT:
                        continue
                crew = (self.staff[ware] + staff[ware]) / 2
                income = pieces * self.prices[ware]
                wood = works.wood_in(ware, pieces, rules=eco_rules)
                iron_used = 0.0
                if ware in works.IRON_TAKEN:
                    deliv = (
                        works.A_ROUND
                        if eco_rules is None
                        else corpus.effective_delivery(eco_rules, ware, 0)
                    )
                    if deliv:
                        iron_used = pieces * works.IRON_TAKEN[ware] / deliv
                for other in works.ALSO_MADE.get(ware, ()):
                    more = max(0, self.made.get(other, 0) - self.bought.get(other, 0))
                    income += more * self.prices.get(other, 0)
                    wood += works.wood_in(other, more, rules=eco_rules)
                    pieces += more
                gold = works.worth(1, income, crew, wood * wood_price + iron_used * iron_price)
                self.sums.setdefault(ware, []).append(gold)
                if not self.frozen:
                    self.yield_mem.observe(
                        self.rules,
                        ware,
                        self._estimate_chain_distance(ware),
                        gold,
                        workers=crew,
                        fear_level=int(picture.get("fear_level", 0) or 0),
                        raided=raided_month,
                        storage_blocked=bool(self.no_room),
                    )
                name = active_names[ware]
                worth[name], people[name], made[name] = round(gold, 1), crew, pieces
        if worth:
            index = tick // economy.MONTH_TICKS
            self.note("month", tick, index=index, made=made, people=people, worth=worth)
            row = {
                "game": self.effective_game_key(),
                "balance_fingerprint": corpus.balance_fingerprint(self.rules),
                "map": view.get("map"),
                "tick": tick,
            }
            if not self.frozen:
                remember(self.experience, dict(row, worth=worth, people=people, books=BOOKS))
            best = sorted((ware for ware in chains if active_names[ware] in worth), key=self.value)
            self.say(
                "Takt %d: Monatsabschluss. Ein Arbeiter brachte im letzten Monat: %s."
                % (
                    tick,
                    ", ".join(
                        "%s %d Gold" % (WARES[w][0], round(worth[active_names[w]]))
                        for w in reversed(best)
                    ),
                )
            )
        self.should_bring = self.expected(tick, have, workers)
        if self.month_goods is not None:
            start = self.month_goods
            grown = {w for w, pieces in picture["goods"].items() if pieces > start.get(w, 0)}
            self.piled = grown - self.fed
        self.fed = set()
        self.staff, self.made, self.month_goods = staff, {}, dict(picture["goods"])
        if self.order_ticks is None:
            # nothing says how long she waits for wood that does not come: the month's end is the limit then
            self.bought_at = None
            waiting.pop(works.WOOD, None)
        self.bought = waiting

    def food_made(self, picture, ended, workers):
        """ware -> the pieces of food her farms and bakers brought in the month that ends, by her books: what her
        stock of food grew by, what she sold of it, and what her people ate in that time - by the game's food clock,
        at the rate of a human's people (economy.HELD_FOOD_PERCENT: by the game's code a place she holds does not
        eat like a computer player's; read 25.12.2026, not measured). Shared among her kinds of food as she saw
        them come in.
        Without it she saw almost none of her harvest: her people eat between two of her views what a farmer brings
        in that time. Team probe 27 (25.12.2026): 154 people at double rations, 30 to 50 apples sold a month - and
        her month ends said an apple farmer brought 2 to 6 gold, half an apple to one and a half."""
        # only kinds whose whole chain is at work can have brought food, and only a store that never stood empty
        # at her views tells that her people ate their fill: with nothing in it the clock credited farmers who
        # brought nothing with 21 to 32 gold a month, and a lone wheat farm with 64 (the fourth checker's Q7)
        kinds = [
            w
            for w in works.FOOD
            if w in works.CHAINS and (self.staff or {}).get(w) and works.complete(w, workers)
        ]
        if not ended or not kinds or not self.food_low:
            return {}
        people = picture["population"] - ended["people"] / 2  # the mean of that month
        eaten = economy.eaten_a_month(people, picture["rations"], percent=100)
        brought = ended["food"] + self.sold_food + eaten
        seen = {w: self.made.get(w, 0) for w in kinds}
        everything = sum(seen.values())
        return {
            w: int(brought * (seen[w] / everything if everything else 1 / len(kinds)))
            for w in kinds
        }

    def wood_made(self, picture):
        """The wood her woodcutters brought in the month that ends, by her own books: what her stock grew by and
        what she built with and sold, less what she bought. The workshops that turn wood into weapons take theirs
        unseen, so it was at least this much - and at least what she saw come in between two views (close_month
        takes the larger of the two; in team probe 17 each of them fell short in other months)."""
        start = (self.month_goods or {}).get(works.WOOD, 0)
        grown = picture["goods"].get(works.WOOD, 0) - start
        out = self.wood_built - self.committed() + self.sales.get(works.WOOD, 0)
        return max(0, grown + out - self.bought.get(works.WOOD, 0))

    def fortify(self, view, picture, built):
        """Her castle, as far as her brain has one (ai/brain/castle.py): a wall around her granary with the corners
        left open, and a killing pit at each corner (Daniel 18.10.2026). She keeps the stone for it (trade does not
        sell it), each side is one drag like a player's, and what stands she reads from the game's own map of ways -
        only while she has the stone for a side or waits for a drag she has sent. A drag that came to nothing (the
        game drops the whole drag when somebody stands on a tile of it) she sends again the next game month.
        With the wall whole she keeps no stone any more - a pit takes none -, looks at the wall once a game month
        while she has the stone for a side, and closes a side that is gone. A granary that stands elsewhere (the old
        one burnt, a new one built) gets its own ring. The third checker's P9, P12 and P18 (25.12.2026): with a drag
        open and her granary moved, every view ended in an error; with the wall whole and her last stone sold, the
        pits never came; and a ring once finished was never looked at again."""
        tick = view["tick"]
        size = self.table[growth.GRANARY]["b"]
        month = tick // economy.MONTH_TICKS
        side_stone = castle.stone(size)
        granary = self.stores[0] if self.stores else None
        if granary is not None and granary != self.ring_at:
            if self.ring_at is not None:
                self.ring_asked, self.ring_waits, self.ring_done, self.ring_whole = (
                    None,
                    {},
                    False,
                    False,
                )
                self.pit_asked, self.pit_bad = {}, set()
            self.ring_at = granary
        pit = self.table.get(castle.PIT)
        if (
            self.ring_done
            and pit is not None
            and self.pit_tiles is not None
            and granary is not None
        ):
            gone = [
                t
                for t in castle.corners(granary, size)
                if t not in set(self.pit_tiles) | self.pit_bad
            ]
            if gone:
                # a pit has done its work: a new one comes
                self.ring_done, self.ring_whole = False, True
        whole = self.ring_done or self.ring_whole
        if not whole:
            self.keep[works.STONE] = max(
                self.keep.get(works.STONE, 0), side_stone * len(castle.sides((0, 0), size))
            )
        if self.stopped or picture["blind"] or granary is None:
            return
        if whole and (self.ring_looked == month or picture["stone"] < side_stone):
            self.keep.pop(works.STONE, None)
            if not self.ring_done:
                self.pits(tick, picture, granary, size, built)
            return
        if not whole and picture["stone"] < side_stone and not self.ring_asked:
            return
        low, high = (granary[0] - 1, granary[1] - 1), (granary[0] + size, granary[1] + size)
        ring = castle.sides(granary, size)
        still_open = castle.open_sides(granary, size, self.hands.walls(self.read_file, low, high))
        self.ring_looked = month
        if whole:
            if not still_open:
                self.keep.pop(works.STONE, None)
                if not self.ring_done:
                    self.pits(tick, picture, granary, size, built)
                return
            self.ring_done = self.ring_whole = False
            self.say(
                "Takt %d: In der Mauer um ihren Kornspeicher fehlt wieder ein Stück (%d von 4 Seiten offen). Sie "
                "zieht es neu." % (tick, len(still_open))
            )
        self.keep[works.STONE] = side_stone * len(still_open)
        if self.ring_asked:
            side, asked = self.ring_asked
            if side not in still_open:
                self.say(
                    "Takt %d: Die Mauer an Seite %d ihres Kornspeichers steht (%d von 4 Seiten)."
                    % (tick, ring.index(side) + 1, len(ring) - len(still_open))
                )
            elif self.order_ticks is None or tick - asked <= self.order_ticks:
                return  # without the time an order may stay open (limits.py) it stays open
            else:
                self.ring_waits[side] = month
                self.say(
                    "Takt %d: Die Mauer an Seite %d ihres Kornspeichers ist nicht entstanden. Sie versucht es im "
                    "nächsten Monat wieder." % (tick, ring.index(side) + 1)
                )
            self.ring_asked = None
        ready = [side for side in still_open if self.ring_waits.get(side) != month]
        if ready and picture["stone"] >= side_stone:
            side = ready[0]
            order = {
                "verb": "wall",
                "purpose": "castle",
                "number": size,
                "because": {"stone": picture["stone"]},
            }
            order.update(around=list(side[0]), to=list(side[1]))
            try:
                taken = self.hands.wall(side[0], side[1], size)
            except hands.NotStamped:
                self.note("order", tick, answer="not_stamped", **order)
                self.halt(tick, "Der Befehl für eine Mauer")
                return
            self.note("order", tick, answer="queued" if taken else "refused", **order)
            if taken:
                self.ring_asked = (side, self.given(tick))
                self.say(
                    "Takt %d: zieht eine Mauer an ihrem Kornspeicher (Seite %d von 4, %d Felder, %d Stein). Zweck: "
                    "Schutz für ihre Nahrung - die Ecken bleiben offen, dort kommen ihre Bauern durch."
                    % (tick, ring.index(side) + 1, size, side_stone)
                )
            return
        if not still_open:
            self.ring_whole = True
            self.keep.pop(works.STONE, None)
            self.pits(tick, picture, granary, size, built)

    def threat(self, picture, small=False):
        """What her castle has to fear, in gold (mason.Threat). `small`: what of it a ring around her keep alone keeps off."""
        short, _enemy, _his = army.watch_need(dict(picture, coming=self.coming))
        _who, assassins = army.guard.can_come(picture)
        enemies = [enemy for enemy in picture["enemies"] if enemy in picture["keeps"]]
        aims = self.council.strikes.aims
        lasts = mason.lasts([*aims.looked_at, *aims.under_way], enemies, picture["tick"])
        if small:
            stake, chest = picture.get("stake", 0), short * army.PRICE[army.ARAB_SWORDSMAN]
            # What an enemy has today says little of what he sends later, and a human player shows none of it: all she has is at stake as
            # long as one of them stands. Until 30.12.2026 she counted the soldiers she saw: a Nizar with 29 archers and no assassin
            # seen made the ring worth 0 gold at each of 15 looks (match 20261230T154958Z)
            return mason.Threat(
                # what she has not got cannot lie ready
                walkers=min(chest, picture["means"]["gold"]),
                climbers=self.price_of_men("lord_guard"),
                lasts=lasts,
                income=picture["means"]["income"],
                lord=stake if enemies else 0,
                tick=picture["tick"],
            )
        # what raids have cost her of late goes on like that; her ring does not go around her huts and quarries (ring_sites)
        outside, lately = (
            {self.types[growth.HUT], self.types[works.QUARRY]},
            picture["tick"] - RAIDS_COUNT,
        )
        cost = {True: 0.0, False: 0.0}
        for tick, kind, burned in self.raided:
            if tick > lately and kind not in outside:
                cost[burned] += raid.WORTH[kind] / RAIDS_COUNT
        return mason.Threat(
            walkers=short * army.PRICE[army.ARAB_SWORDSMAN],
            climbers=assassins * army.PRICE[army.ASSASSIN] + self.price_of_men("lord_guard"),
            lasts=lasts,
            income=picture["means"]["income"],
            burnt=cost[True],
            torn=cost[False],
        )

    def moat(self):
        """What her slaves find to dig (army.Moat), None when there is nothing: at the ring around her keep first, then at her granary,
        then at the ring around everything."""
        water, work = self.water, self.ring_work
        keep_first = work and work.men and self.mason.small
        if water is not None and water.men and self.roads.map is not None and not keep_first:
            # they dig before they raid
            return army.Moat(
                water.men,
                0,
                lambda idle, busy: water.spades(self.roads.lay(), idle, busy) if idle else {},
            )
        if not work or not work.men or self.roads.map is None:
            return None
        return army.Moat(
            work.men,
            0
            if keep_first
            else self.raid_size,  # no raid takes her diggers off the ring around her lord
            lambda idle, busy: self.mason.spades(self.roads.lay(), idle, busy) if idle else {},
        )

    def granary_moat(self, view, picture):
        """The moat around her granary (ai/brain/ditch.py): the strokes that mark it, and how many slaves are to dig (army.py, _dig).
        At most every mason.EVERY ticks while something of it is missing, and once in a game month when it is dug. Not before her
        opening stands, not while a side of the wall behind it is on its way - whoever stands on a tile of that spoils it -, and not
        while slaves wait for a raid: those she starts with raid at once, others are raised for the moat and raid after it."""
        tick, granary = view["tick"], self.stores[0] if self.stores else None
        if self.stopped or picture["blind"] or not self.settled or granary is None:
            return
        if self.roads.map is None or self.ring_asked:
            return
        water = self.water
        # the ring around her keep comes first: her lord and everybody at her fire are inside it, and whoever digs takes the nearest mark
        if (
            water is None
            and self.mason.small
            and (self.mason.planning() or self.ring_work and self.ring_work.men)
        ):
            return
        if water is None and self.council.raids.waits(self.council.without_diggers(picture)):
            return
        if water is None or water.granary != granary:
            size, (x, y) = self.table[growth.GRANARY]["b"], self.home
            water = self.water = ditch.Ditch(granary, size, (x + 3, y + 7))
        every = mason.MONTH if water.closed else mason.EVERY
        if water.looked is not None and 0 <= tick - water.looked < every:
            return
        m, first = self.ground_anew(tick, water.box), water.looked is None
        water.looked = tick
        if m is None:
            return
        left, was_closed = water.left(m), water.closed
        men, water.closed = water.crew(m, self.raid_size), not left
        if first and left:
            self.note("event", tick, name="ditch_begun", moat=left, place=list(granary))
            self.say(
                "Takt %d: legt einen Graben um ihren Kornspeicher an: %d Felder Wasser gleich vor seiner Mauer, nur die Ecken bleiben "
                "offen, dort liegen ihre Fallgruben. %d Sklaven heben ihn aus und ziehen danach in den Raubzug. Zweck: Schutz für "
                "ihre Nahrung." % (tick, left, men)
            )
        if water.closed and not was_closed:
            self.note("event", tick, name="ditch_closed", moat=water.tiles, place=list(granary))
            self.say(
                "Takt %d: Der Graben um ihren Kornspeicher ist fertig. Über die Mauer klettert dort niemand mehr."
                % tick
            )
        strokes = water.strokes(m) if men else []
        if strokes:
            because = {"stone": picture["stone"], "wood": picture["wood"]}
            order = {
                "verb": "mark",
                "purpose": "castle",
                "number": len(strokes),
                "because": because,
            }
            try:
                taken = self.hands.mark_moat(strokes)
            except hands.NotStamped:
                self.note("order", tick, answer="not_stamped", **order)
                self.halt(tick, "Ein Befehl für den Graben um ihren Kornspeicher")
                return
            self.note("order", tick, answer="queued" if taken else "refused", **order)

    def rampart(self, view, picture, seen):
        """The ring around her castle: a low wall, a moat behind it and a gate with a drawbridge (ai/brain/ring.py, mason.py). At
        most every mason.EVERY ticks she reckons what of it is worth it now, and orders that: the walls and the gate her stone
        pays for, and the strokes that mark where her slaves are to dig (army.py, _dig). She keeps the stone for it, and buys what
        is missing when that is worth it, too. Not before her opening has stood once: until then there is nothing to lay a ring
        around. And what she has built since a plan was begun lies outside of it, in a castle that grows: a new plan is taken as it is
        at the first look at it. Until 27.12.2026 she planned anew each time, and in none of three matches against another SamurAI
        did she ever lay a wall (belege/2026-12-25_eroeffnung/probe, probe27_starter.txt)."""
        tick, builder = view["tick"], self.mason
        # around her keep alone there is something to go around from the first look on
        begins = self.settled or self.close_ring(picture)
        idle = self.stopped or not begins or builder.none or builder.planning()
        if idle or picture["blind"] or not seen or not self.prices or self.roads.map is None:
            return
        busy = self.ring_work and self.ring_work.men or builder.asked and not builder.ring
        every = mason.EVERY if busy or self.ring_work and self.ring_work.lay else mason.MONTH
        if (
            self.ring_tick is not None
            and 0 <= tick - self.ring_tick < every
            and not builder.planned()
        ):
            return
        self.ring_tick, self.ring_work = tick, None
        # the ring around her keep alone comes first: it is closed long before the other. Its ground is kept free from now on - later
        # her houses stand on it (Green Haven, tick 5,000: no line left at one of two castles, DD-Berichte/SAI/belege/
        # 2026-12-30_kleiner-ring/klein_warum_2_5000.txt) -, and it is begun when it is worth it
        small = builder.small if builder.begun else self.close_ring(picture)
        threat, sells = self.threat(picture, small), self.ring_prices(self.prices)
        fresh = builder.ring is None
        if not builder.ready() or builder.small != small:
            if builder.none:
                self.no_ring(tick)
                if (
                    builder.small and not builder.begun
                ):  # then the one around all that is hers, at a later look
                    self.no_close_ring, builder.none = True, False
                return
            gate = (
                mason.ring.GATE_STONE * sells[mason.STONE]
                + mason.ring.BRIDGE_WOOD * sells[mason.WOOD]
            )
            # a ring without a gate there is not: when not even that is worth it, nothing is planned
            if builder.begun or small or mason.saves(threat) > gate:
                self.plan_ring(picture, seen, small)
            return
        if not fresh and builder.outgrown(self.ring_sites(seen, small)):
            self.plan_ring(picture, seen, small)
            return
        m = self.ring_ground(tick)
        if m is None:
            return
        first = builder.at_first(m) if builder.small else builder.ring.parts(m)
        self.ring_stone = math.ceil(mason.takes(first)[mason.STONE])
        self.ring_stands(tick, builder.shut, builder.holds, builder.look(tick, m))
        stone = max(0, picture["stone"] - self.keep.get(works.STONE, 0))
        has = {mason.STONE: stone, mason.WOOD: picture["wood"]}
        kept = (
            0 if builder.small else self.raid_size
        )  # no raid takes her diggers off the ring around her lord
        crew = len(self.council.diggers) + max(
            0, self.council.raids.waits(self.council.without_diggers(picture)) - kept
        )
        # everybody at her fire can dig. What that costs her in work left undone stands against it (aims, work_lost). Those who come
        # later are asked when they are there: counted in, they made the ring of tick 664 pay while 14 workplaces were open, and the
        # next 17 who came would have dug (the checker of 30.12.2026, reckoned and not played). Until 30.12.2026 nobody counted while fewer than army.SPARE sat there: she had 1 to 18 for most of a match, no ring
        # was ever begun, and eight swordsmen stood beside her lord instead (belege/2026-12-30_partie-probe)
        more = int(picture["means"]["fire"])
        # ten pieces of wood come together by themselves at some look: she buys none for the bridge
        reckoned = dict(has, **{mason.WOOD: max(has[mason.WOOD], mason.ring.BRIDGE_WOOD)})
        work = builder.choose(
            m,
            threat,
            reckoned,
            sells,
            self.ring_prices(self.buying or {}),
            crew,
            more,
            lambda men: (
                men * army.PRICE[army.SLAVE]
                + army.strike.aims.work_lost(picture, men, min(threat.lasts, mason.PAYS_BACK))
            ),
        )
        self.ring_work = work
        if (
            not builder.begun and not work.lay
        ):  # so that a match without a ring tells what it was worth to her
            worth = round(mason.saves(threat))
            self.note(
                "event",
                tick,
                name="ring_waits",
                small=int(builder.small),
                worth=worth,
                men=crew + more,
            )
        if work.lay or work.men:
            self.lay_ring(tick, picture, m, work, has, threat)

    def close_ring(self, picture):
        """Whether her ring goes around her keep alone, as long as nothing of it is laid."""
        return not self.no_close_ring and any(e in picture["keeps"] for e in picture["enemies"])

    @staticmethod
    def ring_prices(table):
        """What the market pays, or asks, for the stone and the wood of her ring."""
        return {mason.STONE: table.get(works.STONE, 0), mason.WOOD: table.get(works.WOOD, 0)}

    def ring_sites(self, seen, small=False):
        """What her ring has to go around: [(x, y, tiles a side)] of everything of hers that stands, is ordered or has its place kept -
        but her woodcutters' huts and her quarries. Those stand where their trees and their stone are, and the ring takes these in
        as far as that is worth it (mason.WISH). `small`: those, too, for the ring around her keep must not run across them."""
        sides, off = {**mason.ways.SIDE}, {self.types[growth.HUT], self.types[works.QUARRY]}
        off = set() if small else off
        sides.update({kind: farm[0] for kind, farm in mason.ways.FARMS.items()})
        sites = [
            (*at, sides[kind])
            for kind, corners in self.corners.items()
            if kind in sides and kind not in off and kind not in mason.ways.KEEPS
            for at in corners
        ]
        sites += [
            (*order["place"], self.table[order["code"]]["b"])
            for order in self.orders
            if self.types.get(order["code"]) not in off
        ]
        sites += [(*at, self.table[growth.APPLE_FARM]["b"]) for at in self.fields or ()]
        sites += [(*at, shops.SIDE) for at in (self.shop_plan.places if self.shop_plan else ())]
        if self.pile_next:
            sites.append((*self.pile_next, ground.STOCKPILE_SIDE))
        return sorted(set(sites))

    def plan_ring(self, picture, seen, small=False):
        """Has her ring planned, beside her looks: it takes seconds."""
        m = self.roads.lay()
        trees = mason.ring.real_trees(self.hands.tree_kinds(self.read_file))
        x, y = self.home
        keeps, mates = picture["keeps"], [self.slot, *picture["allies"]]
        self.mason.plan(
            m,
            (x + 3, y + 7),
            self.ring_sites(seen, small),
            self.slot,
            mates,
            [keeps[enemy] for enemy in picture["enemies"] if enemy in keeps],
            trees,
            [keeps[mate] for mate in mates if mate in keeps],
            small,
        )

    def ring_ground(self, tick):
        """The map with the ground of her ring read anew, None when the game does not answer."""
        return self.ground_anew(tick, self.mason.sides())

    def ground_anew(self, tick, sides):
        """The map with the ground between these sides read anew (roads.again), None when the game does not answer."""
        try:
            self.roads.again(sides, lambda low, high: self.hands.ground(self.read_file, low, high))
        except (hands.NoAnswer, ValueError):
            self.note("event", tick, name="ways_unknown")
            return None
        return self.roads.lay()

    def ring_stands(self, tick, was_shut, held, shut):
        """Her line when her ring has closed, or somebody gets in again. `held`: for how many ticks it held an army up before."""
        holds = self.mason.holds
        if bool(holds) == bool(held) and shut == was_shut:
            return
        self.note(
            "event",
            tick,
            name="ring_closed" if holds else "ring_open",
            ticks=holds,
            climbs=int(not shut),
        )
        if shut:
            self.say(
                "Takt %d: Der Ring um ihre Burg ist zu. Kein Heer und kein Meuchelmörder kommt hinein, außer durch ihr Tor, "
                "und das schließt vor jedem Feind." % tick
            )
        elif holds:
            self.say(
                "Takt %d: Um ihre Burg kommt zu Fuß niemand mehr herum, Meuchelmörder klettern aber noch hinüber. Ein Heer hält "
                "das etwa %d Takte auf." % (tick, holds)
            )
        elif held:
            self.say("Takt %d: Der Ring um ihre Burg hat eine Lücke. Sie bessert ihn aus." % tick)

    def no_ring(self, tick):
        """There can be no ring around her castle: no room for a gate, a way of her mate it would shut - or her plan went wrong."""
        self.note("event", tick, name="ring_impossible")
        trouble = self.mason.trouble
        self.say(
            "Takt %d: Um %s baut sie keinen Ring: %s."
            % (
                tick,
                "Bergfried und Lord allein" if self.mason.small else "ihre Burg",
                "der Plan ging nicht (%s)" % trouble
                if trouble
                else "Für ein Tor ist kein Platz, oder der Ring sperrte ihrem Verbündeten den Weg",
            )
        )

    def lay_ring(self, tick, picture, m, work, has, threat):
        """Orders what is due of her ring as far as her stone goes, marks what her slaves are to dig, and buys what is missing."""
        builder, first = self.mason, not self.mason.begun
        enemies = list(picture["hostile"].values())

        def near(tile):
            return any(army.distance(at, tile) <= mason.NEAR for at in enemies)

        parts = builder.orders(work, has, near)
        # what is missing can be on its way only when she has a market
        market = picture["buildings"].get(economy.MARKET_TYPE)
        comes = all(
            work.keep[ware] <= has[ware] + (work.lack[ware] if market else 0) for ware in work.keep
        )
        if not builder.begun and not (builder.small and comes):
            # not one part of it is paid for: nobody digs yet for a ring that may still be planned anew. Around her keep they do as soon
            # as what is missing for the gate is on its way: her stone lies in the store some 400 ticks after the start only
            work = self.ring_work = work._replace(men=0)
        strokes = builder.strokes(m, work.men, near)
        price = mason.takes(work.lay)
        if first and builder.begun:
            gate = builder.ring.gate
            line, water = len(builder.ring.line), len(builder.ring.strip)
            self.note(
                "event",
                tick,
                name="ring_begun",
                gate=[list(gate.front), gate.out, int(gate.bridge)],
                line=line,
                moat=water,
                worth=round(threat.walkers + threat.climbers + threat.lord),
                gold=round(work.gain),
                small=int(builder.small),
            )
            if builder.small:
                self.say(
                    "Takt %d: legt einen kleinen Ring um Bergfried, Lord und Lagerfeuer: %d Felder Graben, das Tor%s bei (%d,%d)%s. "
                    "Zweck: Weder Meuchelmörder noch ein Heer sollen an ihren Lord und ihre Bauern kommen. Fällt ihr Lord, "
                    "verliert sie bis dahin im Schnitt %d Gold. %s Stein und %d Sklaven zum Graben."
                    % (
                        tick,
                        water,
                        " mit Zugbrücke" if gate.bridge else "",
                        *gate.front,
                        ", davor %d Felder niedrige Mauer" % line
                        if set(builder.missing(m)["low"]) & set(work.lay)
                        else "",
                        round(mason.at_stake(threat, 0, min(threat.lasts, mason.PAYS_BACK))),
                        ("%.1f" % price[mason.STONE]).replace(".", ","),
                        work.men,
                    )
                )
            else:
                self.say_ring(tick, line, water, gate, threat, price, work)
        because = {"stone": picture["stone"], "wood": picture["wood"], "worth": round(work.gain)}
        for verb, what, send in (
            ("lay", parts, self.hands.masonry),
            ("mark", strokes, self.hands.mark_moat),
        ):
            if not what:
                continue
            order = {"verb": verb, "purpose": "castle", "number": len(what), "because": because}
            try:
                taken = send(what)
            except hands.NotStamped:
                self.note("order", tick, answer="not_stamped", **order)
                self.halt(tick, "Ein Befehl für den Ring um ihre Burg")
                return
            self.note("order", tick, answer="queued" if taken else "refused", **order)
        spent = mason.takes(parts)
        picture["wood"] = max(0, picture["wood"] - spent[mason.WOOD])
        self.buy_stone(tick, picture, work)

    def say_ring(self, tick, line, water, gate, threat, price, work):
        """Her line when she begins the ring around all that is hers."""
        self.say(
            "Takt %d: legt einen Ring um ihre Burg: %d Felder niedrige Mauer, dahinter %d Felder Graben, das Tor%s bei (%d,%d). "
            "Zweck: Ohne ihn braucht sie Männer für %d Gold gegen ein Heer und für %d Gold gegen Meuchelmörder, und "
            "Überfälle kosteten sie zuletzt %d Gold im Monat an Gebäuden. Jetzt lohnen sich %s Stein und %d Sklaven zum "
            "Graben."
            % (
                tick,
                line,
                water,
                " mit Zugbrücke" if gate.bridge else "",
                *gate.front,
                round(threat.walkers),
                round(threat.climbers),
                round((threat.burnt + threat.torn) * mason.MONTH),
                ("%.1f" % price[mason.STONE]).replace(".", ","),
                work.men,
            )
        )

    def buy_stone(self, tick, picture, work):
        """The stone her ring lacks, as far as that is worth its price. The men against whoever is on his way come first; and the men
        for her next strike, when each piece of gold brings more there."""
        ware, price = works.STONE, (self.buying or {}).get(works.STONE)
        market = picture["buildings"].get(economy.MARKET_TYPE)
        if (
            not price
            or not market
            or ware in self.awaited
            or self.shut.get(ware) == tick // economy.MONTH_TICKS
        ):
            return
        lacks = work.lack[mason.STONE]
        spare = picture["gold"] - army.GOLD_RESERVE
        # but not the swordsmen beside her lord: once her ring is closed he needs none
        spare -= self.price_of_men("defence", "raid", "escort", "harry")
        plan = self.council.strikes.planned
        strike = plan[2].more if plan and plan[2] and plan[2].men else None
        if strike and strike.gold / (strike.men * army.PRICE[army.ASSASSIN]) > work.gain / max(
            1, lacks * price
        ):
            spare -= self.price_of_men("strike")
        lots = min(math.ceil(lacks / economy.LOT), int(spare // (price * economy.LOT)))
        room = layout.room(self.slots, ware, STONE_IN_A_PART)
        if room is not None:
            lots = min(lots, room // economy.LOT)
        if lots <= 0:
            return
        because = {"stock": picture["stone"], "gold": picture["gold"], "short": math.ceil(lacks)}
        order = {"verb": "buy", "ware": ware, "because": because, "purpose": "castle"}
        try:
            bought = self.hands.buy(ware, lots)
        except hands.NotStamped:
            self.note("order", tick, answer="not_stamped", number=0, **order)
            self.halt(tick, "Ein Kauf am Markt")
            return
        pieces = bought * economy.LOT
        self.note("order", tick, answer="queued" if bought else "refused", number=pieces, **order)
        if not bought:
            self.shut[ware] = tick // economy.MONTH_TICKS
            return
        self.pays(tick, pieces * price)
        self.awaited[ware] = (picture["goods"].get(ware, 0), tick, pieces)
        self.bought[ware] = self.bought.get(ware, 0) + pieces
        picture["gold"] = max(0, picture["gold"] - pieces * price)
        self.say(
            "Takt %d: kauft %d Stein am Markt (%g Gold das Stück) für den Ring um ihre Burg."
            % (tick, pieces, price)
        )

    def pits(self, tick, picture, granary, size, built):
        """A killing pit at each open corner of her granary's ring, one a view and only when her opening is done and no
        building of hers was ordered at this view: they wait for wood she has no better use for at that moment."""
        pit = self.table.get(castle.PIT)
        if pit is None or self.pit_tiles is None:
            self.ring_done = (
                pit is None
            )  # a game whose table has no killing pit: the wall is all there is
            return
        for tile, asked in list(self.pit_asked.items()):
            if tile in self.pit_tiles:
                del self.pit_asked[tile]
            elif self.order_ticks is not None and tick - asked > self.order_ticks:
                del self.pit_asked[tile]
                self.pit_bad.add(tile)  # the game put no pit there
                # and took no wood for it (the third checker's P16: four pits that did not come read as 24
                # wood her one woodcutter had brought)
                self.wood_built = max(0, self.wood_built - castle.PIT_WOOD)
        missing = [
            tile
            for tile in castle.corners(granary, size)
            if tile not in self.pit_tiles
            and tile not in self.pit_bad
            and tile not in self.pit_asked
        ]
        if not missing:
            if not self.pit_asked:
                self.ring_done = True
                self.say(
                    "Takt %d: Ihr Kornspeicher ist eingemauert, an %d Ecken liegen Fallgruben."
                    % (tick, len([t for t in castle.corners(granary, size) if t in self.pit_tiles]))
                )
            return
        if built or self.orders or self.opening or picture["wood"] < castle.PIT_WOOD:
            return
        tile = missing[0]
        decision = {
            "wanted": castle.PIT,
            "purpose": "castle",
            "place": list(tile),
            "around": list(granary),
        }
        decision["because"] = {"wood": picture["wood"]}
        try:
            taken = self.hands.build(pit, tile)
        except hands.NotStamped:
            self.note("decision", tick, answer="not_stamped", **decision)
            self.halt(tick, "Der Bauauftrag für eine Fallgrube")
            return
        self.note("decision", tick, answer="queued" if taken else "refused", **decision)
        if not taken:
            self.pit_bad.add(tile)
            return
        self.pit_asked[tile] = self.given(tick)
        self.wood_built += castle.PIT_WOOD
        self.say(
            "Takt %d: baut eine Fallgrube an einer Ecke ihres Kornspeichers bei (%d,%d). Zweck: Wer dort zu ihrer "
            "Nahrung will, fällt hinein - ihre eigenen Leute nicht." % ((tick,) + tile)
        )

    def provide(self, view, picture):
        """The tax and the rations of her castle: one command each when her rule names another level than the eye
        shows. On a place that is hers both stay as she sets them (measured 24.12.2026, team probe 3, steps 3 and 6).
        A level the game took is not asked for again while the eye shows the same level as before; a command the game
        did not take goes out again at the next view.
        The rations are settled once for each game month, with the tax they then carry: the pair that leaves most
        gold (economy.household); the tax follows at every view from what her popularity gains elsewhere."""
        tick = view["tick"]
        hundredths = situation.HUNDREDTHS  # as the game counts popularity
        ended = self.ended
        growing = self.growing
        week = tick // economy.WEEK_TICKS
        gold_for = "gold" if self.open_needs else "reserve"
        taxed = {
            "popularity": round(picture["popularity"] * hundredths),
            "change": round(picture["weekly_change_without_tax"] * hundredths),
            "growing": growing,
        }
        fed = {"food": picture["food"]}
        if ended:
            fed["food_change"] = ended["food"]
        if self.gold_left is not None:
            fed["gold"] = round(self.gold_left)
        eco_rules = self._eco_rules()
        want_tax = (
            economy.tax_level(picture, growing, rules=eco_rules)
            if eco_rules is not None
            else economy.tax_level(picture, growing)
        )
        rules = (
            ("tax", hands.TAX, picture["tax_level"], want_tax, taxed),
            ("rations", hands.RATIONS, picture["rations"], self.rations, fed),
        )
        purposes = {"tax": gold_for, "rations": "popularity"}
        for verb, command, shown, level, because in rules:
            if level == shown:
                self.levels.pop(verb, None)  # the eye shows what she wants: nothing is open
                continue
            if self.stopped or self.levels.get(verb) == (shown, level, week):
                continue
            because = dict(because, shown=shown)
            try:
                taken = self.hands.set_level(command, level)
            except hands.NotStamped:
                self.note(
                    "order",
                    tick,
                    verb=verb,
                    purpose=purposes[verb],
                    level=level,
                    because=because,
                    answer="not_stamped",
                )
                self.halt(tick, "Der Befehl für %s" % LEVELS[verb])
                return
            if taken:  # only a command the game took is not sent again while the eye shows the same
                self.levels[verb] = (shown, level, week)
            answer = "queued" if taken else "refused"
            self.note(
                "order",
                tick,
                verb=verb,
                purpose=purposes[verb],
                level=level,
                because=because,
                answer=answer,
            )
            if not taken:
                self.say(
                    "Takt %d: Das Spiel hat den Befehl für %s (Stufe %d) nicht angenommen."
                    % (tick, LEVELS[verb], level)
                )
            elif verb == "tax":
                self.say(
                    "Takt %d: stellt die Steuer von Stufe %d auf Stufe %d. Zweck: %s. Beliebtheit %d, ohne Steuer "
                    "%+.1f je Woche."
                    % (
                        tick,
                        shown,
                        level,
                        PURPOSE_TEXT[gold_for],
                        picture["popularity"],
                        picture["weekly_change_without_tax"],
                    )
                )
            else:
                reckoned = ""
                if self.gold_left is not None and self.fed_by == "gold":
                    reckoned = (
                        " Nach ihrer Rechnung bleibt so am meisten Gold im Monat: %+d (die Steuer, die ihre "
                        "Beliebtheit dann trägt, weniger die Nahrung, die ihre Leute essen)."
                        % round(self.gold_left)
                    )
                elif self.gold_left is not None:
                    # she took the level that gains most popularity, not the one that leaves most gold (the
                    # sixth checker's T13: her line named "am meisten Gold" with -192 beside 0)
                    reckoned = (
                        " So steigt ihre Beliebtheit am schnellsten; nach ihrer Rechnung bleiben dabei im "
                        "Monat %+d Gold (die Steuer, die ihre Beliebtheit dann trägt, weniger die Nahrung, "
                        "die ihre Leute essen)." % round(self.gold_left)
                    )
                self.say(
                    "Takt %d: stellt die Rationen von Stufe %d auf Stufe %d. Zweck: %s. Nahrung im Lager: %d.%s"
                    % (tick, shown, level, PURPOSE_TEXT["popularity"], picture["food"], reckoned)
                )

    def trade(self, view, picture):
        """Sell what she has no use for at her market (economy.surplus), one sale of a ware per view. After a sale the
        game took, no second one of that ware goes out before the eye shows another stock: the first is not off it
        yet. A sale takes more pieces from a bigger stock (economy.lot)."""
        tick = view["tick"]
        if self.stopped:
            return
        # the wood of what she has ordered is not for sale (build has taken it off the picture's)
        goods = dict(picture["goods"])
        goods[works.WOOD] = picture["wood"]
        # the stock she remembers of a ware holds a second sale back only while the eye still shows that very stock
        # (the second checker's P14: a store that came back to the same number stopped her sales for good)
        self.sold = {ware: stock for ware, stock in self.sold.items() if goods.get(ware) == stock}
        gold_for = "gold" if self.open_needs else "reserve"
        # an army comes at her and her gold does not pay the men against it: she sells what lies in her store - the
        # stone of her wall and the ale of her inns too, and her wood down to her dearest building (Daniel
        # 19.10.2026, of the opening he won with: "alles verkauft um Einheiten auszubilden")
        short = [
            need
            for need in self.open_needs
            if need["purpose"] == "defence"
            # not for a handful her lord and those at home beat as they are: U13, the stone of her wall sold for three slaves
            and army.battle.outmatched_at_home(picture, (), army.FIGHT)
            and need["missing"] * army.PRICE[need["unit_type"]]
            > picture["gold"] - army.GOLD_RESERVE
        ]
        ring = math.ceil(self.ring_work.keep[mason.STONE]) if self.ring_work else 0
        if not self.mason.begun and self.close_ring(picture):
            # the stone of her start is there for the ring around her keep: she sold it for 7 and would have to buy it for 14
            ring = max(ring, self.ring_stone)
        kept_wares = {**self.keep, works.STONE: self.keep.get(works.STONE, 0) + ring}
        kept_wares, built_with = ({}, 0) if short else (kept_wares, self.wood_most)
        if built_with is not None and not short:
            built_with += self.shop_wood(economy.MONTH_TICKS)
        if short and self.once_for("emergency_sale", tick // economy.MONTH_TICKS):
            self.say(
                "Takt %d: Auf sie kommt ein Heer zu, und ihr Gold reicht nicht für die Abwehr (es fehlen %d "
                "Kämpfer). Sie verkauft, was im Lager liegt." % (tick, short[0]["missing"])
            )
        for ware, stock, kept in economy.surplus(picture, self.cost, built_with, kept_wares):
            if self.sold.get(ware) == stock:
                continue
            pieces = economy.lot(stock)
            because = {"stock": stock, "kept": kept, "gold": picture["gold"]}
            order = {"verb": "sell", "ware": ware, "number": pieces, "because": because}
            order["purpose"] = gold_for
            try:
                taken = self.hands.sell(ware)
            except hands.NotStamped:
                self.note("order", tick, answer="not_stamped", **order)
                self.halt(tick, "Ein Verkauf am Markt")
                return
            self.note("order", tick, answer="queued" if taken else "refused", **order)
            if not taken:
                self.once(
                    "Das Spiel nimmt den Verkauf von %s am Markt nicht an. Sie versucht es weiter."
                    % WARES[ware][1]
                )
                continue
            self.sold[ware] = stock
            self.sales[ware] = self.sales.get(ware, 0) + pieces
            if ware in works.FOOD:
                self.sold_food += pieces
            if ware not in self.selling:
                self.selling.add(ware)
                self.say(
                    "Takt %d: verkauft ab jetzt am Markt, was sie an %s nicht braucht (Vorrat %d, sie behält %d). "
                    "Zweck: %s." % (tick, WARES[ware][1], stock, kept, PURPOSE_TEXT[gold_for])
                )

    def muster(self, view, picture):
        """Whom she recruits. The game takes a recruit's gold in the tick of the command, and the peasant leaves the
        camp fire; the soldier himself the eye shows only when he has walked to the post (hands.py, head). So what the
        game took of an order she reads at her first view after it - from her gold and from the peasants gone from the
        fire, whichever says more - and those recruits count as there until the eye shows them.
        Three things keep that count from going wrong for good: whatever the eye shows more of than at her last view
        has come; the count never holds more than she has peasants away from fire and keep (a recruit who died on his
        way, or a soldier who fell as another came, drops out of it by that); and no order waits for another.
        Without the list of units she does not know her peasants at the fire, and orders nobody.
        She recruits only for a need that is open (army.needs): the order names it in the record and in her line."""
        self.mustering = True  # her question to the game may bring another look (glance): it does not ask for the same men
        try:
            self.raise_men(view, picture)
        finally:
            self.mustering = False

    def raise_men(self, view, picture):
        """The work of muster."""
        tick = view["tick"]
        if picture["blind"] or self.stopped:
            return
        have, gold = picture["units"], picture["gold"]
        s = economy.counted(picture, view, self.slot, self.types)
        fire = s["peasants"]
        free = army.at_hand(picture, fire, s["open_jobs"])
        # while the loop of her quick hand runs it raises them, as soon as they come to her fire; else she does it here
        quick = self.press if self.press is not None and self.press.works else None
        raised, just_now = self.quickly_raised(tick) if quick else (0, 0)
        asked = self.asked
        if asked:
            if tick <= asked["tick"]:
                return  # the game has not worked her order off yet
            kind = asked["type"]
            by_gold = round((asked["gold"] - gold) / army.PRICE[kind])
            by_fire = asked["fire"] - fire
            taken = min(asked["number"], max(0, by_gold, by_fire))
            self.asked = None
            self.coming[kind] = self.coming.get(kind, 0) + taken
            if self.doubt and self.doubt["type"] == kind:
                self.doubt["known"] += taken  # these she can account for
            if taken:
                self.recruited(tick, asked, taken)
            else:
                # neither her gold nor her fire shows a recruit. That is no proof: gold that came in at the same
                # moment hides the price, and a peasant who came hides the one who left (the second checker's
                # P13: at least four of five such lines in team probe 10 were wrong). The eye tells (settle)
                self.turned_down = (kind, fire, have.get(kind, 0))
                if not self.doubt:
                    known = have.get(kind, 0) + self.coming.get(kind, 0)
                    self.doubt = dict(asked, known=known)
        away = picture["busy_peasants"] + just_now
        for kind in sorted(self.coming):
            came = max(0, have.get(kind, 0) - self.shown.get(kind, 0))
            self.had[kind] = self.had.get(kind, 0) + came
            self.coming[kind] = min(max(0, self.coming[kind] - came), away)
            away -= self.coming[kind]
        self.shown = dict(have)
        self.settle(tick, have)
        reckoned = dict(picture, idle_peasants=free, units=dict(have), coming=dict(self.coming))
        for kind, number in self.coming.items():
            reckoned["units"][kind] = have.get(kind, 0) + number
        # her council may have seen a later picture than this one (glance): it knows men this one does not show
        latest, strikes = self.pictured, self.council.strikes
        reckoned["strike"] = strikes.offer(latest)
        waiting = army.strike.strength(strikes.waits(latest), latest.get("health", {}))
        reckoned["strikers_waiting"] = round(waiting)
        self.strike_first = strikes.first(latest)
        self.weighed(tick, strikes.weighs(latest))
        reckoned["strike_first"], reckoned["castle_gold"] = self.strike_first, self.castle_gold
        reckoned["strike_peasants"] = fire if self.strike_first else free
        reckoned["ring_peasants"] = fire
        reckoned["opening"] = strikes.wants_slaves(latest)
        reckoned["escort"] = self.council.wants_shooters(latest)
        reckoned["harry"] = self.council.wants_riders(
            latest, reckoned["units"].get(army.riders.RIDER, 0)
        )
        rested = self.council.without_diggers(latest)
        reckoned["raiders_waiting"] = self.council.raids.waits(rested)
        reckoned["diggers"] = len(self.council.diggers)
        reckoned["moat_men"] = self.ring_work.men if self.ring_work else 0
        reckoned["ditch"] = self.water.men if self.water else 0
        if free >= army.SPARE and latest["houses"]:
            gathers = army.beside(latest["home"])
            taken = {**latest["claimed"], **strikes.claims()}
            reckoned["raid"] = self.council.raids.offer(
                dict(rested, gathers=gathers, claimed=taken)
            )
        self.raid_size = reckoned["raid"][2] if reckoned.get("raid") else 0
        self.open_needs = army.needs(reckoned)
        wanted = army.levy(reckoned, fire) if quick else army.recruit(reckoned)
        if wanted is None:
            if quick:
                quick.enlist(self.slot, None)
            return
        kind, number, *leaves, need = wanted
        free = army.may_take(reckoned, need)
        if not quick and self.turned_down == (kind, fire, have.get(kind, 0)):
            return  # the game took nobody of her last order, and nothing has changed since
        because = {
            "gold": gold,
            "idle_peasants": free,
            "have": have.get(kind, 0),
            "coming": self.coming.get(kind, 0),
            "missing": need["missing"],
            "size": need["size"],
            "against": need["against"],
        }
        order = {"verb": "recruit", "unit_type": kind, "number": number, "because": because}
        order["purpose"] = need["purpose"]
        what_for = PURPOSE_TEXT[need["purpose"]]
        if "%d" in what_for:
            what_for = what_for % need["against"]
        if "what" in need:
            order["aim"] = need["what"]
            what_for += ", Ziel: " + AIMS[need["what"]][0]
        if quick:
            price, keeps = army.PRICE[kind], army.kept_from(reckoned, need)
            told = order, what_for
            quick.enlist(self.slot, hands.Levy(kind, number, price, *leaves, keeps, raised, told))
            # the peasants it raises now are no workplace's
            self.mustered = max(0, min(number, fire - leaves[0], (gold - keeps) // price))
            return
        try:
            taken = self.hands.recruit(kind, number)
        except hands.NotStamped:
            self.note("order", tick, answer="not_stamped", **order)
            self.halt(tick, "Der Befehl zum Anwerben")
            return
        self.note("order", tick, answer="queued" if taken else "refused", **order)
        if not taken:
            self.turned_down = (kind, fire, have.get(kind, 0))
            self.say(
                "Takt %d: Das Spiel hat den Befehl zum Anwerben (%d %s) nicht angenommen."
                % (tick, number, RECRUITS[kind])
            )
            return
        self.pays(tick, taken * army.PRICE[kind])
        self.asked = {"type": kind, "number": taken, "tick": tick, "gold": gold, "fire": fire}
        self.mustered = taken
        self.raises(tick, taken, kind, what_for, because)

    def raises(self, tick, number, kind, what_for, because):
        """Her line for Daniel about men she raises."""
        self.say(
            "Takt %d: wirbt %d %s an. Zweck: %s (es fehlen %d von %d). Gold %d, freie Bauern %d."
            % (
                tick,
                number,
                RECRUITS[kind],
                what_for,
                because["missing"],
                because["size"],
                because["gold"],
                because["idle_peasants"],
            )
        )

    def quickly_raised(self, tick):
        """Whom her quick hand has raised since her last look (hands.Press.raise_men): into her books, the record and her log, each
        order with the need it was for. Gives how many it has raised in all - from there on it counts her next levy -, and how many
        of these her list of units may not show on their way yet."""
        found, in_all = self.press.recruits(self.slot)
        for one in found:
            kind, (order, what_for) = one.levy.kind, one.levy.told
            self.coming[kind] = self.coming.get(kind, 0) + one.number
            because = dict(order["because"], gold=one.gold, missing=one.missing)
            because["idle_peasants"] = one.fire - one.levy.leaves
            order = dict(order, number=one.number, because=because)
            self.note("order", one.tick, answer="queued", **order)
            self.pays(one.tick, one.number * army.PRICE[kind])
            self.recruited(tick, {"tick": one.tick, "type": kind}, one.number)
            self.raises(one.tick, one.number, kind, what_for, because)
        return in_all, sum(one.number for one in found if one.tick >= tick)

    def recruited(self, tick, order, number):
        """Into the record: how many recruits of an order the game took."""
        self.note(
            "outcome",
            tick,
            order_tick=order["tick"],
            unit_type=order["type"],
            number=number,
            result="recruited" if number else "not_recruited",
        )

    def settle(self, tick, have):
        """A recruit order of which her gold and her fire showed nothing: somebody was recruited after all when
        the eye shows more units of that kind than she can account for; nobody was when none has shown after
        the time a recruit takes to show and nobody else of that kind is on his way."""
        doubt = self.doubt
        if not doubt:
            return
        kind = doubt["type"]
        more = have.get(kind, 0) + self.coming.get(kind, 0) - doubt["known"]
        if more > 0:
            self.doubt = self.turned_down = None
            self.recruited(tick, doubt, min(doubt["number"], more))
        elif tick - doubt["tick"] > RECRUIT_SHOWN_WITHIN and not self.coming.get(kind):
            self.doubt = None
            self.recruited(tick, doubt, 0)
            self.say(
                "Takt %d: Von %d %s hat das Spiel keinen angeworben."
                % (tick, doubt["number"], RECRUITS[kind])
            )

    def lead(self, view, picture):
        """Her fighters: what her council decides for this picture (ai/brain/army.py), handed to the game in one go. An
        order goes out once; one that could not be handed over is taken back, so that the next picture brings it
        again. She says how she plays when that changes."""
        if self.stopped:
            return
        tick = view["tick"]
        self.led, self.pictured = tick, picture
        orders = self.council.decide(picture)
        for part, what in self.council.trouble:
            if self.failed.get(part) != what:  # once, not at every view
                self.failed[part] = what
                self.say(
                    "Takt %d: Ihr %s ging nicht (%s). Alle anderen bekommen ihre Befehle weiter."
                    % (tick, PARTS[part], what)
                )
        at_home = [
            order
            for order in orders
            if order["mode"] == "defend" and order["because"]["reason"] == "threat_at_home"
        ]
        self.defending = (sum(len(order["units"]) for order in at_home), len(at_home))
        self.board[self.slot] = {**self.council.raids.claims(), **self.council.strikes.claims()}
        # without the list of units nobody knows where they are: what she told her other places last stays
        if not picture["blind"]:
            self.fronts[self.slot] = self.council.strikes.front(picture)
        self.strikes_out(tick, picture)
        self.raids_out(tick)
        # what her fighters no longer do she has no word about any more: the next raid or threat is said again
        self.said_of = {m: at for m, at in self.said_of.items() if m in self.council.playing}
        back_on_guard = self.council.mode == "guard" and self.top != "guard"
        if orders:  # a view without an order tells nothing: before her first fighters there is nothing to say
            self.top = self.council.mode
        for order in orders:
            if order["because"]["reason"] in LORD_LINES:
                self.lord_goes(tick, order, picture)
            else:
                self.announce(tick, order, picture, back_on_guard)
        self.hand_on(tick, self.off_the_moat(orders, picture), picture["positions"])
        self.press_on(tick)

    def press_on(self, tick):
        """Until her next look her quick hand keeps those going who are out for something (hands.Press): it learns here who that is
        and at what each of them has been sent. And into the record how many had to hear their order again since her last look."""
        if self.press is None or self.stopped:
            return
        self.press.send_out(
            self.slot,
            {
                nr: hands.Goal(WHAT[verb], aim, past, to)
                for nr, (verb, aim, past, to) in self.council.goals().items()
            },
        )
        self.press.stay(self.slot, self.council.stays())
        self.press.weave(self.slot, self.council.weaves())
        again = self.press.told(self.slot)
        if again:
            units, times = sorted(again), sum(again.values())
            self.note("event", tick, name="pressed", units=units, times=times)

    def strikes_out(self, tick, picture):
        """Her assassins set off: at what, what she reckons with there, and what else she could have gone at. A wave of them
        begins: which houses, and what she expects of it. What became of a storm on a lord (storms_out). And once a game month
        what her strikes have come to."""
        strikes = self.council.strikes
        for squad in strikes.sent:
            self.sets_off(tick, picture, squad)
        for enemy, how, units, crew in strikes.lanes:
            self.sappers_out(tick, enemy, how, units, crew)
        self.storms_out(tick, strikes.storms)
        for enemy, units, count, gain in strikes.waves:
            goals = [
                [number, picture["houses"][number].kind, men]
                for number, men in sorted(count.items())
            ]
            kinds = [kind for _number, kind, _men in goals]
            worth = sum(raid.WORTH.get(kind, 0) for kind in kinds)
            names = ", ".join(
                HOUSES[kind] + (" (%d mal)" % kinds.count(kind) if kinds.count(kind) > 1 else "")
                for kind in sorted(set(kinds), key=lambda kind: (-raid.WORTH.get(kind, 0), kind))
            )
            self.say(
                "Takt %d: Welle gegen Platz %d: %d Meuchelmörder %s aus der Deckung %san %d Gebäude: %s. %s "
                "%d Gold wert. Nach Abzug ihrer Verluste rechnet sie mit %d Gold Gewinn."
                % (
                    tick,
                    enemy,
                    len(units),
                    "geht" if len(units) == 1 else "gehen",
                    "" if len(units) == 1 else "zugleich ",
                    len(goals),
                    names,
                    "Es ist" if len(goals) == 1 else "Die sind",
                    worth,
                    round(gain),
                )
            )
            self.note(
                "event",
                tick,
                name="strike_wave",
                units=units,
                against=enemy,
                goals=goals,
                worth=worth,
                gold=round(gain),
            )
        for enemy, units, found in strikes.hunts:
            self.hunts_out(tick, picture, enemy, units, found)
        for enemy, thought in strikes.thoughts:
            self.thought(tick, enemy, thought)
        over = {squad.enemy: len(squad.units) for squad in strikes.squads if squad.over}
        for enemy in sorted(set(over) - self.over_at):
            self.say(
                "Takt %d: Für ihre Meuchelmörder bei Platz %d (%d) lohnt sich keine Welle mehr. Sie bleiben dort in "
                "Deckung: Was er neu baut, reißen sie ab." % (tick, enemy, over[enemy])
            )
        self.over_at = set(over)
        self.rides(tick)
        month, tally = tick // economy.MONTH_TICKS, strikes.tally
        now = (tally["sent"], tally["lost"], sum(tally["razed"].values()))
        if self.strikes_told is None:
            self.strikes_told = (month, now)
        if self.strikes_told[0] == month:
            return
        changed, self.strikes_told = self.strikes_told[1] != now, (month, now)
        if not changed:
            return
        worth = sum(raid.WORTH.get(kind, 0) * number for kind, number in tally["razed"].items())
        takings, killed = strikes.takings, strikes.takings.killed
        self.say(
            "Takt %d: Ihre Meuchelmörder bisher: %d zogen los, %d sind gefallen. %d Gebäude haben sie abgerissen. Das hat "
            "die Gegner rund %d Gold gekostet. Neben ihnen fielen %d Arbeiter und %d Kämpfer."
            % (tick, *now, worth, killed["workers"], killed["soldiers"])
        )
        self.note(
            "event",
            tick,
            name="strikes",
            sent=tally["sent"],
            lost=tally["lost"],
            razed=sorted(map(list, tally["razed"].items())),
            worth=worth,
            killed=[killed["workers"], killed["soldiers"]],
            book=self.books_of(takings),
        )

    def rides(self, tick):
        """Once a month what her mounted archers have come to, when that has changed."""
        band, month = self.council.riders, tick // economy.MONTH_TICKS
        killed = band.takings.killed
        now = killed["workers"], killed["soldiers"], band.fallen
        if month == self.riders_told[0] or now == self.riders_told[1]:
            return
        self.riders_told = month, now
        self.say(
            "Takt %d: Ihre berittenen Bogenschützen bisher: Sie haben %d Arbeiter und %d Kämpfer erschossen, %d von ihnen sind "
            "gefallen." % (tick, *now)
        )
        self.note(
            "event",
            tick,
            name="riders",
            killed=list(now[:2]),
            lost=band.fallen,
            book=self.books_of(band.takings),
        )

    @staticmethod
    def books_of(takings):
        """For each enemy: what her men took and lost there and for how many ticks they were there, as far as it still counts."""
        return [
            [enemy, round(book.took), round(book.lost), round(book.ticks)]
            for enemy, book in sorted(takings.books.items())
        ]

    def thought(self, tick, enemy, thought):
        """What she weighed for her assassins before his castle (ai/brain/strike.py, Thought), for the record only. In team probe 65
        (27.12.2026) 54 of them stood before Saladin's castle for 11,000 ticks, and nothing told why they did not go in."""
        press = thought.press
        self.note(
            "event",
            tick,
            name="strike_thinks",
            units=thought.units,
            against=enemy,
            **{
                name: round(100 * getattr(thought, name), 1)
                for name in ("now", "later", "wave", "hunt", "elsewhere")
            },
            comes=[[round(ticks), round(men, 1)] for ticks, men in thought.comes],
            chance=round(press.reckoned[1], 2) if press else None,
            fall=round(press.reckoned[2], 1) if press else None,
            ticks=round(press.ticks) if press else None,
            men=round(sum(left for _, left in press.men) / army.strike.FULL, 1) if press else None,
            does=thought.does,
        )

    def hunts_out(self, tick, picture, enemy, units, found):
        """Some of her assassins go together at some of his soldiers who stand away from the others (ai/brain/hunt.py)."""
        kinds = [picture["hostile_kinds"].get(nr) for nr in sorted(found.falls)]
        names = ", ".join(
            FOES.get(kind, "Kämpfer")
            + (" (%d mal)" % kinds.count(kind) if kinds.count(kind) > 1 else "")
            for kind in sorted(set(kinds), key=lambda kind: (-kinds.count(kind), kind))
        )
        worth = sum(army.strike.aims.SOLDIER.get(kind, 0) for kind in kinds)
        there = [
            nr for one in self.council.strikes.squads if one.enemy == enemy for nr in one.units
        ]
        waits = len(set(there) - set(units))
        self.say(
            "Takt %d: %d Meuchelmörder %s %sauf %d Soldaten von Platz %d los, %s abseits %s: %s. %s ihn %d Gold gekostet, "
            "und ohne %s hat es ihr Sturm auf seinen Lord leichter.%s"
            % (
                tick,
                len(units),
                "geht" if len(units) == 1 else "gehen",
                "" if len(units) == 1 else "zusammen ",
                len(kinds),
                enemy,
                "der" if len(kinds) == 1 else "die",
                "steht" if len(kinds) == 1 else "stehen",
                names,
                "Der hat" if len(kinds) == 1 else "Die haben",
                worth,
                "ihn" if len(kinds) == 1 else "sie",
                ""
                if not waits
                else " Der andere wartet solange."
                if waits == 1
                else " Die anderen %d warten solange zusammen." % waits,
            )
        )
        self.note(
            "event",
            tick,
            name="strike_hunt",
            units=units,
            against=enemy,
            goals=[[nr, picture["hostile_kinds"].get(nr)] for nr in sorted(found.falls)],
            worth=worth,
            gold=round(found.gain),
            fall=round(found.lost / army.strike.FULL, 1),
            ticks=round(found.ticks),
        )

    def sets_off(self, tick, picture, squad):
        """A squad of her assassins sets off: at what, what she reckons with there, and what else there was to go at when she chose -
        gold for 100 ticks each, by the same reckoning."""
        aim, enemy, men = squad.aim, squad.enemy, len(squad.units)
        others = [] if squad.onward else self.council.strikes.aims.looked_at
        others = [one for one in others if (one.enemy, one.what) != (enemy, aim.what)]
        one, how = men == 1, "weiter " if squad.onward else "" if men == 1 else "zusammen "
        lines = [
            "Takt %d: %d Meuchelmörder %s %sgegen %s von Platz %d."
            % (tick, men, "zieht" if one else "ziehen", how, AIMS[aim.what][1], enemy),
            "An seiner Burg stehen jetzt %d Kämpfer." % picture["defence"].get(enemy, 0),
            "Nach ihrer Rechnung ist ihr das %d Gold wert%s."
            % (
                round(aim.gold),
                "" if one else ", und %d von ihnen fallen dabei" % round(aim.lost),
            ),
        ]
        if aim.what == "lord":
            lines.append("Er fällt in %d von 100 Fällen." % round(100 * aim.chance))
        if others:
            choices = (
                "%s von Platz %d (%d)" % (AIMS[one.what][0], one.enemy, 100 * one.rate)
                for one in others
            )
            lines.append("In 100 Takten sind das %d Gold;" % round(100 * aim.rate))
            lines.append("zur Wahl standen auch %s." % ", ".join(choices))
        lines.append(
            (
                "Er wartet bei (%d,%d), wo ihn keiner seiner Soldaten sieht."
                if one
                else "Sie sammeln sich bei (%d,%d), wo sie keiner seiner Soldaten sieht."
            )
            % squad.gather
        )
        if squad.then:
            waits, goes = ("wartet er", "geht") if one else ("warten sie", "gehen")
            lines.append(
                "Danach %s dort auf Verstärkung (%d Mann) und %s mit ihr an seinen Lord."
                % (waits, squad.then.men, goes)
            )
        self.say(" ".join(lines))
        self.note(
            "event",
            tick,
            name="strike_sent",
            units=list(squad.units),
            against=enemy,
            gather=list(squad.gather),
            aim=aim.what,
            gold=round(aim.gold),
            chance=round(aim.chance, 2),
            fall=round(aim.lost, 1),
            ticks=round(aim.work),
            choices=[
                [
                    at.enemy,
                    int(at.what == "lord"),
                    at.men,
                    round(at.gold),
                    round(at.work + at.waits),
                ]
                for at in [aim, *others]
            ],
        )

    def sappers_out(self, tick, enemy, how, units, crew):
        """What becomes of the slaves who open a castle for her assassins (ai/brain/sappers.py): they set off, they go in, and whether
        the lane is through."""
        lane, men = crew.lane, len(units)
        fields = {"units": list(units), "against": enemy}
        left = {0: "lebt keiner mehr", 1: "lebt noch einer"}.get(men, "leben noch %d" % men)
        fall = crew.plan.lost if how == "goes" else lane.lost
        numbers = (
            "Dafür brauchen sie rund %d Takte am Wasser, und etwa %d von ihnen fallen dabei."
            % (
                round(lane.ticks),
                round(fall),
            )
        )
        if how in ("goes", "begins"):
            fields.update(lane=[list(tile) for tile in lane.tiles], ticks=round(lane.ticks))
            fields["fall"] = round(fall, 1)
        if how == "goes":
            fields["gather"] = list(crew.gather)
            line = (
                "%d Sklaven ziehen mit gegen Platz %d. Kein Weg führt dort zu seinem Lord, auch nicht über die Mauern, denn "
                "sein Burggraben hat keine Lücke. Sie warten bei (%d,%d) auf die Meuchelmörder und schütten dann eine Gasse "
                "von %d Grabenfeldern zu. %s Dahinter gehen die Meuchelmörder hinein."
                % (men, enemy, *crew.gather, len(lane.tiles), numbers)
            )
        elif how == "begins":
            line = (
                "Die Meuchelmörder stehen bei Platz %d in Deckung. %d Sklaven gehen jetzt an seinen Burggraben und schütten "
                "%d Felder zu. %s" % (enemy, men, len(lane.tiles), numbers)
            )
        elif how == "open":
            line = (
                "Durch den Burggraben von Platz %d führt jetzt eine Gasse, der Weg zu seinem Lord ist frei. Von den Sklaven %s."
                % (enemy, left)
            )
        else:
            line = (
                "Den Burggraben von Platz %d bekommen ihre Sklaven nicht mehr zugeschüttet. Von ihnen %s."
                % (enemy, left)
            )
        self.say("Takt %d: %s" % (tick, line))
        name = {"goes": "sent", "begins": "begin"}.get(how, how)
        self.note("event", tick, name="sappers_" + name, **fields)

    def storms_out(self, tick, storms):
        """What became of her storms on enemy lords at this picture. From one that was played to its end she learns: how its losses
        stood to those she had reckoned goes into the file of her experience, for this match and for the later ones."""
        for enemy, how, units, press in storms:
            gold, chance, lost, ticks = press.reckoned
            men, left = len(press.went), len(units)
            line = {
                "turns": "%s %d Meuchelmörder nehmen einen anderen Weg zum Lord%s und sammeln sich vorher neu bei (%d,%d)."
                % (
                    TURNS.get(press.turn, TURNS["costs"]) % enemy,
                    left,
                    ", über die Mauer" if press.over else ", zu Fuß",
                    *press.entry[0],
                ),
                "begins": "%d Meuchelmörder gehen zugleich an den Lord von Platz %d. Nach ihrer Rechnung fällt er in %d von "
                "100 Fällen, und %d von ihnen fallen dabei."
                % (men, enemy, round(100 * chance), round(lost)),
                "breaks_off": "Ihre %d Meuchelmörder lassen vom Lord von Platz %d ab: %s"
                % (left, enemy, BREAKS_OFF[press.why]),
                "wins": "Der Lord von Platz %d ist gefallen und mit ihm seine Burg. Von %d Meuchelmördern leben noch %d."
                % (enemy, men, left),
                "fails": "Der Sturm auf den Lord von Platz %d ist gescheitert: Alle %d Meuchelmörder sind gefallen. Er hat "
                "noch %d %% seiner Gesundheit."
                % (enemy, men, round(100 * press.left / press.full)),
            }[how]
            if press.luck is not None:
                line += (
                    " Die Verluste %s %s mal so hoch wie gerechnet - damit rechnet sie ab jetzt mit."
                    % (
                        "wären am Ende" if how == "breaks_off" else "waren",
                        ("%.1f" % press.luck).replace(".", ","),
                    )
                )
                lesson = {
                    "game": self.effective_game_key(),
                    "balance_fingerprint": corpus.balance_fingerprint(self.rules),
                    "tick": tick,
                    "storm": press.luck,
                }
                lesson["reckoning"] = army.strike.aims.RECKONING
                if not self.frozen:
                    remember(self.experience, lesson)
            self.say("Takt %d: %s" % (tick, line))
            self.note(
                "event",
                tick,
                name="storm_" + how,
                units=units,
                against=enemy,
                gold=round(gold),
                chance=round(chance, 2),
                fall=round(lost, 1),
                ticks=round(ticks),
                health=0 if how == "wins" else round(press.left),
                luck=press.luck,
            )

    def raids_out(self, tick):
        """A squad of her slaves sets off: where to, where they gather, and what she reckons it costs him and her. And once a
        game month what all her raids have come to - whether they were worth it (Daniel wants her to judge her own plans,
        24.12.2026)."""
        raids = self.council.raids
        sent, raids.sent = raids.sent, []
        for units, found, kinds, gather in sent:
            goals = ", ".join(
                HOUSES[kinds[goal]] + (" (%d)" % number if number > 1 else "")
                for goal, number in sorted(found.goals.items(), key=lambda g: (-g[1], g[0]))
            )
            self.say(
                "Takt %d: %d Sklaven ziehen zusammen gegen Platz %d los.%s Ziele: %s. Nach ihrer Rechnung kostet das ihn "
                "%d Gold, und %d von ihnen fallen (%d Gold)."
                % (
                    tick,
                    len(units),
                    found.owner,
                    " Sie sammeln sich bei (%d,%d), wo sie noch niemand trifft, und gehen dann alle zugleich hinein."
                    % gather
                    if gather
                    else "",
                    goals,
                    round(found.gold),
                    round(found.lost),
                    round(found.lost) * raid.SLAVE_COSTS,
                )
            )
            self.note(
                "event",
                tick,
                name="raid_sent",
                units=units,
                against=found.owner,
                goals=[
                    [goal, kinds[goal], number, round(found.chances[goal], 3)]
                    for goal, number in sorted(found.goals.items())
                ],
                gather=list(gather) if gather else None,
                gold=round(found.gold),
                lost=round(found.lost, 1),
                ticks=found.ticks,
            )
        month, tally = tick // economy.MONTH_TICKS, raids.tally
        burnt, reached = sum(tally["lit"].values()), sum(tally["spread"].values())
        now = (tally["sent"], tally["lost"], burnt, reached)
        if self.raids_told is None:
            self.raids_told = (month, now)
        if self.raids_told[0] == month:
            return
        changed, self.raids_told = self.raids_told[1] != now, (month, now)
        if not changed:
            return
        worth, believed = raids.came(), round(raids.believed(), 2)
        less = "" if believed == 1 else " Darum glaubt sie der nächsten Rechnung nur zu %d %%."
        self.say(
            "Takt %d: Ihre Raubzüge bisher: %d Sklaven zogen los, %d sind gefallen. %d Gebäude haben sie angezündet, "
            "auf %d weitere sprang das Feuer über. Das hat die Gegner rund %d Gold gekostet, gerechnet hatte sie mit %d.%s"
            % (
                tick,
                tally["sent"],
                tally["lost"],
                burnt,
                reached,
                worth,
                round(tally["gold"]),
                less and less % round(100 * believed),
            )
        )
        self.note(
            "event",
            tick,
            name="raids",
            sent=tally["sent"],
            lost=tally["lost"],
            lit=sorted(map(list, tally["lit"].items())),
            spread=sorted(map(list, tally["spread"].items())),
            worth=worth,
            gold=round(tally["gold"]),
            fall=round(tally["fall"], 1),
            believed=believed,
        )

    def announce(self, tick, order, picture, back_on_guard):
        """Her line for Daniel about an order - once for each thing her fighters do: not again while the next
        orders of that kind have the same reason and lead to the same place. Of her guard at home she speaks
        when guarding is all her fighters do again (`back_on_guard`), once."""
        mode, because = order["mode"], order["because"]
        if mode == "raid" or because["reason"] in (
            "sets_out",
            "strike_gathers",
            "strike_covers",
            "strike_waits",
            "strike_hunts",
            "strike_lord",
            "strike_holds",
            "strike_sappers",
            "strike_fills",
        ):
            return  # raids_out and strikes_out have said it, once for a squad, a wave, a hunt and a storm
        if because["reason"] == "guards_lord":
            enemy, number, men = picture["lord_guard"]
            if men >= LOUDER * self.lord_guards:
                self.lord_guards, here = men, len(order["units"])
                his = army.guard.who_can_come(picture, enemy)
                self.say(
                    "Takt %d: %d Schwertkämpfer %s sich direkt neben ihren Lord, %d %s es werden. Bei Platz %s "
                    "hat sie %d Meuchelmörder gesehen, und die tauchen erst kurz vor ihr auf."
                    % (
                        tick,
                        here,
                        "stellt" if here == 1 else "stellen",
                        men,
                        "soll" if men == 1 else "sollen",
                        " und ".join(map(str, his)),
                        number,
                    )
                )
            return
        if because["reason"] == "covers_strike":
            if self.once_for(
                "cover",
                (because["place"], self.council.escort.plan and self.council.escort.plan.foe),
            ):
                self.say(
                    "Takt %d: %d Schützen gehen mit gegen Platz %d: Sie schießen seine Schützen neben den Gebäuden ab, bevor "
                    "ihre Meuchelmörder dort hineingehen."
                    % (tick, len(self.council.escort.out), because["place"])
                )
            return
        if because["reason"] == "harries":
            spot = self.council.riders.plan and self.council.riders.plan.spot
            if spot and self.once_for("harry", (because["place"], spot.tile)):
                self.say(
                    "Takt %d: %d berittene Bogenschützen reiten nach (%d,%d) und schießen von dort auf %d Leute von Platz %d. "
                    "Kommt ein Kämpfer nahe, reiten sie weiter."
                    % (
                        tick,
                        len(self.council.riders.out),
                        *spot.tile,
                        len(spot.prey),
                        because["place"],
                    )
                )
            return
        if because["reason"] == "rings_home":
            if self.once_for("ring", True):
                self.say(
                    "Takt %d: %d Schützen stellen sich im Ring um den Bergfried auf, damit sie fremde Meuchelmörder früher "
                    "sieht. Kommt jemand auf den Bergfried zu, gehen sie wieder hinauf."
                    % (tick, len(self.council.ring))
                )
            return
        if because["reason"] == "watches_farms":
            slaves = order["units"][0] in picture["army"]["raiders"]
            if self.once_for("scouts" if slaves else "lookouts", True):
                number = len((self.council.scouts if slaves else self.council.lookouts).at)
                self.say(
                    "Takt %d: %d %s %s bis zum nächsten %s draußen an ihren Plantagen und Werkstätten%s. Zweck: Fremde "
                    "Meuchelmörder sieht sie nur, wenn jemand von ihr in der Nähe steht."
                    % (
                        tick,
                        number,
                        "Sklaven" if slaves else "Meuchelmörder",
                        "wartet" if number == 1 else "warten",
                        "Raubzug" if slaves else "Schlag",
                        ""
                        if number == 1
                        else ", jeder an einem anderen Platz"
                        if slaves
                        else ", zu zweit an einem Platz",
                    )
                )
            return
        if mode == "guard":
            if not back_on_guard or self.guard_said == tick:
                return
            self.guard_said = tick
        elif mode == "strike":
            # each house once, and each of his fighters: two of her teams at work take turns at every picture
            about = (
                because["reason"],
                because["place"],
                order.get("building") or order.get("target"),
            )
            if about in self.said_of.setdefault(mode, set()):
                return
            self.said_of[mode].add(about)
        else:
            about = (because["reason"], because["place"], order.get("building"))
            if because["reason"] == "raid_at_home":
                about += (order["verb"],)  # her men's line and her shooters' line, each once
            if self.said_of.get(mode) == about:
                return
            self.said_of[mode] = about
        self.say(self.plays(tick, mode, order, picture))

    def plays(self, tick, mode, order, picture):
        """Her line for Daniel about what her fighters do; `order` is the order that begins it."""
        melee, shooters = (len(picture["army"][part]) for part in ("melee", "ranged"))
        because, sent = order["because"], len(order["units"])
        if mode == "strike":
            return self.strikes_at(tick, order, picture)
        if mode == "defend" and because["reason"] == "unseen_at_home":
            return (
                "Takt %d: Jemand reißt ihre Gebäude bei (%d,%d) ab, und niemand ist zu sehen: Das sind Meuchelmörder. %d "
                "Nahkämpfer %s hin, denn vor ihnen werden sie sichtbar."
                % (tick, *order["to"], sent, "geht" if sent == 1 else "gehen")
            )
        if mode == "defend" and because["reason"] == "raid_at_home" and order["verb"] == "move":
            return (
                "Takt %d: Ihre %d Schützen verlassen den Bergfried und rücken bis auf Schussweite an die Kämpfer von "
                "Platz %d heran, die an ihren Gebäuden stehen. Vom Bergfried aus reichen sie nicht hin."
                % (tick, sent, because["place"])
            )
        if mode == "defend" and because["reason"] == "raid_at_home":
            there = because["threats"]
            return (
                "Takt %d: %d Gegner von Platz %d %s an ihren Gebäuden, abseits vom Bergfried. %d von %d ihrer Leute "
                "%s %s an - so viele, wie nach ihrer Rechnung gewinnen, und für jeden einen, soweit sie reichen."
                % (
                    tick,
                    there,
                    because["place"],
                    "ist" if there == 1 else "sind",
                    sent,
                    melee + len(picture["army"]["raiders"]),
                    "greift" if sent == 1 else "greifen",
                    "ihn" if there == 1 else "sie",
                )
            )
        if mode == "defend":
            # her men are dealt out over the enemies at her keep (army.py, _spread): the line counts all of them
            sent, enemies = self.defending if self.defending[1] else (sent, 1)
            spread = ", verteilt auf %d von ihnen" % enemies if enemies > 1 else ""
            return (
                "Takt %d: Feinde an ihrem Bergfried (%d). %d von %d Nahkämpfern greifen sie an%s."
                % (
                    tick,
                    because["threats"],
                    sent,
                    melee,
                    spread,
                )
            )
        if mode == "help":
            return (
                "Takt %d: Am Bergfried von Platz %d stehen %d Feinde und %d eigene Kämpfer. Sie schickt %d von %d "
                "Nahkämpfern zu Hilfe."
                % (
                    tick,
                    because["place"],
                    because["threats"],
                    picture["guards"].get(because["place"], 0),
                    sent,
                    melee,
                )
            )
        line = "Takt %d: Ihre Kämpfer stehen Wache am Bergfried (%d Nahkämpfer, %d Schützen)." % (
            tick,
            melee,
            shooters,
        )
        strikes_obj = self.council.strikes
        planned_cached = getattr(strikes_obj, "planned", None)
        memo_cached = getattr(strikes_obj, "_plan_memo", None)
        offer_fn = getattr(strikes_obj, "offer", None)
        is_custom_offer = (
            offer_fn is not None
            and getattr(offer_fn, "__func__", None) is not army.strike.Strikes.offer
        )
        wanted = None
        if is_custom_offer:
            wanted = offer_fn(picture)
        elif planned_cached is not None and planned_cached[2] is not None:
            plan_c = strikes_obj._small(picture, planned_cached[2])
            wanted = (plan_c.more.enemy, plan_c.men, plan_c.more.what) if plan_c.men else None
        elif memo_cached is not None and memo_cached[2] is not None:
            plan_c = strikes_obj._small(picture, memo_cached[2], offered=memo_cached[3])
            wanted = (plan_c.more.enemy, plan_c.men, plan_c.more.what) if plan_c.men else None
        if wanted is None:
            return line
        enemy, men, what = wanted
        waits = len(self.council.strikes.waits(picture))
        begins = (
            " %d Meuchelmörder warten, bis sie %d sind. Dann ziehen sie" % (waits, men)
            if waits
            else " Sie will %d Meuchelmörder anwerben. Dann ziehen sie" % men
        )
        return (
            line
            + begins
            + (
                " gegen Platz %d (Ziel: %s): Mit so vielen bringt es am meisten."
                % (enemy, AIMS[what][0])
            )
        )

    def strikes_at(self, tick, order, picture):
        """Her line about assassins who begin something."""
        why, enemy, sent = (
            order["because"]["reason"],
            order["because"]["place"],
            len(order["units"]),
        )
        one = sent == 1
        if why == "strike_house":
            return "Takt %d: %d Meuchelmörder %s bei Platz %d abzureißen: %s." % (
                tick,
                sent,
                "beginnt" if one else "beginnen",
                enemy,
                HOUSES[picture["houses"][order["building"]].kind],
            )
        if why == "strike_leaves":
            return (
                "Takt %d: %d Meuchelmörder %s bei Platz %d in Deckung, bis die nächste Welle losgeht: Allein ist dort "
                "kein Gebäude den Beschuss wert." % (tick, sent, "geht" if one else "gehen", enemy)
            )
        return "Takt %d: %d Meuchelmörder %s bei Platz %d eine Wache an (%s)." % (
            tick,
            sent,
            "greift" if one else "greifen",
            enemy,
            FOES.get(picture["hostile_kinds"].get(order["target"]), "Kämpfer"),
        )

    def lord_goes(self, tick, order, picture):
        """Her line for what her own lord does (army.Council._lord): once for each going out, not for every enemy he goes at."""
        reason, place = order["because"]["reason"], order["because"]["place"]
        if self.lord_line == reason:
            return
        self.lord_line = reason
        health = round(100 * picture["lord_unit"]["health"] / army.FIGHT["health"][army.LORD])
        self.say(LORD_LINES[reason] % {"tick": tick, "place": place, "health": health})

    def off_the_moat(self, orders, picture):
        """The same orders, with nobody sent to a tile where her moat is marked, and one more for each who stands on such a tile and can
        not dig it: one tile aside. The game lets nobody dig where one of them stands (army.FILLS_MOATS). An assassin who was told
        to wait on the last tile of the moat around her granary stood there for 12,800 ticks, and it was never dug: four
        slaves were sent to it again and again (match 20261230T142528Z, tick 1,093 to 13,909)."""
        m = self.roads.map
        rings = [part for part in (self.water and self.water.works.ring, self.mason.ring) if part]
        marks = {c for part in rings for c in part.marked(m)} if m is not None else set()
        if not marks:
            return orders
        cell = mason.ring.cell

        def aside(tile):
            for far in range(1, 1 + max(len(part.strip) for part in rings)):
                free = [
                    (tile[0] + x, tile[1] + y)
                    for x in range(-far, far + 1)
                    for y in range(-far, far + 1)
                    if max(abs(x), abs(y)) == far
                ]
                free = [one for one in free if m.link[cell(one)] and cell(one) not in marks]
                if free:
                    return free[0]
            return tile

        told, found = set(), []
        for order in orders:
            told.update(order["units"])
            to = army.AIM[order["verb"]]
            if order["verb"] in ("move", "guard") and cell(tuple(order[to])) in marks:
                order = {**order, to: aside(tuple(order[to]))}
            found.append(order)
        for nr in sorted(set(picture["idle"]) - told):
            here, kind = picture["positions"].get(nr), picture["kinds"].get(nr)
            if here is None or kind is None or kind in army.FILLS_MOATS or kind == army.LORD:
                continue
            if cell(tuple(here)) in marks:
                order = self.council._order(
                    picture, "dig", "move", aside(tuple(here)), "clears_moat", self.slot
                )
                found.append({**order, "units": [nr]})
        return found

    def hand_on(self, tick, orders, positions):
        """The orders of her council to the game, all in one go (hands.order), and into the record with what became of each. An
        order the game takes no tile for is taken back from the council, so that it comes again - but the game is asked
        again only when the first of its units is another one or stands elsewhere: the same question would get the same
        answer. When the bridge does not answer for all of them, all of them come again."""
        go, storms = [], [squad for squad in self.council.strikes.squads if squad.storm]
        climb = {nr for squad in storms if squad.storm.over for nr in squad.units}
        for order in orders:
            verb, units = order["verb"], order["units"]
            what, aim = (
                WHAT.get(
                    verb,
                    "run" if order.get("runs") else "first" if order.get("first") else "walk",
                ),
                order[army.AIM[verb]],
            )
            # among his walls whoever walks stops first (hands.order). Not on a way over them: he climbs either way, and would
            # stand in sight of who guards them
            if order.get("lord"):
                what = "lord"
            at_him = verb == "attack" and order["because"]["reason"] == "strike_lord"
            if at_him and not climb.issuperset(units):
                what = "storm"
            first = (units[0], positions.get(units[0]))
            if what in hands.TO_A_TILE and self.no_way.get((verb, tuple(aim))) == first:
                self.council.forget(units)
                continue
            go.append((order, what, aim, first))
        if not go:
            return
        if self.press is not None:  # what her quick hand would still tell them is out of date now
            self.press.let_be(self.slot, {nr for order, *_ in go for nr in order["units"]})
        real_hands = callable(getattr(self.hands, "send", None)) and callable(
            getattr(self.hands, "stamped", None)
        )
        has_attack_wall = callable(getattr(self.hands, "attack_wall", None))
        has_attack_building = callable(getattr(self.hands, "attack_building", None))
        building_meta = getattr(self, "_building_meta", None) or {}

        def _use_wall_dispatch(what):
            return what == "attack_ground" and (has_attack_wall or real_hands)

        def _use_building_dispatch(order, what, aim):
            if what != "building" or not has_attack_building:
                return False
            return (
                order.get("verb") == "attack_building"
                or order.get("target_uid") is not None
                or order.get("target_kind") is not None
                or real_hands
                or int(aim) in building_meta
            )

        std_indices = [
            idx
            for idx, (order, what, aim, _first) in enumerate(go)
            if not _use_wall_dispatch(what) and not _use_building_dispatch(order, what, aim)
        ]
        wall_indices = [
            idx for idx, (_order, what, _aim, _first) in enumerate(go) if _use_wall_dispatch(what)
        ]
        bldg_indices = [
            idx
            for idx, (order, what, aim, _first) in enumerate(go)
            if _use_building_dispatch(order, what, aim)
        ]
        answers = [None] * len(go)
        outcomes = {}
        if std_indices:
            try:
                std_answers = self.hands.order(
                    [(go[idx][0]["units"], go[idx][1], go[idx][2]) for idx in std_indices]
                )
            except hands.NoAnswer:
                for order, *_ in go:
                    self.council.forget(order["units"])
                raise
            except hands.NotStamped:
                std_answers = [hands.Told("not_stamped")] * len(std_indices)
            for idx, ans in zip(std_indices, std_answers, strict=True):
                answers[idx] = ans
        if wall_indices:
            if has_attack_wall:
                for idx in wall_indices:
                    order, _what, aim, _first = go[idx]
                    place_slot = int((order.get("because") or {}).get("place", 0) or 0)
                    try:
                        res = self.hands.attack_wall(
                            order["units"],
                            tuple(aim),
                            owner=place_slot if place_slot > 0 else None,
                            exact=True,
                        )
                    except hands.NoAnswer:
                        for j in range(len(go)):
                            if answers[j] is None:
                                self.council.forget(go[j][0]["units"])
                        raise
                    except hands.NotStamped:
                        answers[idx] = hands.Told("not_stamped")
                        continue
                    if isinstance(res, hands.DispatchOutcome) or (
                        hasattr(res, "ok") and hasattr(res, "commands")
                    ):
                        outcomes[idx] = res
                        if bool(res.ok) and int(getattr(res, "commands", 0)) > 0:
                            answers[idx] = hands.Told(
                                "queued", spot=getattr(res, "spot", None) or tuple(aim), place=1
                            )
                        else:
                            answers[idx] = hands.Told("refused")
                    elif res:
                        answers[idx] = hands.Told("queued", spot=tuple(aim), place=1)
                    else:
                        answers[idx] = hands.Told("refused")
            else:
                wall_cmds = []
                for idx in wall_indices:
                    order, _what, aim, _first = go[idx]
                    place_slot = int((order.get("because") or {}).get("place", 0) or 0)
                    wall_cmds.append(
                        {
                            "player": self.slot,
                            "angriff": {
                                "einheiten": [int(nr) for nr in order["units"]],
                                "mauer": {
                                    "x": int(aim[0]),
                                    "y": int(aim[1]),
                                    "owner": place_slot,
                                    "exact": True,
                                },
                            },
                        }
                    )
                try:
                    wall_lines = self.hands.send(wall_cmds)
                    wall_text = self.hands.stamped(wall_lines)
                    parsed_wall = hands.parse_dispatch_results(wall_lines)
                    queued_places = [int(p) for p in hands.QUEUED.findall(wall_text)]
                    for pos_i, idx in enumerate(wall_indices):
                        aim = go[idx][2]
                        if pos_i < len(parsed_wall):
                            out_w = parsed_wall[pos_i]
                            outcomes[idx] = out_w
                            if out_w.ok and out_w.commands > 0:
                                answers[idx] = hands.Told(
                                    "queued", spot=out_w.spot or tuple(aim), place=1
                                )
                            else:
                                answers[idx] = hands.Told("refused")
                        elif pos_i < len(queued_places):
                            answers[idx] = hands.Told(
                                "queued", spot=tuple(aim), place=queued_places[pos_i]
                            )
                        else:
                            answers[idx] = hands.Told("refused")
                except hands.NoAnswer:
                    for j in range(len(go)):
                        if answers[j] is None:
                            self.council.forget(go[j][0]["units"])
                    raise
                except hands.NotStamped:
                    for idx in wall_indices:
                        answers[idx] = hands.Told("not_stamped")
        if bldg_indices:
            for idx in bldg_indices:
                order, _what, aim, _first = go[idx]
                meta_b = building_meta.get(int(aim)) or {}
                b_uid = order.get("target_uid")
                if b_uid is None and meta_b.get("uid"):
                    b_uid = int(meta_b["uid"])
                b_kind = order.get("target_kind")
                if b_kind is None and meta_b.get("type") is not None:
                    b_kind = int(meta_b["type"])
                try:
                    fn_ab = self.hands.attack_building
                    ab_kw = {}
                    if b_uid is not None and int(b_uid) > 0 and _accepts_kwarg(fn_ab, "target_uid"):
                        ab_kw["target_uid"] = int(b_uid)
                    if b_kind is not None and _accepts_kwarg(fn_ab, "target_kind"):
                        ab_kw["target_kind"] = int(b_kind)
                    res = fn_ab(order["units"], int(aim), **ab_kw)
                except hands.NoAnswer:
                    for j in range(len(go)):
                        if answers[j] is None:
                            self.council.forget(go[j][0]["units"])
                    raise
                except hands.NotStamped:
                    answers[idx] = hands.Told("not_stamped")
                    continue
                if isinstance(res, hands.DispatchOutcome) or (
                    hasattr(res, "ok") and hasattr(res, "commands")
                ):
                    outcomes[idx] = res
                    if bool(res.ok) and int(getattr(res, "commands", 0)) > 0:
                        answers[idx] = hands.Told("queued", spot=None, place=1)
                    else:
                        answers[idx] = hands.Told("refused")
                elif res:
                    answers[idx] = hands.Told("queued", spot=None, place=1)
                else:
                    answers[idx] = hands.Told("refused")
        if getattr(self.hands, "stopped", None):
            units, ticks = self.hands.stopped
            self.note("event", tick, name="halted", units=units, ticks=ticks)
        self._last_dispatch_outcomes = []
        for idx, ((order, what, aim, first), told) in enumerate(zip(go, answers, strict=True)):
            verb, units = order["verb"], order["units"]
            line = {name: order[name] for name in ("verb", "mode", "units", "because")}
            if what in hands.TO_A_TILE:
                line["around"] = list(aim)
                line["to"] = None if told.spot is None else list(told.spot)
                if what == "run":
                    line["runs"] = True
            else:
                line[army.AIM.get(verb, "building")] = (
                    list(aim) if what in ("dig", "fill", "attack_ground") else aim
                )
            out_meta = outcomes.get(idx)
            if out_meta is not None:
                self._last_dispatch_outcomes.append(
                    {
                        "tick": int(tick),
                        "verb": verb,
                        "units": list(units),
                        "answer": told.answer,
                        "status": str(getattr(out_meta, "status", "")),
                        "reason": str(getattr(out_meta, "reason", "")),
                        "commands": int(getattr(out_meta, "commands", 0)),
                    }
                )
            self.note("order", tick, **line, answer=told.answer)
            if told.answer == "no_way":
                self.no_way[verb, tuple(aim)] = first
                self.council.forget(units)
                self.once(
                    "Takt %d: Das Spiel nimmt bei (%d,%d) kein Feld als Ziel an. Die Einheiten bleiben, wo sie sind."
                    % ((tick,) + tuple(aim))
                )
            elif told.answer == "refused":
                if what in hands.TO_A_TILE or what in ("attack_ground", "building"):
                    self.council.forget(units)
                if what in ("attack_ground", "building"):
                    reason_s = (
                        getattr(out_meta, "reason", "rejected")
                        if out_meta is not None
                        else "rejected"
                    )
                    self.once(
                        "Takt %d: Der Befehl auf Ziel %s wurde verworfen (%s)."
                        % (tick, aim, reason_s)
                    )
                else:
                    self.once(
                        "Takt %d: Die Lord-Sperre des Befehlskanals hat den Angriff auf Einheit %s verworfen."
                        % (tick, aim)
                    )
            elif told.answer == "queued" and what in hands.TO_A_TILE:
                self.no_way.pop((verb, tuple(aim)), None)
                self.council.taken(units, told.spot)
            elif told.answer == "queued" and what in hands.AT_UNITS:
                self.council.queued(aim, told.place)
        if any(told.answer == "not_stamped" for told in answers):
            self.halt(tick, "Ein Befehl an ihre Einheiten")

    def orchard(self, tick):
        """(may an apple farm be planted now, does it begin a new group) - the catalog's eco.seasoning, layout.py says
        how. The first farm of her newest group is the one she began it with; when she does not know it (she came
        into a match that was under way), her newest farm. Looked at once a game week and whenever the number of her
        farms has changed; without the list of buildings at this view nothing is held back.
        While all her farms are young or not in the ground yet, they are one group, and that group takes only half of the
        farms of her opening (room_in_first; read from the trees, so it holds after a saved match is loaded, too). The other
        half is her second group, and every group after it begins like that one: when the trees of the one before are ripe.
        Not taken over from the plans of the apple runs on the green map (data/research/stufe1_messung_20261129, farmzahl):
        there every farm after the second group came as soon as wood and gold were there. Tried on the stand-in castle of
        tests/test_opening.py on 29.12.2026 that gave 36 farms by tick 3000 instead of 14 (DD-Berichte/SAI/belege/
        2026-12-29_partie-woelfe/seasoning_probe_frei-nach-zweiter-gruppe.txt) - how many farms pay is her reckoning's
        business, and it has not been tried without this gate in a match."""
        if self.farms is None:
            return True, False
        ordered = self.ordered_at(growth.APPLE_FARM)
        if not self.farms and not ordered:
            return True, True
        first = self.group_first
        if first is not None and first not in self.farms + ordered:
            # neither ordered nor standing: the first farm of the group stood and is gone. Her newest farm speaks
            # for the group now - else this read as "ordered and not built yet" for good, and no farm was held back
            # any more (the second checker's P12)
            first = self.group_first = None
        if not self.farms:
            return self.room_in_first(
                tick, ordered
            ), False  # her first group: its trees are not in the ground yet
        if first in ordered:
            return (
                True,
                False,
            )  # the group she is planting right now: its trees are not in the ground yet
        key = (tick // economy.WEEK_TICKS, len(self.farms))
        if not self.season or self.season[0] != key:
            first = first or self.farms[-1]
            size = self.table[growth.APPLE_FARM]["b"]
            trees = self.hands.orchards(self.read_file)
            grown = layout.stage(first, size, trees)
            stages = {layout.stage(farm, size, trees) for farm in self.farms}
            planting, begins = layout.orchard_open(grown)
            self.season = (key, planting, begins, stages == {layout.YOUNG})
            said = "waits" if not planting else "begins" if begins else None
            if said and said != self.season_said:
                if not planting:
                    self.say(
                        "Takt %d: wartet mit neuen Apfelplantagen, bis die Bäume ihrer letzten Gruppe reif sind "
                        "(Stufe %d, reif ist Stufe %d)." % (tick, grown, layout.RIPE)
                    )
                else:
                    self.say(
                        "Takt %d: Die Bäume ihrer letzten Gruppe sind reif. Sie pflanzt die nächste Gruppe "
                        "Apfelplantagen." % tick
                    )
            self.season_said = said
        planting, begins, all_young = self.season[1:]
        return planting and (not all_young or self.room_in_first(tick, ordered)), begins

    def room_in_first(self, tick, ordered):
        """Whether her first group takes another farm: it takes only half of the farms of her opening (growth.FIRST_GROUP). The
        others are her second group, planted when the trees of the first turn ripe. So the two ten-farm plans of the apple runs
        on the green map of 29. and 30.11.2026 did it (data/research/stufe1_messung_20261129: the five nearest to the granary
        at once, the other five at tick 920 or 1036; the plans with 20 and 40 farms also began with five). Planted all at once
        they bear together and stand bare together, as her seven farms of tick 105 did in Daniel's match of 29.12.2026. What
        held her apples down there even more: one to five farmers worked those farms, for nearly everybody who came to her
        fire was raised (DD-Berichte/SAI/belege/2026-12-29_partie-woelfe, the checker's farmer.py) - this does not mend that."""
        if len(self.farms) + len(ordered) < growth.FIRST_GROUP:
            return True
        if not self.farms_owed:
            self.farms_owed = True
            self.say(
                "Takt %d: pflanzt die übrigen Apfelplantagen ihrer Eröffnung, sobald die Bäume der ersten %d reif werden - "
                "dann trägt immer eine der beiden Gruppen." % (tick, growth.FIRST_GROUP)
            )
        return False

    def site(self, code):
        """The tile the search for a building's place starts from (ai/brain/layout.py and ground.py say why): a
        woodcutter's hut at the nearest tree that can be felled now and has room for another hut, an apple farm at her
        granary, the granary where the farms around it bring most, a quarry and an iron mine at the stone and the ore
        nearest to her stockpile, an ox tether at a stone pile that wants one, a field, a mill, a workshop and the
        armoury at her stockpile (that is where their wares lie), a further block of her stockpile towards what is
        carried into it, an inn between her stockpile and her keep, a hovel and the market in her living quarter,
        everything else at her keep."""
        if code == economy.WELL and self.well_at is not None:
            return self.well_at
        if code == growth.HUT:
            self.read_trees()
            return self.tree_with_room() or self.home
        stores = self.stores + self.ordered_at(growth.GRANARY)
        if code == growth.APPLE_FARM and stores:
            return hands.nearest(stores, self.home)
        if code == growth.GRANARY and self.fields is not None:
            # with no fertile ground of her own it stands at her keep
            return self.granary_at or self.home
        if code == growth.GRANARY and growth.APPLE_FARM not in self.no_place:
            farm, test = self.table[growth.APPLE_FARM], self.allowed(growth.APPLE_FARM)
            try:
                return self.hands.place(farm, self.home, (), self.reach, test) or self.home
            except hands.NoAnswer:
                return (
                    self.home
                )  # no answer about the farms: the granary is not kept waiting for it
        if code == works.QUARRY and self.deposits["stone"]:
            return hands.nearest(self.deposits["stone"], self.depot())
        if code == works.IRON_MINE and self.deposits["iron"]:
            return hands.nearest(self.deposits["iron"], self.depot())
        if code == works.OX_TETHER and self.quarries:
            wanting = self.piles_without_ox()
            return wanting[0] if wanting else self.quarries[-1]
        if code in AT_THE_STOCKPILE and (self.piles or self.depot_at):
            return self.depot()
        if code == economy.INN and self.yard is not None:
            return ground.beside_the_yard(self.depot_at, self.home, self.table[code]["b"])
        if code == STOCKPILE:
            return self.pile_site()
        if code in QUARTER:
            return self.living_quarter()
        return self.home

    def read_trees(self):
        """The list of all trees as it is now, once at a view."""
        if not self.trees_read:
            self.trees, self.trees_read = self.hands.tree_list(self.read_file), True

    def living_quarter(self):
        """The tile her hovels and her market are looked for around: where nothing else needs the ground (divide), else on
        the side of her keep away from her stockpile (layout.quarter), and there her inns too. Found once for a match, at
        her first view with her stockpile in the list: a view without the list must not send a house to her keep."""
        if self.quarter_at is None and self.piles:
            self.quarter_at = layout.quarter(self.home, hands.nearest(self.piles, self.home))
        return self.quarter_at or self.home

    def woods(self):
        """The wood around her castle with every hut of hers in it, those on order too (ai/brain/forest.py), as far ahead as the
        gold she turns into wood has to be back. Reckoned once as long as her trees, her huts and her stockpile are the same."""
        if self.hands is None or not hasattr(self.hands, "logs"):
            return None
        logs = self.hands.logs
        huts = tuple(self.huts + self.ordered_at(growth.HUT))
        stores = tuple(self.piles if self.piles and self.move is None else [self.depot()])
        now = (huts, stores)
        if self.woods_seen is None or self.woods_seen[0] is not logs or self.woods_seen[1] != now:
            ticks = economy.PAYBACK_MONTHS * economy.MONTH_TICKS
            eco_rules = self._eco_rules()
            wood = (
                forest.Forest(logs, stores, layout.hut_doors(huts), ticks, rules=eco_rules)
                if eco_rules is not None
                else forest.Forest(logs, stores, layout.hut_doors(huts), ticks)
            )
            self.woods_seen, self.best_trees = (logs, now, wood), None
        return self.woods_seen[2]

    def hut_trees(self):
        """[(wood, tree)]: the trees worth a woodcutter's hut, the best one first, with the wood such a hut brings within
        economy.PAYBACK_MONTHS. The huts and the granary she has ordered count like the ones that stand; trees no place is
        left at are passed over."""
        woods = self.woods()
        if woods is None:
            return []
        # with the places of her farms kept free (divide) a hut may stand near her granary
        stores = self.stores + self.ordered_at(growth.GRANARY) if self.fields is None else []
        now = (list(stores), set(self.full_trees))
        if self.best_trees is None or self.best_trees[0] != now:
            trees = layout.for_huts(list(self.hands.logs), self.home, stores, self.reach)
            trees = [tree for tree in trees if tree not in self.full_trees]
            costs = self.cost[growth.HUT]  # a hut that does not bring its own wood back is none
            found = woods.best(trees, SEARCHES)
            self.best_trees = (now, [pair for pair in found if pair[0] > costs])
        return self.best_trees[1]

    def tree_with_room(self):
        """The tree her next woodcutter's hut goes to; None when no tree in her reach is worth one."""
        found = self.hut_trees()
        if found:
            return found[0][1]
        if (self.hands is None or not hasattr(self.hands, "logs")) and self.trees and self.home:
            return self.trees[0]
        return None

    def hut_place(self):
        """(place, tree) for her next woodcutter's hut, None when the best tree has no place left (then she passes it over).
        Around each of the best trees the game is asked for every place; of those whose entrance lies nearest to the tree -
        beside it where that is free - she takes the one that brings most wood, and looks at the next tree as long as that
        one could bring more."""
        hut, fits, woods, best = (
            self.table[growth.HUT],
            self.allowed(growth.HUT),
            self.woods(),
            None,
        )
        trees = self.hut_trees()
        for wood, tree in trees[:SEARCHES]:
            if best is not None and best[0] >= wood:
                break
            corner = tuple(tree[axis] - layout.HUT_DOOR[axis] for axis in (0, 1))
            rings = {}
            for place in self.hands.every_place(hut, corner, layout.AT_A_TREE, self.known_places):
                if place not in self.bad and (fits is None or fits(place)):
                    door = layout.hut_doors([place])[0]
                    rings.setdefault(forest.walk(door, tree), []).append((door, place))
            if not rings:
                self.full_trees.add(tree)
                continue
            for door, place in rings[min(rings)]:
                brings = woods.brings(door)
                if best is None or brings > best[0]:
                    best = brings, place, tree
        return best and best[1:]

    def look_ahead(self, tick):
        """Where her next apple farm, iron mine and quarry would stand, and how far their wares would be carried from there:
        that says what the next one brings (by_its_way). Asked anew when one more of the kind stands or is on order, and
        every game month - also where the game has no place: asked about all of her ground it stands still for a moment. Not
        before her opening has stood once: until then growth.opening says what comes."""
        if not self.settled:
            return
        for ware, code in SOURCES.items():
            stand = len((self.corners or {}).get(self.types[code], ())) + len(self.ordered_at(code))
            key = (tick // economy.MONTH_TICKS, stand)
            if code in self.no_place or not self.has_site(code):
                self.next_way.pop(ware, None)
            elif self.next_way.get(ware, (None,))[0] != key:
                stores = self.stores if ware == works.FRUIT else self.piles
                try:
                    place, _around = self.nearest_place(tick, code)
                except hands.NoAnswer:
                    continue
                way = None
                if place is None:
                    # nobody asks for it again this month (place_for): the game looks at all of her ground for that
                    self.no_place.add(code)
                    self.full.add(code)
                elif stores:
                    way = min(hands.distance(place, store) for store in stores)
                self.next_way[ware] = key, way

    def way_of_next(self, ware):
        """The way from the place of this chain's next workplace to its store, None when it is not known (look_ahead)."""
        return self.next_way.get(ware, (None, None))[1]

    def by_its_way(self, ware):
        """The gold a month a worker of this chain's next workplace brings: the pieces her people were measured to bring over
        that way (ai/brain/ground.py, forest.py) on the mean of the months in which gold has to be back - nothing until its
        first load is in, and at the end the last one is still on its way -, at the market's price, shared among the people
        it takes, and as far as what came in so far bears it out (delivered). None for a chain whose next place is not known."""
        price, months = (self.prices or {}).get(ware), economy.PAYBACK_MONTHS
        if price is None or not self.settled:
            return None
        if ware == works.WOOD:
            if not self.hands.logs or not (self.piles or self.depot_at):
                return None
            found = self.hut_trees()
            # the forest counts the share of a round that is done: that wood is not in her store
            wood = found[0][0] - forest.WOOD_A_ROUND / 2 if found else 0.0
            pieces, people = max(0.0, wood) / months, 1
        elif self.way_of_next(ware) is None:
            return None
        else:
            way = self.way_of_next(ware)
            if ware == works.FRUIT:
                begins, load = ground.apples_begin(way), ground.APPLE_LOAD
                pieces = ground.from_the_start(ground.apples(way), begins, months, load)
                people = works.WORKS[works.APPLE_FARM]["crew"]
            elif ware == works.IRON:
                begins, load = ground.iron_begins(way), ground.IRON_LOAD
                pieces = ground.from_the_start(ground.iron(way), begins, months, load)
                people = works.WORKS[works.IRON_MINE]["crew"]
            else:
                begins, load = ground.stone_begins(way), ground.OX_LOAD
                pieces = ground.from_the_start(ground.STONE_A_MONTH, begins, months, load)
                people = works.WORKS[works.QUARRY]["crew"] + ground.oxen_for(way)
        return pieces * price / people * self.delivered(ware)

    def expected(self, tick, have, workers):
        """ware -> the pieces the farms, mines and quarries of hers that stand and have their people should bring in the game
        month that begins: what comes in beside that says how much of the reckoning she believes (delivered). Her wood is
        reckoned when the month is over (wood_due)."""

        def manned(code):
            return self.manned(code, have, workers)

        def ways(code, stores, begins):
            """The way from each of them to its store - of those that bring something by now."""
            for (kind, at), began in self.work_since.items():
                if kind == code and stores:
                    way = min(hands.distance(at, store) for store in stores)
                    if tick - began >= begins(way):
                        yield way

        farms = ways(works.APPLE_FARM, self.stores, ground.apples_begin)
        mines = ways(works.IRON_MINE, self.piles, ground.iron_begins)
        quarries = ways(works.QUARRY, self.piles, ground.stone_begins)
        return {
            works.FRUIT: sum(map(ground.apples, farms)) * manned(works.APPLE_FARM),
            works.IRON: sum(map(ground.iron, mines)) * manned(works.IRON_MINE),
            works.STONE: ground.STONE_A_MONTH * len(list(quarries)) * manned(works.QUARRY),
        }

    @staticmethod
    def manned(code, have, workers):
        """The share of the people her workplaces of this kind take who are there."""
        wanted = have.get(code, 0) * works.WORKS[code]["crew"]
        return min(1.0, works.at_work(code, workers) / wanted) if wanted else 0.0

    def wood_due(self, tick, have, workers):
        """The wood whose loads should have come in since the last month's end (forest.Season); None while she knows no tree."""
        if not self.hands.logs:
            return None
        huts = {
            layout.hut_doors([at])[0]: since
            for (code, at), since in self.work_since.items()
            if code == growth.HUT
        }
        stores = self.piles or ([self.depot_at] if self.depot_at else [])
        came = self.cutting.until(tick, self.hands.logs, stores, huts)
        return came * self.manned(growth.HUT, have, workers)

    def next_hut(self, picture):
        """The gold a month one more woodcutter brings her: at what the market takes for wood as far as she is short of it."""
        gold = self.value(works.WOOD) or 0.0
        return self.dear(picture, {works.WOOD: gold}).get(works.WOOD, gold)

    def moves_on(self, brings, other):
        """Whether a woodcutter who brings her this much gold a month is to work at the `other` workplace instead (its gold a month,
        its wood): it brings so much more that the new building and another hut in place of his would be paid within
        economy.PAYBACK_MONTHS. So she does not tear down today what she builds again tomorrow."""
        if other is None:
            return False
        gold, wood = other
        price = (wood + self.cost[growth.HUT]) * self.wood_price()
        return (gold - brings) * economy.PAYBACK_MONTHS > price

    def hut_losses(self):
        """What each hut of hers adds to the wood they bring together within economy.PAYBACK_MONTHS, in the order of her huts
        (forest.loses). Reckoned once for the same wood: of eighty huts it takes half a second."""
        woods = self.woods()
        if self.lost[0] is not woods:
            self.lost = woods, [woods.loses(number) for number in range(len(self.huts))]
        return self.lost[1]

    def empty_huts(self, view, picture, seen):
        """Tears down the hut she loses least by, when its man brings enough more at the best workplace she could give him instead
        (moves_on). One hut at a time: the next one is weighed anew, against the workplace that is the best one then, once the man of
        this one has come to her fire. Nobody goes while others sit idle there. In a recorded match (issue #411) 77 woodcutters
        brought 39 pieces in a month."""
        tick = view["tick"]
        month = tick // economy.MONTH_TICKS
        if self.stopped or self.opening or not self.huts or not self.elsewhere:
            return
        if not self.hands.logs or not self.hut_numbers:
            return
        s = economy.counted(picture, view, self.slot, self.types)
        if growth.free(s) > 0:
            self.thinned = None
            return
        # a castle that small is measured by her opening (growth.opening): it would order the same huts again
        if self.thinned == month or s["population"] <= growth.OPENING_PEOPLE:
            return
        if self.wood_budget(picture) < self.elsewhere[1]:
            return
        months, coming, share = (
            economy.PAYBACK_MONTHS,
            self.wood_coming(),
            self.delivered(works.WOOD),
        )
        choices = []
        for at, lost in zip(self.huts, self.hut_losses(), strict=True):
            if at in self.hut_numbers and not self.foe_near(view, picture, seen, at):
                wood = lost * share
                choices.append((self.wood_gold(wood, coming - wood) / months, at))
        if not choices:
            return
        brings, at = min(choices)
        if not self.moves_on(brings, self.elsewhere):
            return
        try:
            if not self.hands.tear_down(self.hut_numbers[at]):
                return
        except hands.NotStamped:
            self.halt(tick, "Der Abriss einer Holzfällerhütte")
            return
        self.thinned = month
        self.huts_gone([at])
        self.note("event", tick, name="huts_given_up", huts=[list(at)])
        self.say(
            "Takt %d: reißt eine Holzfällerhütte ab, die ihr noch %d Gold im Monat bringt. Zweck: An einem anderen "
            "Arbeitsplatz bringt ihr Mann %d." % (tick, round(brings), round(self.elsewhere[0]))
        )

    def has_site(self, code):
        """Whether the map has what this workplace needs: a tree with room, stone, iron ore, a quarry of hers."""
        if code == growth.HUT:
            return self.tree_with_room() is not None
        if code == works.QUARRY:
            return bool(self.deposits["stone"])
        if code == works.IRON_MINE:
            return bool(self.deposits["iron"])
        if code == works.OX_TETHER:
            # it goes to the stone pile of a quarry (site): not before the eye shows that one
            return bool(self.quarries) and not self.ordered_at(works.QUARRY)
        return True

    def piles_without_ox(self):
        """The stone piles of her quarries that want a tether (layout.untethered): the ones she has ordered count. As many a
        pile as the way to her stockpile takes (ground.oxen_for), where she knows it."""
        stone_piles = getattr(self, "stone_piles", ())
        tethers = self.tethers + self.ordered_at(works.OX_TETHER)
        most, way = works.OXEN_PER_QUARRY, self.way_of_next(works.STONE)
        if way is not None:
            most = min(most, ground.oxen_for(way))
        return layout.untethered(stone_piles, tethers, ground.OX_LOAD, most)

    def with_oxen(self, have):
        """Her buildings as her stone chain is to count them (works.stage): with every tether her quarries take while
        no stone pile wants one - the chain goes on with its next quarry - and with one too few while two loads wait
        on a pile that wants one, though she has as many as her quarries take; no more than one a quarry beyond that."""
        quarries = have.get(works.QUARRY, 0)
        stone_piles = getattr(self, "stone_piles", ())
        if not len(stone_piles) >= quarries > 0:
            return have
        wanting, enough = self.piles_without_ox(), works.OXEN_PER_QUARRY * quarries
        if not wanting:
            return dict(have, **{works.OX_TETHER: enough})
        lying = dict(stone_piles)
        waits = any(lying[tile] >= 2 * ground.OX_LOAD for tile in wanting)
        if waits and enough <= have.get(works.OX_TETHER, 0) < enough + quarries:
            return dict(have, **{works.OX_TETHER: enough - 1})
        return have

    def passed_over(self):
        """The buildings she passes over now: the map has no place for them, or no tree has room for a hut."""
        return self.no_place if self.has_site(growth.HUT) else self.no_place | {growth.HUT}

    def ordered_at(self, code):
        """Where the buildings of this kind will stand that she has ordered and the list of this view does not show
        yet - without a list, all of them the eye has not confirmed."""
        listed = (self.corners or {}).get(self.types[code], ())
        return [o["place"] for o in self.orders if o["code"] == code and o["place"] not in listed]

    def choice(self, picture, s, without=(), own=None):
        """(code name, ware, why) of the workplace her reckoning names for a free peasant (ai/brain/works.py), or None.
        A chain is offered when the map has the place its next workplace needs and she can pay what that costs
        beside wood: the gold beyond her reserve and beyond what her open needs for fighters take, and the stone.
        She is hungry while her farms bring less than her people eat (hungry).
        `without`: chains she does not add to now (her apple farms while their trees ripen). `own`: her own wood,
        when `picture` counts in the wood her gold can buy."""
        if self.prices is None:
            return None
        self.look_ahead(picture["tick"])
        have, goods = self.with_oxen(s["have"]), picture["goods"]
        eco_rules = self._eco_rules()
        non_vanilla = self._is_non_vanilla()
        chains = self.active_chains()
        works_tbl = self.active_works()
        store_tbl = works.STORE_ALL if non_vanilla else works.STORE
        total_food_farms = sum(
            have.get(c, 0)
            for c in (
                growth.APPLE_FARM,
                works.DAIRY_FARM,
                works.HUNTER,
                works.WHEAT_FARM,
                works.BAKERY,
            )
        )
        has_food_farm = total_food_farms > 0
        pop_now = int(picture.get("population", s.get("population", 0)) or 0)
        food_survival_cap = max(4, min(14, pop_now // 8 + 2))
        food_hungry_cap = max(8, pop_now // 5 + 4)
        hungry_now = self.hungry(picture) and (
            not non_vanilla or total_food_farms < food_hungry_cap
        )
        offers, trying, bare, clear = {}, [], {}, {}
        for ware, stages in chains.items():
            if self.value(ware) is None and any(have.get(code) for code in stages):
                trying.append(ware)  # begun, and no number yet
            if ware in without or (not non_vanilla and ware in works.BOUGHT):
                continue
            if ware not in self.prices:
                continue
            dist = self._estimate_chain_distance(ware) if non_vanilla else None
            code = works.stage(
                ware,
                have,
                goods,
                self.piled,
                rules=eco_rules,
                dist=dist,
            )
            if code not in self.price:
                continue
            if non_vanilla and code == works.HUNTER and have.get(works.HUNTER, 0) >= 4:
                continue
            price = self.price[code]
            if code in self.no_place or not self.has_site(code):
                continue
            food_survival = (
                non_vanilla
                and ware in works.FOOD
                and total_food_farms < food_survival_cap
                and (hungry_now or not has_food_farm)
            )
            if price["gold"] and not food_survival and not self.comes_back(code, ware):
                continue
            if food_survival and price["gold"]:
                floor = 0 if (not has_food_farm or picture["food"] <= 10) else army.GOLD_RESERVE
                if picture["gold"] - floor < price["gold"]:
                    continue
            elif not self.affords(code, ware, picture):
                continue
            if non_vanilla:
                if not self.can_cover_materials(picture, price):
                    continue
            else:
                if price["stone"] > picture["stone"] or price["iron"] or price["pitch"]:
                    continue
            # a carrier is asked for only while a workplace it serves has too few: every one of them is wanted
            new = not have.get(code) or "serves" in works_tbl[code]
            store, shop = store_tbl.get(code), code
            if store and not have.get(store):  # the store its ware lies in comes first
                if store in self.no_place or store not in self.price:
                    continue
                code, new = store, True
            if ware in WORKSHOPS.values():
                if not self.affords(shop, ware, picture, self.growth_gold(picture)):
                    continue
                # a workshop and its armoury stand on the ground laid out for them (lay_out), or not at all
                place, best = self.shop_place(code, ware)
                if self.next_shop(ware) is None or place is None and best is None:
                    continue
                if best is not None:
                    bare[ware], clear[ware] = place, best
            offers[ware] = {"code": code, "wood": self.price[code]["wood"], "new": new}
        worths = {ware: self.value(ware) for ware in chains}
        # the price of a workshop is gold and has to come back: what is left of its worth beside that counts against
        # the others
        share = {
            ware: self.price_of(code) / DURABLE_MONTHS
            for code, ware in WORKSHOPS.items()
            if code in self.price
        }
        for ware in share:
            if worths[ware] is not None and ware in offers:
                worths[ware] -= share[ware]
        self.elsewhere = max(
            (
                (worths[ware], offer["wood"])
                for ware, offer in offers.items()
                if ware != works.WOOD and worths[ware] is not None
            ),
            default=None,
        )
        hungry = self.hungry(picture)
        # one new chain a game month: its first workplace takes a peasant and wood that bring nothing yet
        trial = self.trial_month != picture["tick"] // economy.MONTH_TICKS
        dear = self.dear(picture, worths)
        soon = works.feeds_soon(offers, have)
        while True:
            chosen = works.choose(
                offers, worths, picture["wood"], hungry, trying, own, dear, trial, soon, self.prices
            )
            if chosen is None or chosen[1] not in clear:
                return chosen
            # huts of hers stand on the best place: they go now (clear_ground), and meanwhile the best bare one has to
            # hold its own beside the other chains
            ware = chosen[1]
            self.to_clear = clear.pop(ware)
            if bare[ware] is None:
                del offers[ware]
            else:
                worths[ware] = self.shop_gold(ware, bare[ware]) - share[ware]

    def comes_back(self, code, ware, *, way=None):
        """Whether the price of a workplace that costs gold comes back: what its crew brings in DURABLE_MONTHS by
        her books (using distance-aware candidate tile `way` when available) is at least its gold and its wood at
        what the market takes for wood. True for a chain she has no number for - its first workplace is a trial."""
        value = self._distance_aware_value(ware, way=way)
        if value is None:
            return True
        return value * works.ALL_WORKS[code]["crew"] * DURABLE_MONTHS >= self.price_of(code)

    @staticmethod
    def _material_stock(picture, key, ware):
        """Available stock of `(key, ware)` checking integer `ResourceType`, string key in `goods`, and top-level `picture`."""
        goods = picture.get("goods") or {}
        if ware in goods:
            return goods[ware]
        if key in goods:
            return goods[key]
        return picture.get(key, 0)

    @staticmethod
    def _deduct_materials(picture, *, wood=0, stone=0, iron=0, pitch=0, gold=0):
        """Deduct spent resources in place from both top-level `picture` keys and `picture['goods']`."""
        parts = (
            ("wood", works.WOOD, wood),
            ("stone", works.STONE, stone),
            ("iron", works.IRON, iron),
            ("pitch", works.PITCH, pitch),
            ("gold", corpus.schema.RT_GOLD, gold),
        )
        spent_any = False
        for key, _ware, spent in parts:
            if spent <= 0:
                continue
            spent_any = True
            if key in picture:
                picture[key] = max(0, picture[key] - spent)
        if not spent_any:
            return
        raw_goods = picture.get("goods")
        if raw_goods is not None or iron > 0 or pitch > 0:
            goods = dict(raw_goods or {})
            for key, ware, spent in parts:
                if spent <= 0:
                    continue
                if ware in goods:
                    goods[ware] = max(0, goods[ware] - spent)
                if key in goods:
                    goods[key] = max(0, goods[key] - spent)
                if ware not in goods and key not in goods:
                    if key in picture:
                        goods[ware] = picture[key]
                    elif key in ("iron", "pitch"):
                        goods[ware] = 0
            picture["goods"] = goods

    def missing_materials(self, picture, code):
        """Return `[(ware, short_qty)]` for stone, iron, and pitch required by `code` beyond current stock."""
        price = self.price.get(code) or {}
        short = []
        for key, ware in (("stone", works.STONE), ("iron", works.IRON), ("pitch", works.PITCH)):
            need = price.get(key, 0)
            if need <= 0:
                continue
            have_qty = self._material_stock(picture, key, ware)
            if need > have_qty:
                short.append((ware, need - have_qty))
        return short

    def can_cover_materials(self, picture, price):
        """True when stone, iron, and pitch requirements of `price` are covered by stock or buyable with spare gold."""
        stone_need = price.get("stone", 0)
        iron_need = price.get("iron", 0)
        pitch_need = price.get("pitch", 0)
        if not stone_need and not iron_need and not pitch_need:
            return True
        short_stone = max(0, stone_need - self._material_stock(picture, "stone", works.STONE))
        short_iron = max(0, iron_need - self._material_stock(picture, "iron", works.IRON))
        short_pitch = max(0, pitch_need - self._material_stock(picture, "pitch", works.PITCH))
        if not short_stone and not short_iron and not short_pitch:
            return True
        if not picture.get("buildings", {}).get(economy.MARKET_TYPE):
            return False
        buying = self.buying or {}
        shut = getattr(self, "shut", None) or {}
        month = picture.get("tick", 0) // economy.MONTH_TICKS
        buy_cost = 0.0
        for ware, short in (
            (works.STONE, short_stone),
            (works.IRON, short_iron),
            (works.PITCH, short_pitch),
        ):
            if not short:
                continue
            unit_price = buying.get(ware)
            if not unit_price or shut.get(ware) == month:
                return False
            lots = -(-short // economy.LOT)
            buy_cost += lots * economy.LOT * unit_price
        return buy_cost + price.get("gold", 0) <= self.gold_to_spare(picture)

    def buy_materials(self, view, picture, code):
        """Buy missing stone, iron, or pitch required to place `code` and wait for confirmation."""
        short = self.missing_materials(picture, code)
        if not short:
            return False
        tick = view["tick"]
        goods = picture.get("goods") or {}
        self.arrived(tick, goods)
        if any(ware in self.awaited for ware, _lack in short):
            return True
        empties = self.move is not None and self.move["empties"]
        if empties or not picture.get("buildings", {}).get(economy.MARKET_TYPE) or not self.buying:
            return None
        price = self.price.get(code) or {}
        if not self.can_cover_materials(picture, price):
            return None
        month = tick // economy.MONTH_TICKS
        key_for_ware = {works.STONE: "stone", works.IRON: "iron", works.PITCH: "pitch"}
        purchased_any = False
        for ware, lack in short:
            unit_price = self.buying.get(ware)
            if not unit_price or self.shut.get(ware) == month:
                return True if purchased_any else None
            if self.slots is not None and not layout.room_for(self.slots, ware, economy.LOT):
                self.no_room = True
                return True if purchased_any else None
            lots = -(-lack // economy.LOT)
            stock_now = self._material_stock(picture, key_for_ware[ware], ware)
            because = {"stock": stock_now, "short": lack, "gold": picture["gold"], "wanted": code}
            order = {"verb": "buy", "ware": ware, "because": because, "purpose": "income"}
            try:
                bought = self.hands.buy(ware, lots)
            except hands.NotStamped:
                self.note("order", tick, answer="not_stamped", number=0, **order)
                self.halt(tick, "Ein Kauf am Markt")
                return True
            pieces = bought * economy.LOT
            self.note(
                "order", tick, answer="queued" if bought else "refused", number=pieces, **order
            )
            if not bought:
                self.shut[ware] = month
                return True if purchased_any else None
            purchased_any = True
            self.awaited[ware] = (stock_now, self.given(tick), pieces)
            self.bought[ware] = self.bought.get(ware, 0) + pieces
            self.pays(tick, pieces * unit_price)
            self._deduct_materials(picture, gold=pieces * unit_price)
            if ware in WARES:
                self.say(
                    "Takt %d: kauft %d %s am Markt (%g Gold das Stück) für %s."
                    % (tick, pieces, WARES[ware][0], unit_price, self.name(code))
                )
        return True if purchased_any else None

    def wood_price(self):
        """What a piece of wood costs her at the market."""
        return (self.buying or {}).get(works.WOOD) or self.prices.get(works.WOOD, 0)

    def price_of(self, code):
        """What a building costs in gold, its wood/stone/iron/pitch at what the market takes for them."""
        price = self.price[code]
        buying = self.buying or {}
        prices = self.prices or {}
        total = price["gold"] + price["wood"] * self.wood_price()
        for key, ware in (("stone", works.STONE), ("iron", works.IRON), ("pitch", works.PITCH)):
            qty = price.get(key, 0)
            if qty:
                unit = buying.get(ware) or prices.get(ware, 0)
                total += qty * unit
        return total

    def growth_gold(self, picture):
        """The gold a workshop leaves alone: what the people cost who come to her within a game month - a place in a house and a
        workplace for each. Nobody comes to a full fire: then a workshop is just what they wait for. Until 27.12.2026 she kept
        1500 gold beside it and as much for each up to 120 people: in probe 32 of that day place 3 stood still at 120 people from
        tick 13000 to 20000, with 24 of them at her fire and up to 1345 gold (belege/2026-12-25_eroeffnung/probe)."""
        fire = int((picture.get("means") or {}).get("fire", 0))
        return PER_HEAD * max(0, min(COMERS, FIRE - fire))

    def crossbows_pay(self):
        """Whether her fletchers are to make crossbows: her selection allows it, the game has not refused the command in
        this match, and a round with crossbows leaves more gold than one with bows. The one rule for what she orders
        (tools) and for what she reckons with (made_of)."""
        if not self.retool or self.retool_off or not self.prices:
            return False
        return self.round_gold(works.CROSSBOWS) > self.round_gold(works.BOWS)

    def round_gold(self, ware):
        """The gold a round with this ware leaves, its wood at what the market takes for it (works.a_round)."""
        return works.a_round(ware, self.prices.get(ware, 0), self.wood_price())

    def made_of(self, ware):
        """What the workshops of this chain make: her fletchers crossbows where that pays (crossbows_pay)."""
        return works.CROSSBOWS if ware == works.BOWS and self.crossbows_pay() else ware

    def shop_gold(self, ware, place):
        """The gold a month the worker of a workshop at this place of her plan brings (works.by_place), as far as what
        came in so far bears it out (delivered)."""
        made = self.made_of(ware)
        wood = self.wood_price() if self.wood_cost is None else self.wood_cost
        ways = self.shop_plan.ways[place]
        gold = works.by_place(made, ways, self.prices.get(made, 0), wood, economy.MONTH_TICKS)
        year = economy.PAYBACK_MONTHS * economy.MONTH_TICKS
        return gold * works.from_the_start(made, ways, year) * self.delivered(ware)

    def delivered(self, ware):
        """The share of the pieces she reckoned of this chain that did come in - at most 1, and 1 until it should have brought
        TOLD_BY pieces: an enemy who kills its men, or a way her map does not know, shows here. She looks back as far as her
        reckoning looks ahead: wares come in loads, and over three months a load early or late already made two of the wood
        that came look like one (belege/2026-12-30_wirtschaft, holz_glaube.txt and glaube_wie_weit_zurueck.txt)."""
        months = self.shop_months.get(ware, ())[-economy.PAYBACK_MONTHS :]
        reckoned = sum(pieces for _came, pieces in months)
        if reckoned < TOLD_BY:
            return 1
        return min(1, sum(came for came, _pieces in months) / reckoned)

    def shop_pieces(self, code, since):
        """The pieces her workshops of this type should bring in a game month: the ones that had finished their first
        round by the tick `since`."""
        made, pieces = self.made_of(WORKSHOPS[code]), 0.0
        for at in (self.corners or {}).get(self.types[code], ()):
            if at not in self.shop_ways:
                continue
            ticks = works.round_ticks(made, self.shop_ways[at])
            if self.shop_since.get(at, since) + ticks <= since:
                pieces += works.A_ROUND * economy.MONTH_TICKS / ticks
        return pieces

    def shops_ordered(self):
        """Where the workshops she has ordered will stand."""
        return [at for code in WORKSHOPS for at in self.ordered_at(code)]

    def next_shop(self, ware, bare=False):
        """The place of her plan her next workshop of this chain goes to: the one it brings most at - `bare`: of those
        no hut of hers stands on. None when none is left, or when as many stand as she wants (shops.WANTED)."""
        if self.shop_plan is None or not self.prices:
            return None
        taken = self.shop_sites | set(self.shops_ordered()) | self.shop_refused
        stand = sum(len((self.corners or {}).get(self.types[code], ())) for code in WORKSHOPS)
        if stand + len(self.shops_ordered()) >= shops.WANTED:
            return None
        free = [place for place in self.shop_plan.ways if place not in taken]
        if bare:
            free = [place for place in free if not self.in_the_way(place)]
        return max(free, key=lambda place: (self.shop_gold(ware, place), place), default=None)

    def shop_place(self, code, ware):
        """(the place a building of her blocks goes to now, the better one her huts have to clear first) - each of them
        None when there is none. The armoury has one place; a workshop of this chain goes to the best one that is bare
        while a better one is cleared for the next."""
        if self.shop_plan is None:
            return None, None
        if code == works.ARMOURY:
            best = bare = self.shop_plan.store
            if best in self.shop_refused:
                return None, None
            bare = None if self.in_the_way(best) else best
        else:
            best, bare = self.next_shop(ware), self.next_shop(ware, bare=True)
        return bare, None if best == bare else best

    def in_the_way(self, place):
        """Her huts on this place: [(corner, number)]."""
        side = self.table[growth.HUT]["b"]
        return [
            (at, number)
            for at, number in sorted(self.hut_numbers.items())
            if not layout.clear_of_sites(place, shops.SIDE, [(at, side)])
        ]

    def lay_out(self, view, picture):
        """Where her workshops go (ai/brain/shops.py): once her opening stands, and anew every game month until all of
        them do - the trees around her stockpile fall, and then a nearer place comes free; a block with something on it
        stays. Two questions about the ground around her stockpile: which tiles the game would build on, and which can
        be walked on. The ground under her huts counts as free: they go when a workshop needs their place
        (clear_ground). Until then her workshops stood wherever a place was free (seen by Daniel, 25.12.2026)."""
        tick, month = view["tick"], view["tick"] // economy.MONTH_TICKS
        since = self.shop_since
        self.shop_since = {at: since.get(at, tick) for at in self.shop_sites}
        built = picture["buildings"]
        ready = built.get(economy.MARKET_TYPE) and built.get(economy.POST_TYPE) and not self.opening
        if not (ready and self.piles and self.wood_at and self.prices and self.deposits):
            return
        if self.shop_month == month:
            return
        stand = [at for code in WORKSHOPS for at in self.corners.get(self.types[code], ())]
        wanted = shops.WANTED - len(stand)
        if wanted <= 0:
            return
        self.shop_month = month
        middle = tuple(sum(at[k] for at in self.piles) // len(self.piles) + 1 for k in (0, 1))
        reach = shops.FAR + shops.BLOCK + ground.STOCKPILE_SIDE
        maker = self.table[works.POLETURNER]
        try:
            low, signs = self.hands.free_ground(self.read_file, maker, 1, middle, reach)
            corner, areas = self.hands.areas(self.read_file, middle, reach)
            self.pile_next = self.next_pile()
        except hands.NoAnswer:
            self.note("event", tick, name="workshops_unknown")
            return
        side = self.table[growth.HUT]["b"]
        huts = {at: shops.tiles(at, side) for at in self.hut_numbers}
        under = {tile for covered in huts.values() for tile in covered}
        room = {
            (low[0] + i, low[1] + j)
            for j, row in enumerate(signs)
            for i, c in enumerate(row)
            if c == "+"
        }
        area = {
            (corner[0] + i, corner[1] + j): n
            for j, row in enumerate(areas)
            for i, n in enumerate(row)
        }
        hers = {area.get(tile) for tile in self.wood_at} - {0, None}
        walked = {tile for tile, n in area.items() if n in hers}
        # the next block of her stockpile needs its place beside this one. On 26.12.2026 her workshops took them all
        # (probe 10, place 2): the four parts she had were full, and of the iron of her five mines, 24 pieces in 5000
        # ticks before, 9 came in, then 4, then none (was_kam_herein.txt)
        kept = [(self.pile_next, ground.STOCKPILE_SIDE)] if self.pile_next else []
        sites = [(order["place"], self.table[order["code"]]["b"]) for order in self.orders]
        sites += kept + [(at, self.table[growth.APPLE_FARM]["b"]) for at in self.fields or ()]
        granary = self.stores[0] if self.stores else None
        wide = self.table[growth.GRANARY]["b"]
        off = range(-ORE_FREE, ORE_FREE + 1)
        ore = {
            (x + i, y + j) for at in self.deposits.values() for x, y in at for i in off for j in off
        }
        open_ground = room | under

        def fits(place):
            covered = shops.tiles(place, shops.SIDE)
            return (
                covered <= open_ground
                and covered.isdisjoint(ore)
                and layout.clear_of_sites(place, shops.SIDE, sites)
                and layout.clear_of_doors(place, shops.SIDE, self.far_doors)
                and not (granary and castle.reserved(place, shops.SIDE, granary, wide))
                and not self.mason.takes(place, shops.SIDE)
            )

        free = {place for place in open_ground if fits(place)}
        piles = [
            (at, ground.STOCKPILE_SIDE) for at in layout.blocks(self.piles) or self.piles
        ] + kept
        before = self.shop_plan
        in_use = self.shop_sites | {at for code in IN_BLOCKS for at in self.ordered_at(code)}
        begun = [
            block
            for block in (before.blocks if before else self.shop_told)
            if in_use.intersection(shops.cells(block))
        ]
        armouries = sorted(self.corners.get(self.types[works.ARMOURY], ()))
        store = next(iter(armouries + self.ordered_at(works.ARMOURY)), None)
        blocks = shops.laid(
            free,
            walked | under,
            self.wood_at,
            piles,
            begun,
            wanted + (store is None),
            self.passes(area),
        )
        gone = {tile for block in blocks for tile in shops.tiles(block, shops.BLOCK)}
        lanes = walked.union(*(covered for covered in huts.values() if covered & gone))
        plan = shops.Plan(blocks, free, lanes, self.wood_at, store)
        if not plan.ways:
            return
        self.shop_plan = plan
        self.shop_ways.update(plan.ways)
        if before and (before.blocks, before.store) == (plan.blocks, plan.store):
            return
        self.note(
            "event",
            tick,
            name="workshops_laid",
            blocks=[list(block) for block in plan.blocks],
            armoury=list(plan.store),
            places=len(plan.ways),
        )
        if before is None:
            self.say(
                "Takt %d: steckt um ihr Vorratslager %d Viererblöcke für Werkstätten ab, mit einer Gasse dazwischen: %d "
                "Plätze, die Waffenkammer bei (%d,%d). Zweck: kurze Wege - wer Waffen baut, läuft sonst die meiste Zeit."
                % ((tick, len(plan.blocks), len(plan.ways)) + plan.store)
            )

    def passes(self, area):
        """The tiles whose way to her stockpile stays open when her workshops go up: in front of her other buildings, and on
        the edge of the ground she looked at every fourth one - there the ways to everything farther off begin."""
        low, high = (tuple(end(at[k] for at in area) for k in (0, 1)) for end in (min, max))
        edge = {
            (x, y)
            for x, y in area
            if (x in (low[0], high[0]) and y % 4 == 0) or (y in (low[1], high[1]) and x % 4 == 0)
        }
        return edge | (self.other_doors or set())

    def huts_gone(self, taken):
        """Huts she has just torn down: this view's list still shows them, and nobody shall order that a second time."""
        self.huts = [at for at in self.huts if at not in taken]
        self.hut_numbers = {at: n for at, n in self.hut_numbers.items() if at not in taken}

    def clear_ground(self, view, picture, seen):
        """Tears down the huts of hers on the place her reckoning has named for the next workshop (choice): the game
        gives back half their wood, their men go back to her fire, and at her next view the place is free. Wood sells
        for a gold, and a workshop beside her stockpile brings more than ten huts. Like the human's mouse she tears down
        nothing while an enemy's fighter is near (foe_near)."""
        place, tick = self.to_clear, view["tick"]
        if place is None or self.stopped:
            return
        huts = self.in_the_way(place)
        if not huts or self.foe_near(view, picture, seen, place):
            return
        taken = []
        for at, number in huts:
            try:
                if self.hands.tear_down(number):
                    taken.append(at)
            except hands.NotStamped:
                self.halt(tick, "Der Abriss einer Holzfällerhütte")
                return
        if not taken:
            self.shop_refused.add(place)
            return
        self.huts_gone(taken)
        self.note(
            "event", tick, name="huts_torn_down", place=list(place), huts=[list(at) for at in taken]
        )
        if self.once_for("cleared", tick // economy.MONTH_TICKS):
            self.say(
                "Takt %d: reißt %d ihrer Holzfällerhütten am Vorratslager ab. Zweck: Dort kommt die nächste Werkstatt "
                "hin, und die bringt mehr als das Holz." % (tick, len(taken))
            )

    def shop_wood(self, ticks):
        """The wood the makers in her workshops fetch from her stockpile in so many ticks."""
        pieces = 0.0
        for code, ware in WORKSHOPS.items():
            made = self.made_of(ware)
            for at in (self.corners or {}).get(self.types[code], ()):
                way = self.shop_ways.get(at, (shops.FAR, shops.FAR))
                pieces += works.WOOD_TAKEN[made] * ticks / works.round_ticks(made, way)
        return -int(-pieces // 1)

    def tools(self, view, picture):
        """Her fletchers make crossbows where that pays (crossbows_pay): one command for each fletcher she has not set
        yet (hands.produce, the click on the crossbow in his panel). What that brings her month ends count: his
        crossbows are the ware of his chain like his bows. Daniel said yes to the command on 26.12.2026.
        Measured in probes 10 to 15 (belege/2026-12-26_werkstaetten/armbrust_gegen_lanze.txt): with the same way to the
        wood a workshop brings 20 to 30 of 100 more gold a month with crossbows than with spears.
        A command the game refuses ends it for this match."""
        if self.stopped or not self.crossbows_pay():
            return
        tick = view["tick"]
        for number, uid in self.fletchers:
            if (number, uid) in self.retooled:
                continue
            because = {"gold": picture["gold"]}
            order = {"verb": "retool", "building": number, "ware": works.CROSSBOWS}
            order.update(purpose="income", because=because)
            try:
                taken = self.hands.produce(number, works.CROSSBOWS, uid)
            except hands.NotStamped:
                self.note("order", tick, answer="not_stamped", **order)
                self.halt(tick, "Der Befehl für eine Werkstatt")
                return
            self.note("order", tick, answer="queued" if taken else "refused", **order)
            if not taken:
                self.retool_off = True
                self.say(
                    "Takt %d: Das Spiel hat den Befehl nicht angenommen, einen Bogenmacher auf Armbrüste "
                    "umzustellen. Ihre Bogenmacher bauen in diesem Gefecht weiter Bögen." % tick
                )
                return
            self.retooled.add((number, uid))
            if self.once_for("retool", "crossbows"):
                self.say(
                    "Takt %d: stellt ihre Bogenmacher auf Armbrüste um: Ein Arbeitsgang bringt im Schnitt eineinhalb "
                    "Armbrüste und lässt %d Gold (Preis %d, %d Holz zu %g), mit Bögen %d. Zweck: %s."
                    % (
                        tick,
                        self.round_gold(works.CROSSBOWS),
                        self.prices.get(works.CROSSBOWS, 0),
                        works.WOOD_TAKEN[works.CROSSBOWS],
                        self.wood_price(),
                        self.round_gold(works.BOWS),
                        PURPOSE_TEXT["income"],
                    )
                )

    def dear(self, picture, worths):
        """What a woodcutter is worth while she has to buy wood: his pieces at the price her market takes for them
        (Daniel 24.12.2026: "kostenrechnen"). In team probe 17 (25.12.2026) she built a hut whenever wood was
        short: 59 huts on one place, and her own record shows 1 to 2.5 pieces a woodcutter a month from the 13th
        hut on. Nothing without a market, the two prices and a number for her woodcutters."""
        sale, buying = (self.prices or {}).get(works.WOOD), (self.buying or {}).get(works.WOOD)
        worth = worths.get(works.WOOD)
        if not sale or not buying or worth is None:
            return {}
        if not picture["buildings"].get(economy.MARKET_TYPE):
            return {}
        months = economy.PAYBACK_MONTHS
        return {works.WOOD: self.wood_gold(worth / sale * months, self.wood_coming()) / months}

    def wood_coming(self):
        """The wood the huts she has and the ones on order bring within economy.PAYBACK_MONTHS, as far as what came in so far
        bears it out."""
        if (
            self.hands is None
            or not getattr(self.hands, "logs", None)
            or not (self.piles or self.depot_at)
        ):
            return 0.0
        woods = self.woods()
        if woods is None:
            return 0.0
        return sum(woods.brought) * self.delivered(works.WOOD)

    def wood_gold(self, wood, others):
        """The gold this much wood is worth that comes in within economy.PAYBACK_MONTHS on top of `others`: as long as she uses all
        of it, it saves her what the market takes for wood; what is beyond that she sells. She uses what her builds took in the
        mean of the months behind her, and what her workshops fetch. Of a hut she builds and of one she gives up alike."""
        saves, used = wood, self.wood_used[-economy.PAYBACK_MONTHS :]
        if used:
            uses = sum(used) / len(used) + self.shop_wood(economy.MONTH_TICKS)
            saves = min(wood, max(0.0, uses * economy.PAYBACK_MONTHS - others))
        return saves * self.wood_price() + (wood - saves) * (self.prices or {}).get(works.WOOD, 0)

    def comforts(self, picture, s, idle):
        """The building she builds for popularity now, or None (Daniel 24.12.2026, 23:42: "bierwirtschaft und
        religion"; 10.11.2026: "Brauerei, wenn Hopfen im Lager ist, Schenke, wenn Bier im Lager ist").
        An inn: as many as leave most gold by her household reckoning (economy.inns_that_pay: the best rations and
        tax her popularity then carries, less what her innkeepers would bring elsewhere and what their ale costs
        her) - each of them once ale lies in her store. The ale she buys at her market (supply).
        Until 25.12.2026 an inn was reckoned against the tax alone and only once ale lay in her store, and the ale
        chain was built "for sale" when its barrels at the market's price beat every other chain - never, after
        team probe 31 had put 0.6 gold a worker into her file of experience. In that probe three inns of place 3
        had carried her tax from level 7 to 8, and her books credited nobody with it.
        A chapel she does not build: one chapel on each of her places, standing from tick 2600 and 3300 on, gave
        her popularity nothing at tick 19557 with 112 and 113 people (team probe 22, 25.12.2026: the eye's
        pop_religion read 0 - the game's first step is a quarter of her people blessed), for 250 gold each. How
        many chapels a step takes is not measured; `idle` is kept for the day it is."""
        self.inns_due = 0
        inn = economy.INN
        if self.prices is None or inn not in self.price:
            return None
        have, gold = s["have"], self.gold_to_spare(picture)
        standing = have.get(inn, 0)
        worths = [self.value(ware) for ware in works.CHAINS]
        best = max((worth for worth in worths if worth is not None), default=0)
        barrel = (self.buying or {}).get(works.ALE) or 0
        # an innkeeper costs her what he would bring elsewhere - nothing while peasants sit at her fire whom no
        # workplace waits for (the sixth checker's T7: the best chain's number made good inns look poor then)
        worker = 0 if idle and growth.free(s) > 0 else best
        # what a new inn costs her: its gold, and its wood at the market's price. The barrels its keeper fetches
        # first are no part of it: they are the ale of its first months, and that is reckoned by the month
        wood = (self.buying or {}).get(works.WOOD, 0)
        price = self.price[inn]["gold"] + self.price[inn]["wood"] * wood
        more = economy.inns_that_pay(
            picture,
            standing,
            self.growing,
            self.food_price(picture),
            worker,
            barrel,
            made=self.food_brought,
            price=price,
            months=DURABLE_MONTHS,
            buy=self.food_cost(picture),
            gold=max(0, picture["gold"] - army.GOLD_RESERVE),
        )
        self.inns_due = more
        self.inn_pays = economy.inn_pays_in(
            picture,
            standing,
            more,
            self.growing,
            self.food_price(picture),
            worker,
            barrel,
            made=self.food_brought,
            price=price,
            buy=self.food_cost(picture),
            gold=max(0, picture["gold"] - army.GOLD_RESERVE),
        )
        self.keep[works.ALE] = standing + more + 1  # the ale her inns need she does not sell
        ale = picture["goods"].get(works.ALE, 0)
        if more and ale >= 1 and inn not in self.no_place and self.price[inn]["gold"] <= gold:
            return inn
        return None

    def hungry(self, picture):
        """Whether her farms feed her people too little: in the month that ended they brought less than her people
        eat at the ration level her household would take if food were no limit - then her best chain of food comes
        first (works.choose). Before a whole month lies behind her her stock tells: food that does not last until a
        new farm bears (economy.HARVEST_MONTHS).
        Until 25.12.2026 the stock told always; since she sells her food down to her cushion (economy.food_kept) it would
        read "hungry" at every view."""
        level = max(picture.get("rations", economy.NORMAL), economy.NORMAL)
        pop = picture.get("population", 0)
        food_qty = picture.get("food", 0)
        eco_rules = self._eco_rules()
        if self.food_brought is None:
            lasting = (
                economy.eaten_a_month(pop, level, rules=eco_rules) * economy.HARVEST_MONTHS
                if eco_rules is not None
                else economy.eaten_a_month(pop, level) * economy.HARVEST_MONTHS
            )
            return food_qty < lasting
        every = float("inf")
        wanted = (
            economy.household(
                picture, self.growing, self.food_price(picture), made=every, rules=eco_rules
            )[0]
            if eco_rules is not None
            else economy.household(picture, self.growing, self.food_price(picture), made=every)[0]
        )
        eaten = (
            economy.eaten_a_month(
                pop, max(wanted, level), economy.HELD_FOOD_PERCENT, rules=eco_rules
            )
            if eco_rules is not None
            else economy.eaten_a_month(pop, max(wanted, level), economy.HELD_FOOD_PERCENT)
        )
        return self.food_brought < eaten

    def food_cost(self, picture):
        """What the market takes for a piece of its cheapest food; 0 without a market or its prices - then she
        cannot buy any."""
        if not self.buying or not picture["buildings"].get(economy.MARKET_TYPE):
            return 0
        kind = economy.cheapest_food(self.buying)
        return self.buying[kind] if kind is not None else 0

    def food_lots(self, picture):
        """How many lots of food she buys now: one when her granary stands empty, and else none - her farms feed her people, and a cushion
        lies there (economy.food_kept). Until 30.12.2026 she also bought ahead while they brought less than her people ate: 6 of the
        16 purchases in 36 recorded matches. None while she has settled on no rations."""
        level = picture["rations"] if self.rations is None else self.rations
        return 1 if level > 0 and picture["food"] <= 0 else 0

    def arrived(self, tick, goods):
        """Her purchases that have not shown in her store yet: one that shows now has arrived; one whose time is
        over has not. A lot of ale is five barrels, and an innkeeper fetches one at a time: a lot that does not show
        in her store at any view of that time did not arrive - it leaves her books of the month, and after
        PURCHASE_TRIES of them in a row she leaves ale for this game month. Food her people eat between two of her
        views: of a lot of food that does not show she cannot tell, and it stays in her books."""
        waiting = {}
        for ware, (before, since, pieces) in self.awaited.items():
            if corpus.schema.goods_get(goods, ware, 0) > before:
                self.missed.pop(ware, None)
            elif self.order_ticks is None or tick - since <= self.order_ticks:
                waiting[ware] = (before, since, pieces)
            elif ware == works.ALE:
                self.bought[ware] = max(0, self.bought.get(ware, 0) - pieces)
                self.missed[ware] = self.missed.get(ware, 0) + 1
                self.note("outcome", tick, order_tick=since, ware=ware, result="not_arrived")
                if self.missed[ware] >= PURCHASE_TRIES:
                    self.missed[ware] = 0
                    self.shut[ware] = tick // economy.MONTH_TICKS
                    self.say(
                        "Takt %d: Zum %d. Mal in Folge ist gekauftes Bier nicht in ihrem Lager angekommen. Sie "
                        "fragt im nächsten Monat wieder danach." % (tick, PURCHASE_TRIES)
                    )
        self.awaited = waiting

    def supply(self, view, picture):
        """What she buys at her market beside wood (stock_up): food when her granary runs dry, and ale for her inns.
        One purchase of a ware at a time, and none again before the eye shows the last one in her store.
        Food first - an empty granary does not wait for ale. She buys it when her granary stands empty, and a game
        week ahead while her farms bring less than her people eat at the ration level she has settled on (books:
        her household reckoned that level with what the missing pieces cost at the market) - the cheapest kind the
        market sells. Only her reserve is kept back from it. By the base game's prices a bought piece costs 8 gold,
        a head eats for 1.28 gold a month and pays 1.20 gold of tax at level 7: buying is for the gap, not for a
        living (Daniel 25.12.2026: in an emergency).
        Ale: while inns of hers stand or pay (comforts) and none lies in her store. Daniel 25.12.2026: in the base game players buy ale
        instead of a hop farm and a brewery, for it is so much cheaper. A barrel needs room in her stockpile:
        an empty part, or one that holds ale and has room. Without it she buys none and her next building is
        another stockpile block (wish). The sixth checker's T2 (25.12.2026): with her four parts full she
        "bought" a lot at every view, nothing arrived, and no inn was ever built - seen in Daniel's match of that
        noon: the first two purchases of each place did not arrive.
        A ware the market took no purchase of is left for this game month - that ware only (T11: a refused lot of
        ale had stopped the food for an empty granary too)."""
        tick = view["tick"]
        market = picture["buildings"].get(economy.MARKET_TYPE)
        self.no_room = False
        if self.stopped or not self.buying or not market:
            return
        month = tick // economy.MONTH_TICKS
        goods, spare = picture["goods"], self.gold_to_spare(picture)
        self.arrived(tick, goods)
        wanted = []  # (ware, purpose, lots, her inns)
        lots, kind = self.food_lots(picture), economy.cheapest_food(self.buying)
        # only for a granary the eye's picture shows. One that has come to stand within this view (look_again) reads as
        # empty there, and what she started with is on its way into it: a piece every four ticks (matches of 25.12.2026)
        if lots and kind is not None and self.count(view, growth.GRANARY):
            wanted.append((kind, "food", lots, 0))
        if economy.INN in self.types:
            standing = picture["buildings"].get(self.types[economy.INN], 0)
            if (standing or self.inns_due) and goods.get(works.ALE, 0) < 1:
                wanted.append((works.ALE, "popularity", 1, standing))
        for ware, purpose, lots, standing in wanted:
            price, stock = self.buying.get(ware), goods.get(ware, 0)
            if ware in self.awaited or self.shut.get(ware) == month or not price:
                continue
            if ware == works.ALE and not layout.room_for(self.slots, ware, economy.LOT):
                self.no_room = True
                if self.once_for("no_room", month):
                    self.say(
                        "Takt %d: Für Bier ist in ihrem Lager kein Feld frei - jedes Feld fasst nur eine Ware. Sie "
                        "kauft keines, bevor ihr Lager einen weiteren Block hat." % tick
                    )
                continue
            # an empty granary does not wait for her fighters: only her reserve is kept back from the food
            free = spare if ware == works.ALE else picture["gold"] - army.GOLD_RESERVE
            if ware == works.ALE and not standing:
                # without an inn the first barrels only lie there: she buys them when the inn can be paid, too. In probe 43
                # (27.12.2026) place 2 had paid 100 gold for them at tick 1167 and built its inn at 17501
                free -= self.price[economy.INN]["gold"]
            lots = min(lots, int(free // (price * economy.LOT)))
            if lots <= 0:
                continue
            because = {"stock": stock, "gold": picture["gold"]}
            order = {"verb": "buy", "ware": ware, "because": because, "purpose": purpose}
            bought = 0
            for _lot in range(lots):
                try:
                    taken = self.hands.buy(ware)
                except hands.NotStamped:
                    self.note(
                        "order", tick, answer="not_stamped", number=bought * economy.LOT, **order
                    )
                    self.halt(tick, "Ein Kauf am Markt")
                    return
                if not taken:
                    break
                bought += 1
            pieces = bought * economy.LOT
            self.note(
                "order", tick, answer="queued" if bought else "refused", number=pieces, **order
            )
            if not bought:
                self.shut[ware] = month
                self.once(
                    "Das Spiel nimmt den Kauf von %s am Markt nicht an. Sie versucht es im nächsten Monat wieder."
                    % WARES[ware][1]
                )
                continue
            self.awaited[ware] = (stock, tick, pieces)
            self.bought[ware] = self.bought.get(ware, 0) + pieces
            spare -= price * pieces
            if ware != works.ALE:
                empty = picture["food"] <= 0
                why = (
                    "Ihr Kornspeicher ist leer."
                    if empty
                    else "Ihre Höfe bringen weniger, als ihre Leute essen (Vorrat %d)."
                    % picture["food"]
                )
                self.say(
                    "Takt %d: %s Sie kauft %s am Markt (%g Gold das Stück, %d Stück). Zweck: %s."
                    % (tick, why, WARES[ware][0], price, pieces, PURPOSE_TEXT[purpose])
                )
                continue
            if standing:
                why = "Ihre %d Schenken brauchen es, und im Lager liegt keines" % standing
            else:
                why = (
                    "Nach ihrer Rechnung lohnen sich %d Schenken, und eine Schenke kommt erst, wenn Bier im "
                    % (self.inns_due)
                )
                why += "Lager liegt"
            self.say(
                "Takt %d: kauft Bier am Markt (%g Gold das Fass, %d Fässer): %s. Zweck: %s."
                % (tick, price, pieces, why, PURPOSE_TEXT[purpose])
            )

    def pile_due(self):
        """Whether her stockpile needs another block: none of its parts is empty, or a ware she wanted to buy found
        no room in it at her last view. Each part holds one kind of ware, and a ware that finds no part is lost or
        keeps its carrier standing (docs/research/Spielwissen.md, measured on the PC). Her stockpile kept its four
        parts through every probe match: wood, stone, iron and one more - a mine or a brewery beyond that brought
        nothing she could count (the sixth checker's T2: at 188 to 386 of 639 views after tick 9600 no part was
        free; a brewer stood at his brewery with a finished barrel for 2900 ticks)."""
        free = layout.free_parts(self.slots)
        if self.ordered_at(STOCKPILE):
            return False  # one is on its way
        if self.without_stockpile():
            return True  # nothing her people make has anywhere to lie: not her start goods either (moving)
        return bool(self.slots) and (self.no_room or free == 0)

    def without_stockpile(self):
        """Whether the list of this view shows no stockpile of hers: she has torn it down, or an enemy has."""
        return self.slots is not None and not self.slots

    def pile_site(self):
        """Where the search for another stockpile block starts: a block's side beyond the part of her stockpile that
        lies nearest to what is carried into it from afar - her nearest stone, else her nearest iron ore, else the
        tree her next woodcutter goes to -, so that her stockpile grows towards it (Daniel 06.10.2026: a stockpile
        near the resources is worth more than one at the keep). The game takes a further block only where it
        touches one of hers (shc-lexicon buildings/stockpile.json): the nearest place it offers is the one."""
        if not self.piles:
            return self.depot_at or self.home
        far = None
        for kind in ("stone", "iron"):
            if far is None and self.deposits and self.deposits[kind]:
                far = hands.nearest(self.deposits[kind], self.depot())
        far = far or self.tree_with_room() or self.home
        part = hands.nearest(self.piles, far)
        side = self.table[STOCKPILE]["b"]

        def towards(a, b):
            return a + side * ((b > a) - (b < a))

        return towards(part[0], far[0]), towards(part[1], far[1])

    def pile_reach(self, around):
        """How far from there another block of her stockpile can lie: it shares an edge with one of hers. Of 2681 places the game named
        in the team probes 34 to 41 none lay more than a block's side from a block (belege/2026-12-26_raubzug/
        lagerblock_abstand.txt). Until 27.12.2026 the game was asked about the whole map when few were left: 80,000 tiles, and it
        stood still for more than a second each time (team probe 40, 16 times; the same folder, fragen_kosten_probe40.txt)."""
        blocks = self.piles + self.ordered_at(STOCKPILE)
        if not blocks:
            return self.reach
        side = self.table[STOCKPILE]["b"]
        return min(self.reach, side + max(hands.distance(block, around) for block in blocks))

    def next_pile(self):
        """Where another block of her stockpile would go now: the place place_for will name for it, None when the game
        has none. It is asked for, not reckoned: a block has to share an edge with one of hers, and pile_site is only
        where the search for it starts."""
        if STOCKPILE not in self.table:
            return None
        around = self.pile_site()
        return self.hands.place(
            self.table[STOCKPILE],
            around,
            self.bad,
            self.pile_reach(around),
            self.allowed(STOCKPILE),
            self.known_places,
        )

    def fire_watch(self, picture, s):
        """The tile her next well goes to, or None. Only a fire watch puts a burning building out, and every well
        has one: he walks to the nearest burning building of her team that he can walk to (shc-lexicon
        fire_rules.json, read from the game's code). After her opening - her market and her post stand -, with a
        peasant free and the gold for it, she builds one at her keep and one more for every part of her castle that
        lies farther than layout.WELL_REACH from each of her wells (wish says when).
        The long probes of 25.12.2026 (team probes 34 to 41): on both of her places buildings burned at 13 to 44 of
        100 of her views, the first between tick 4500 and 8800, and no well stood anywhere. Twice a fire that began
        at one outlying building took a whole town - 62 buildings alight 2800 ticks after the first, all 24 hovels
        among them, with no enemy slave near (team probe 41)."""
        well = economy.WELL
        if well not in self.price or well in self.no_place or self.own_tiles is None:
            return None
        standing = picture["buildings"]
        if not standing.get(economy.MARKET_TYPE) or not standing.get(economy.POST_TYPE):
            return None
        if growth.free(s) <= 0 or self.price[well]["gold"] > self.gold_to_spare(picture):
            return None
        wells = self.wells + self.ordered_at(well)
        return layout.uncovered(self.own_tiles, wells, layout.WELL_REACH, self.home, self.dry)

    def came_to_nothing(self, tick, code):
        """A well or a stockpile block that did not come about: after WELL_TRIES in a row she leaves it for this game
        month. Both go before other buildings, so that one the game never grants would hold back all the others (the
        seventh checker's U11: 40 orders for a block at 40 views, and nothing else)."""
        name = {economy.WELL: "ein Brunnen", STOCKPILE: "ein weiterer Lagerplatz"}.get(code)
        if name is None or (code == STOCKPILE and self.without_stockpile()):
            return  # without any stockpile she goes on asking for one: nothing else can go on
        self.not_come[code] = self.not_come.get(code, 0) + 1
        if self.not_come[code] >= WELL_TRIES:
            del self.not_come[code]
            self.no_place.add(code)
            self.full.add(code)
            self.say(
                "Takt %d: Zum %d. Mal in Folge ist %s nicht entstanden. Sie fragt im nächsten Monat wieder "
                "danach." % (tick, WELL_TRIES, name)
            )

    def leave_out(self, code, place):
        """Nothing came to stand on this place: she leaves it out - for the rest of the match, but a place of her blocks
        only until the next game month: her own makers may have taken the wood for it out of the stockpile."""
        (self.shop_refused if code in IN_BLOCKS else self.bad).add(place)

    def warning(self, picture):
        """The ticks an army that sets out at the nearest castle of an enemy now needs to her keep at least: straight across, as fast
        as slaves walk. 0 while one is on its way to her."""
        coming = any((picture.get("approaching") or {}).values()) or army.raiding(picture)
        if picture["blind"] or coming:
            return 0
        keeps = picture.get("keeps") or {}
        enemies = [one for one in picture.get("enemies", ()) if one in keeps]
        far = [army.distance(keeps[one], self.home) for one in enemies]
        return min(far, default=0) * FASTEST

    def gold_to_spare(self, picture, men=True, chest=True):
        """Her gold beyond what her open needs for fighters take. What lies ready for her defence
        (army.watch_chest) and the price of the swordsmen an open need for it names are the same gold: the larger of the two
        counts, not both (the seventh checker's U6: 2720 gold set aside for 17 men who cost 1360).
        `men`: whether the price of the men a strike waits for stays out of it, too, when they come before her castle (strike_first).
        Until enough peasants are there for them that gold may work (pays_back). `chest`: the same for what lies ready for her defence: until an army can be here."""
        strike = ["escort", "strike"] if men and self.strike_first else []
        wanted = self.price_of_men("raid", *strike)
        # of her riders those for whom a peasant is there: the gold of the others works until one is
        riding = army.PRICE[army.riders.RIDER] * picture.get("idle_peasants", 0)
        wanted += min(self.price_of_men("harry"), riding)
        if not picture["blind"]:
            # at a view without the lists the chest of her last view with them holds (the third checker's P17: at
            # such a view the gold for her fighters was free, and she bought wood with it)
            # his way to her, and what holds an army up, give her the time to earn the men against it
            holds = self.mason.holds + self.warning(picture)
            earned = int((picture.get("means") or {}).get("income", 0) * holds)
            ready = army.watch_chest(dict(picture, coming=self.coming))
            self.chest_seen = max(0, ready - earned)
        kept = max(self.chest_seen if chest else 0, self.price_of_men("defence"))
        return picture["gold"] - army.GOLD_RESERVE - wanted - kept

    def affords(self, code, ware, picture, beside=0, *, way=None):
        """Whether she may spend the gold a workplace costs, with so much more left `beside` it: from what is beyond the price of
        the men a strike waits for - or from theirs, when it has come back before the last of them can be here (months_left)."""
        price = self.price[code]["gold"]
        if not price or price + beside <= self.gold_to_spare(picture):
            return True
        if price + beside > self.gold_to_spare(picture, men=False):
            return False
        val = self._distance_aware_value(ware, way=way)
        if val is None and self._is_non_vanilla():
            dist = way if way is not None else (self._estimate_chain_distance(ware) or 12.0)
            val = corpus.openshc_physics.worker_cycle_prior(ware, dist, self.rules)
        brings = (val or 0) * works.ALL_WORKS[code]["crew"]
        return self.price_of(code) <= brings * self.months_left(picture, beside=False)

    def _sync_opening_plan_buildings(self):
        """Ensure buildings planned by `growth.opening_plan` are registered in `self.types`
        and have `self.price` / `self.cost` populated from live `rules`."""
        plan = getattr(self, "opening_strategy", None)
        if not isinstance(plan, dict):
            return
        if not self._is_non_vanilla() and int(getattr(self, "_opening_start_gold", 0) or 0) < 3000:
            return
        for step in plan.get("steps") or ():
            code = step.get("code") if isinstance(step, dict) else None
            if not code or code not in self.table:
                continue
            if code not in self.types and "laufzeit" in self.table[code]:
                self.types[code] = self.table[code]["laufzeit"]
            if self.price and growth.HUT in self.price and code not in self.price:
                w, st, ir, pi, g = self.rules.building_cost(code)
                self.price[code] = {
                    "wood": int(w),
                    "stone": int(st),
                    "iron": int(ir),
                    "pitch": int(pi),
                    "gold": int(g),
                }
                self.cost[code] = int(w)

    def _ensure_opening_strategy(self, picture=None):
        """Compute `self.opening_strategy` via `growth.opening_plan()` for live rules & capital,
        re-evaluating if starting resources drip higher during the opening ticks."""
        if picture is not None:
            eff_gold = int(picture.get("gold", 0) or 0) + int(
                picture.get("pending_start_gold", 0) or 0
            )
            raw_goods = corpus.schema.normalize_goods(picture.get("goods") or {})
            eff_wood = int(raw_goods.get(corpus.schema.RT_WOOD, picture.get("wood", 0))) + int(
                picture.get("pending_start_wood", 0) or 0
            )
            eff_stone = int(raw_goods.get(corpus.schema.RT_STONE, picture.get("stone", 0))) + int(
                picture.get("pending_start_stone", 0) or 0
            )
            eff_bread = int(raw_goods.get(corpus.schema.RT_BREAD, 0)) + int(
                picture.get("pending_start_bread", 0) or 0
            )
            raw_goods[corpus.schema.RT_WOOD] = eff_wood
            raw_goods[corpus.schema.RT_STONE] = eff_stone
            if eff_bread > 0:
                raw_goods[corpus.schema.RT_BREAD] = eff_bread
            sig = (eff_gold, eff_wood, eff_stone)
            tick_now = int(picture.get("tick", 0) or 0)
            prev = getattr(self, "_opening_start_sig", None)
            cur_strat = getattr(self, "opening_strategy", None)
            need_replan = cur_strat is None or (
                tick_now < 400
                and prev is not None
                and (
                    eff_gold > prev[0] + 200 or eff_wood > prev[1] + 20 or eff_stone > prev[2] + 15
                )
            )
            if need_replan:
                pop_now = int(picture.get("population", 0) or 0)
                if (cur_strat is None and tick_now >= 400) or pop_now >= growth.OPENING_PEOPLE:
                    self._opening_midgame_join = True
                elif tick_now < 400:
                    self._opening_midgame_join = False
                self._opening_start_sig = sig
                self._opening_start_gold = eff_gold if tick_now < 400 else 0
                if tick_now < 400 and eff_gold > int(getattr(self, "_start_gold_seen", 0) or 0):
                    self._start_gold_seen = eff_gold
                self.opening_strategy = growth.opening_plan(
                    self.rules,
                    start_gold=self._opening_start_gold if not self._is_non_vanilla() else eff_gold,
                    start_goods=raw_goods,
                    no_rush_ticks=self.rules.skirmish_no_rush_ticks,
                )
                self._sync_opening_plan_buildings()
        elif getattr(self, "opening_strategy", None) is None:
            self._opening_start_sig = (2000, 100, 50)
            self._opening_start_gold = 2000
            self.opening_strategy = growth.opening_plan(
                self.rules,
                start_gold=2000,
                start_goods=None,
                no_rush_ticks=self.rules.skirmish_no_rush_ticks,
            )
            self._sync_opening_plan_buildings()
        return getattr(self, "opening_strategy", None)

    def _uses_opening_plan(self, s, picture=None):
        """True when `growth.opening_plan()` drives opening steps (always on modded balances;
        classic Vanilla keeps `growth.opening()` untouched)."""
        return self._is_non_vanilla()

    def _opening_plan_next(self, s, held, picture=None):
        """Next missing building from `growth.opening_plan(self.rules, ...)`."""
        self._ensure_opening_strategy(picture)
        have = s["have"]
        if (
            s["housing"] - s["population"] < growth.ROOM_AHEAD
            and growth.HOVEL not in held
            and growth.HOVEL in self.types
            and have.get(growth.GRANARY, 0) >= 1
            and have.get(growth.MARKET, 0) >= 1
        ):
            return growth.HOVEL
        if s["population"] > max(growth.OPENING_PEOPLE, self.opening_strategy.get("housing", 42)):
            return None
        seen_target: dict[str, int] = {}
        for step in self.opening_strategy["steps"]:
            code = step["code"]
            if code in held or code not in self.types:
                continue
            seen_target[code] = seen_target.get(code, 0) + 1
            if have.get(code, 0) < seen_target[code]:
                return code
        return None

    def next_of_opening(self, s, tick, picture=None):
        """The next building of her opening (growth.opening_plan on modded balances, classic
        growth.opening with orchard seasoning on Vanilla), or None when it stands."""
        held, s = self.passed_over(), self.owing(s)
        if self._uses_opening_plan(s, picture):
            code = self._opening_plan_next(s, held, picture=picture)
            if code == growth.APPLE_FARM and not self.orchard(tick)[0]:
                code = self._opening_plan_next(s, held | {growth.APPLE_FARM}, picture=picture)
            return code
        code = growth.opening(s, held)
        if code == growth.APPLE_FARM and not self.orchard(tick)[0]:
            code = growth.opening(s, held | {growth.APPLE_FARM})
        return code

    def owing(self, s):
        """Her brain's numbers with what growth.opening cannot see in them: whether the second group of her opening's farms is
        still due (room_in_first). A copy - what she writes into her record are the numbers themselves."""
        if self.farms_owed and s["have"].get(growth.APPLE_FARM, 0) >= growth.FARMS:
            # her second group is planted: a castle that loses farms later is not measured by its opening again
            self.farms_owed = False
        return dict(s, farms_owed=self.farms_owed)

    def wish(self, picture, s, tick, own=None):
        """(code name, the choice of her reckoning it comes from or None, whether it begins a group of apple farms):
        the building she builds next with the wood `picture` and `s` name; (None, None, False) when there is none.
        `own`: her own wood, when those two count in the wood her gold can buy.
        A stockpile block comes before everything else when her stockpile has no part free (pile_due): it costs
        nothing and takes no peasant, and without it what her people make has nowhere to lie.
        Inns, wells and the ale for her inns wait until her opening stands: in the openings of Daniel's matches of
        25.12.2026 an inn, one or two wells and up to three mines took the wood of her second to tenth woodcutter.
        Her first well comes as soon as she can have one after that. A further well only when nothing else is wanted,
        or once a building of hers has burned: the sixth checker's T8 (25.12.2026) - three to four wells went out one
        after the other ahead of hovels, farms and workplaces, each with a peasant (Daniel's match of that noon: four
        to five wells on each place from tick 644 on)."""
        work = self.choice(picture, s, own=own)
        pile = STOCKPILE in self.price and STOCKPILE not in self.no_place
        opening = self.next_of_opening(s, tick, picture) is not None
        if opening:
            self.inns_due, comfort = 0, None
        else:
            comfort = self.comforts(picture, s, work is None)
        if pile and self.pile_due():
            return STOCKPILE, None, False
        if comfort is not None:
            if economy.next_build(picture, s, self.cost, self.no_place, comfort) == comfort:
                return comfort, None, False
        self.well_at = None if opening else self.fire_watch(picture, s)
        if self.well_at is not None:
            if self.burned or not self.wells + self.ordered_at(economy.WELL):
                return economy.WELL, None, False
        code, chosen, begins = self.grows(picture, s, tick, work, own)
        if code is None and self.well_at is not None:
            return economy.WELL, None, False
        return code, chosen, begins

    def grows(self, picture, s, tick, work, own=None):
        """The part of wish() that makes her castle grow: the next building of her opening, a hovel, or the workplace
        her reckoning names for a free peasant (`work`, choice)."""
        held, opening = self.passed_over(), self.next_of_opening(s, tick, picture)
        if self._uses_opening_plan(s, picture):
            alarmed = any((picture.get("approaching") or {}).values())
            imminent_attack = alarmed or bool((picture.get("threats") or {}).get(self.slot))
            post_gold_cost = int(
                (self.price.get(economy.POST) or {}).get(
                    "gold",
                    self.rules.building_cost(corpus.schema.BT_MERCENARYPOST)[4],
                )
            )
            food_farms = sum(
                s["have"].get(c, 0)
                for c in (
                    growth.APPLE_FARM,
                    works.DAIRY_FARM,
                    works.HUNTER,
                    works.WHEAT_FARM,
                    works.BAKERY,
                )
            )
            if opening is not None:
                skip_gold = set(held)
                while opening is not None:
                    need_gold = int((self.price.get(opening) or {}).get("gold", 0))
                    post_deferred = (
                        opening == economy.POST
                        and not imminent_attack
                        and food_farms < 2
                        and post_gold_cost > 0
                    )
                    if need_gold <= picture["gold"] and not post_deferred:
                        break
                    skip_gold.add(opening)
                    opening = self._opening_plan_next(self.owing(s), skip_gold, picture=picture)
            want = opening or (work[0] if work and growth.free(s) > 0 else None)
            if want is None:
                return None, None, False
            if s["wood"] >= self.cost.get(want, 0):
                code = want
            elif (
                growth.free(s) > 0
                and want == growth.HOVEL
                and work
                and s["wood"] >= self.cost[work[0]]
            ):
                code = work[0]
            elif (
                growth.free(s) > 0
                and not s["have"].get(growth.HUT)
                and growth.HUT not in held
                and s["wood"] >= self.cost[growth.HUT]
            ):
                code = growth.HUT
            else:
                code = None
            named = work and code is not None and work[0] == code and code != opening
            return code, work if named else None, False
        code = economy.next_build(picture, self.owing(s), self.cost, held, work and work[0])
        begins = False
        if code == growth.APPLE_FARM:
            planting, begins = self.orchard(tick)
            if not planting:
                # the trees of her newest group are not ripe yet: what her reckoning names without her apples
                farm = self.elsewhere
                work = self.choice(picture, s, without=(works.FRUIT,), own=own)
                if work and work[0] == growth.HUT and self.moves_on(self.next_hut(picture), farm):
                    # the trees ripen within a month or two, and before a new hut brings its first load its man would be
                    # called away to a farm: he waits for that one
                    work = None
                held = held | {growth.APPLE_FARM}
                code = economy.next_build(picture, self.owing(s), self.cost, held, work and work[0])
        named = work and code is not None and work[0] == code and code != opening
        return code, work if named else None, begins

    def wood_budget(self, picture, men=True, chest=True):
        """Her wood, and what the gold she can spare buys at her market (gold_to_spare: `men`, `chest`). She plans her next building
        with all of it (Daniel 24.12.2026, 23:42: "kostenrechnen"): wood is what holds her economy back - a
        woodcutter 32 tiles from her stockpile brings one load of 18 pieces in about 4000 ticks, and in team probe
        16 (25.12.2026) 2300 gold lay unused at tick 5000 beside 0 to 9 wood."""
        price = (self.buying or {}).get(works.WOOD)
        spare = self.gold_to_spare(picture, men, chest)
        # what her people have to eat comes before the wood: with an empty granary it took the gold of the food
        spare -= self.food_lots(picture) * economy.LOT * self.food_cost(picture)
        if not price or spare <= 0 or not picture["buildings"].get(economy.MARKET_TYPE):
            return picture["wood"]
        if self.shut.get(works.WOOD) == picture["tick"] // economy.MONTH_TICKS:
            # the market took no purchase of hers this game month: she plans with the wood she has (the third
            # checker's P17: 57 tries and no building, though her 4 wood paid for a hut)
            return picture["wood"]
        return picture["wood"] + int(spare // (price * economy.LOT)) * economy.LOT

    def months_left(self, picture, beside=True, chest=True):
        """The game months within which gold that is turned into wood has to be back. When it lies `beside` the price of the men a
        strike waits for: economy.PAYBACK_MONTHS. When it is theirs: until the last of them can be here (aims.wait) - a
        building that has brought its price by then makes them come no later, and every other one would. And when it is of
        what lies ready for her defence (not `chest`): until an army that sets out now can be here (warning)."""
        most = economy.PAYBACK_MONTHS
        if not chest:
            most = min(most, self.warning(picture) / economy.MONTH_TICKS)
        missing = sum(need["missing"] for need in self.open_needs if need["purpose"] == "strike")
        if beside or not missing or not self.strike_first:
            return most
        return min(most, army.strike.aims.wait(picture, missing) / economy.MONTH_TICKS)

    def next_wish(self, picture, s, tick):
        """What she would build next with all the wood her gold can buy (wish), the gold of the men a strike waits for and what lies
        ready for her defence counted in - and when that is not worth their gold (pays_back), with what the gold beside them
        buys."""
        found = None, None, False
        budgets = {self.wood_budget(picture, *pot) for pot in POTS}
        for budget in sorted(budgets, reverse=True):
            found = self.wish(
                dict(picture, wood=budget), dict(s, wood=budget), tick, picture["wood"]
            )
            code, chosen, _begins = found
            if (
                code is None
                or self.cost[code] <= picture["wood"]
                or self.pays_back(code, chosen, picture) is not None
            ):
                break
        return found

    def shopping(self, picture, s, tick):
        """[(code, chosen)] and the lots of wood they lack: what she would order next, one after the other, with all the
        wood her spare gold buys - as far as each of them is worth its wood (pays_back). It ends at the trial of a
        chain: what that brings she sees first. And at a well: which corner of her castle the next one covers she
        knows when this one has its place."""
        price = self.buying[works.WOOD]
        before = self.inns_due, self.well_at, self.elsewhere, self.farms_owed
        plan, state, wanted, lots = dict(picture), s, [], 0
        while True:
            code, chosen, _begins = self.next_wish(plan, state, tick)
            if code is None or code == STOCKPILE:
                break
            short = self.cost[code] - plan["wood"]
            if short > 0:
                if self.pays_back(code, chosen, plan) is None:
                    break
                more = -(-short // economy.LOT)
                lots += more
                plan["wood"] += more * economy.LOT
                plan["gold"] -= more * economy.LOT * price
            wanted.append((code, chosen))
            state = self.count_in(plan, state, code)
            if (
                code == economy.WELL
                or (chosen and chosen[2] == "trial")
                or self.cost.get(code, 0) <= 0
                or len(wanted) >= 24
            ):
                break
        # they speak of what stands, not of a plan
        self.inns_due, self.well_at, self.elsewhere, self.farms_owed = before
        return wanted, lots

    def stock_up(self, view, picture, s):
        """Buy the wood that what she builds next lacks (shopping) - every lot of it at once, and nothing again before
        the eye shows the wood in her store. True when nothing more is to be ordered at this view: she has bought,
        her last purchase is still on its way, or she has stopped. None when the map has no place for a building of
        that list: she plans again without it. In the first probe match of her new opening (26.12.2026, place 3, tick
        2428) she bought 40 wood for 160 gold for eight apple farms, found no ground for one of them and built nine
        woodcutters' huts with it.
        Lot by lot, a view apart, the wood never came together: her poleturners took each lot from her stockpile
        before the next one came (team probe 19, 25.12.2026: wood for a mill bought from tick 18441 on, no mill by
        tick 20000). And building by building the gold she started with lay there: 1700 to 2000 pieces up to tick
        1200 in Daniel's three matches of that noon, with 6 to 9 wood in her store from tick 700 to 2500."""
        tick = view["tick"]
        if self.bought_at is not None:
            since = self.bought_at[1]
            if self.order_ticks is None or tick - since <= self.order_ticks:
                return True  # it has not shown in her store yet (books)
            self.bought_at = None
        wanted, lots = self.shopping(picture, s, tick)
        room = layout.room(self.slots, works.WOOD, WOOD_IN_A_PART)  # none without a stockpile
        if room is not None:
            lots = min(lots, room // economy.LOT)
        if not wanted or lots <= 0:
            return False
        for code, chosen in {name: (name, why) for name, why in reversed(wanted)}.values():
            if self.place_for(tick, code, s, chosen) is None:
                return None
        price, gold = self.buying[works.WOOD], picture["gold"]
        code, chosen = wanted[0]
        codes = [name for name, _chosen in wanted]
        short = sum(self.cost[name] for name in codes) - picture["wood"]
        because = {"short": short, "gold": gold, "buildings": self.counts(codes)}
        because["months_left"] = round(self.months_left(picture, *self.pot(code, picture)), 1)
        order = {"verb": "buy", "ware": works.WOOD, "because": because, "purpose": "wood"}
        try:
            bought = self.hands.buy(works.WOOD, lots)
        except hands.NotStamped:
            self.note("order", tick, answer="not_stamped", number=0, **order)
            self.halt(tick, "Ein Kauf am Markt")
            return True
        answer = "queued" if bought else "refused"
        self.note("order", tick, answer=answer, number=bought * economy.LOT, **order)
        if not bought:
            self.shut[works.WOOD] = tick // economy.MONTH_TICKS
            self.once(
                "Das Spiel nimmt den Kauf von Holz am Markt nicht an. Sie baut diesen Monat mit dem Holz, das sie "
                "hat, und versucht es im nächsten wieder."
            )
            return False
        self.bought_at = (picture["wood"] + self.held_back, self.given(tick), bought * economy.LOT)
        self.bought[works.WOOD] = self.bought.get(works.WOOD, 0) + bought * economy.LOT
        self.pays(tick, bought * economy.LOT * price)
        picture["gold"] = max(0, gold - bought * economy.LOT * price)
        if self.once_for("buying", tuple(codes)):
            whom = self.name(code) if len(codes) == 1 else "ihre nächsten %d Gebäude" % len(codes)
            what = "" if len(codes) == 1 else " (%s)" % self.named(codes)
            purposes = [self.what_for(name, why) for name, why in wanted]
            self.say(
                "Takt %d: kauft %d Holz am Markt (%g Gold das Stück): Für %s%s fehlen ihr %d Holz, und von ihren %d Gold "
                "braucht sie das gerade für keinen Kämpfer. Zweck: %s."
                % (
                    tick,
                    bought * economy.LOT,
                    price,
                    whom,
                    what,
                    short,
                    gold,
                    "; ".join(dict.fromkeys(purposes)),
                )
            )
        return True

    def counts(self, codes):
        """code name -> how often it is named, in the order they come first."""
        return {code: codes.count(code) for code in dict.fromkeys(codes)}

    def named(self, codes):
        """Buildings for a line of hers: "4 x Hütte, Kornspeicher"."""
        return ", ".join(
            "%d x %s" % (number, self.name(code)) if number > 1 else self.name(code)
            for code, number in self.counts(codes).items()
        )

    def earns(self, code, chosen, picture):
        """The gold a month this building is to bring her: what a worker of its chain brought her, in her last months or in her
        earlier matches, whichever is more - a month in which raiders burnt her farms says little about the next farm. A house
        brings the tax of those who come to live in it."""
        if code == growth.HOVEL:
            return growth.HOVEL_HOLDS * economy.tax_gold(picture["tax_level"], 1)
        first = {growth.HUT: works.WOOD, growth.APPLE_FARM: works.FRUIT}
        ware = chosen[1] if chosen else first.get(code)
        if ware is None or code not in works.WORKS:
            return 0.0
        worths = {ware: max(self.value(ware) or 0.0, self.known.get(ware) or 0.0)}
        worths.update(self.dear(picture, worths))
        return worths[ware] * works.WORKS[code]["crew"]

    def weighed(self, tick, weighs):
        """Say and note what the next peasant is for, whenever that changes (strike.Strikes.first): work as a rule."""
        best = max(weighs, key=lambda use: (weighs[use], use == "work"))
        if best == self.peasant_for:
            return
        self.peasant_for = best
        aim = {} if best == "work" else {"aim": best}
        self.note("event", tick, name="peasant_for", weighs=weighs, **aim)
        told = ", ".join("%s %.3f" % (PEASANT_TEXT[use], gold) for use, gold in weighs.items())
        self.say(
            "Takt %d: Der nächste Bauer: %s (Gold je Takt: %s)." % (tick, PEASANT_TEXT[best], told)
        )

    def castle_wants(self, picture, s, tick):
        """The gold her castle has a use for now: the wood and the gold of all she would build next as far as it brings its price back
        (shopping), and of the next inn that pays, with its first barrels, whether she has that much yet or not. Kept from the men of a
        strike that does not come before her castle (army.kept_from)."""
        price = (self.buying or {}).get(works.WOOD)
        if not price or self.stopped:
            return 0
        wanted, lots = self.shopping(picture, s, tick)
        codes = [code for code, _chosen in wanted]
        gold = lots * economy.LOT * price + sum(self.price[code]["gold"] for code in codes)
        if not codes and self.next_code not in (
            None,
            economy.INN,
        ):  # what she has to save for yet (saves_for)
            gold += self.price[self.next_code]["gold"]
            gold += max(0, self.cost[self.next_code] - picture["wood"]) * price
        inn = self.inns_due and economy.INN in self.price and economy.INN not in self.no_place
        if inn and economy.INN not in codes:
            gold += self.price[economy.INN]["gold"] + self.price[economy.INN]["wood"] * price
            if picture["goods"].get(works.ALE, 0) < 1:
                gold += economy.LOT * ((self.buying or {}).get(works.ALE) or 0)
        return gold

    def held_up(self, picture, s, tick):
        """Within how many ticks the gold comes back that her next building takes, when it is gold her fighters hold back: her men
        have to bring in theirs as fast (aims.back). None when nothing waits for gold. In probe 31 of 27.12.2026 raiders had
        left place 3 four huts and two farms: for 2000 ticks she had 200 gold and more, 3 wood and 25 idle people."""
        if not (self.buying or {}).get(works.WOOD):
            return None
        before = self.inns_due, self.well_at, self.elsewhere
        budget = self.wood_budget(picture, *POTS[-1])
        code, chosen, _begins = self.wish(
            dict(picture, wood=budget), dict(s, wood=budget), tick, picture["wood"]
        )
        self.inns_due, self.well_at, self.elsewhere = before
        self.saves_for(picture, s, tick)
        if code is None or self.cost[code] <= picture["wood"] or self.pot(code, picture) == POTS[0]:
            return None
        earns = self.earns(code, chosen, picture)
        return economy.MONTH_TICKS * self.price_of(code) / earns if earns > 0 else None

    def saves_for(self, picture, s, tick):
        """The building she would put up next if she had the gold for it (`next_code`), and within how many ticks its price or that of
        the next inns comes back, whichever is sooner (`next_pays`). What she cannot pay yet no other reckoning names: a mine for 80
        gold was no wish of hers while she had 60, and 60 is what an assassin costs."""
        before = self.inns_due, self.inn_pays, self.well_at, self.elsewhere
        plenty = picture["wood"] + max(self.cost.values())
        # the gold, too: what a workplace costs beyond wood keeps it out of her choice while she lacks it (affords)
        dearest = max(self.price[code]["gold"] for code in works.WORKS if code in self.price)
        gold = picture["gold"] + max(0, dearest - self.gold_to_spare(picture))
        code, chosen, _begins = self.wish(
            dict(picture, wood=plenty, gold=gold), dict(s, wood=plenty), tick, picture["wood"]
        )
        inn = self.inn_pays if self.inns_due and economy.INN not in self.no_place else None
        self.inns_due, self.inn_pays, self.well_at, self.elsewhere = before
        lacks = code is not None and (self.cost[code] > picture["wood"] or self.price[code]["gold"])
        self.next_code = code if lacks else None
        earns = self.earns(code, chosen, picture) if lacks else 0
        own = economy.MONTH_TICKS * self.price_of(code) / earns if earns > 0 else None
        self.next_pays = min((ticks for ticks in (own, inn) if ticks is not None), default=None)

    def pot(self, code, picture):
        """The one of POTS the gold for the wood this building lacks comes from: the first that holds it."""
        lots = -(-max(0, self.cost[code] - picture["wood"]) // economy.LOT)
        price = lots * economy.LOT * self.buying[works.WOOD]
        return next((pot for pot in POTS if price <= self.gold_to_spare(picture, *pot)), POTS[-1])

    def pays_back(self, code, chosen, picture, *, way=None):
        """How many game months are left until the gold for this building has to be back (months_left), when it is worth buying wood
        for; else None. Uses candidate tile distance `way` when available (falling back cleanly when no candidate tile exists)."""
        beside, chest = self.pot(code, picture)
        months = self.months_left(picture, beside, chest)
        if months <= 0:
            return None
        works_tbl = self.active_works()
        if not chosen or chosen[2] != "worth" or code not in works_tbl:
            return months if beside and chest or not chosen or chosen[2] != "trial" else None
        value = self._distance_aware_value(chosen[1], way=way)
        if not value or value <= 0:
            return None
        cost = self.cost[code] * self.buying[works.WOOD]
        return months if cost <= value * works_tbl[code]["crew"] * months else None

    def once_for(self, what, key):
        """True the first time she comes here with this key since it last changed: for a line that is said once for
        each building she buys wood for."""
        if self.said_for.get(what) == key:
            return False
        self.said_for[what] = key
        return True

    def allowed(self, code, gives_way=False):
        """The test a place for this building has to pass: it covers no ground she has ordered another building for;
        it keeps off the tiles of the wall around her granary; it leaves every door free, the building's own too (a
        farm's door lies inside its own field); and a farm keeps off the stone and the iron ore - the game turns the
        free ground around a new farm into scrub, and what lay there is gone (shc-lexicon map_rules.json) - and off the
        ground that lies nearer to an enemy's keep than to hers. None while
        she has no list of the buildings of this view, no order open and no deposit to look after - then she takes
        the place the game offers, as before. `gives_way`: also on the ground kept for a ring around her keep of which nothing is laid
        yet."""
        farm = code in FARMS
        ore = (
            set(self.deposits["stone"]) | set(self.deposits["iron"])
            if farm and self.deposits
            else set()
        )
        # the tiles around her granary are kept for its wall and its pits (castle.reserved)
        ring = None
        # at a view without the list of buildings: the granary she walled last (the fifth checker's S5 - without it
        # a building went onto the ring whenever the list was missing)
        ordered = self.ordered_at(growth.GRANARY)
        granary = (
            self.stores[0] if self.stores else self.ring_at or (ordered[0] if ordered else None)
        )
        if granary is not None and code != growth.GRANARY:
            ring = (granary, self.table[growth.GRANARY]["b"])
        # what neither works from her stockpile nor into it keeps off the ground around it (ground.yard), and
        # everything but an apple farm off the places kept for those
        yard = [self.yard] if self.yard is not None and code not in IN_THE_YARD else []
        # and everything off her workshops, off the places laid out for them, and off the lane around each of them
        lane = shops.LANE
        hers = self.shop_sites.union(self.shop_plan.places if self.shop_plan else ())
        yard += [((x - lane, y - lane), shops.SIDE + 2 * lane) for x, y in sorted(hers)]
        if self.fields and code not in (growth.APPLE_FARM, works.DAIRY_FARM):
            yard += [(field, self.table[growth.APPLE_FARM]["b"]) for field in self.fields]
        # until the game has set them it offers her the ground of the buildings she has ordered (layout.clear_of_sites)
        sites = [(order["place"], self.table[order["code"]]["b"]) for order in self.orders]
        if self.pile_next and code != STOCKPILE:
            # the place of her next stockpile block: like one that is ordered already, no door may open onto it either
            sites.append((self.pile_next, ground.STOCKPILE_SIDE))
        foes = self.foes if farm else []
        walled = self.mason.begun or (self.mason.small and not gives_way)
        if self.doors is None and not (ore or ring or sites or yard or foes or walled):
            return None
        # the doors of her workshops open onto the lane around their block, and that is all the room they need: with a
        # tile more for each of them no place for another stockpile block was left beside a finished block
        doors = self.other_doors if code == STOCKPILE else self.doors
        size, built = self.table[code]["b"], self.built
        if sites:
            doors = (doors or set()) | {
                layout.own_door(order["place"], self.table[order["code"]]["b"])
                for order in self.orders
                if order["code"] not in FARMS and order["code"] != STOCKPILE
            }
            built = list(built) + [(x, y, side) for (x, y), side in sites]

        def fits(place):
            if not layout.clear_of_sites(place, size, sites + yard):
                return False
            if ring and castle.reserved(place, size, *ring):
                return False
            if walled and self.mason.takes(place, size):
                return False
            # her farmers do not walk to an enemy's keep: no farm nearer to it than to her own
            way = layout.distance(place, self.home)
            if any(layout.distance(place, keep) < way for keep in foes):
                return False
            if ore and any(
                (x, y) in ore
                for x in range(place[0] - size, place[0] + 2 * size)
                for y in range(place[1] - size, place[1] + 2 * size)
            ):
                return False
            if doors is None:
                return True
            if not layout.clear_of_doors(place, size, doors):
                return False
            return farm or code == STOCKPILE or layout.door_is_free(place, size, built)

        return fits

    def stands(self, view, order):
        """Whether the building of an order stands. The list of this view tells: one of its kind has its corner on
        the tile it was ordered for (layout.corners). The list is read some ticks after the view: a building of those
        ticks is on it while the view still counts the wood it took, so the view has to count as many as the list -
        unless the order's time is over. Without a list the view's own count tells: as many of the kind as there
        were to be with this one."""
        seen = view["buildings"].get("%d:%d" % (self.slot, self.types[order["code"]]), 0)
        if self.corners is None:
            return seen >= order["count"]
        listed = self.corners.get(self.types[order["code"]], ())
        return order["place"] in listed and (seen >= len(listed) or self.overdue(view, order))

    def overdue(self, view, order):
        """Whether an order has waited longer than an order may stay open (selfaware.limits) - from the tick at which
        the game took it."""
        given = order.get("given", order["tick"])
        return self.order_ticks is not None and view["tick"] - given > self.order_ticks

    def given(self, tick):
        """The tick at which the game took her last order, as the bridge named it - or the view's, where it named none.
        Her questions about places take time: in Daniel's matches of 25.12.2026 181 of 830 build orders reached the
        game more than 30 ticks after the view she had decided at (DD-Berichte/SAI/belege/2026-12-25_eroeffnung/
        befehl_nach_dem_blick.txt), and a go of several buildings asks for more."""
        return max(tick, self.hands.tick or 0)

    def settle_builds(self, view):
        """Her orders that wait for the eye, before anything else is reckoned at this view: those that stand, and
        those that did not come about."""
        tick, came = view["tick"], []
        for order in list(self.orders):
            if self.stands(view, order):
                came.append(order)
                self.came_of(tick, order, "confirmed")
                self.not_come.pop(order["code"], None)
                self.orders.remove(order)
            elif self.overdue(view, order):
                self.say(
                    "Takt %d: %s bei (%d,%d) ist nicht entstanden. Nächster Platz."
                    % ((tick, self.name(order["code"])) + order["place"])
                )
                self.came_of(tick, order, "not_built")
                self.came_to_nothing(tick, order["code"])
                self.leave_out(order["code"], order["place"])
                self.forget(order)
        if len(came) == 1:
            self.say(
                "Takt %d: %s steht (bestätigt, Befehl war bei Takt %d)."
                % (tick, self.name(came[0]["code"]), came[0]["tick"])
            )
        elif came:
            first, last = came[0]["tick"], came[-1]["tick"]
            when = "Takt %d" % first if first == last else "Takt %d bis %d" % (first, last)
            self.say(
                "Takt %d: %s stehen (bestätigt, Befehle von %s)."
                % (tick, self.named([order["code"] for order in came]), when)
            )

    def forget(self, order):
        """An order she gives up: it took no wood. A hut that never came cuts no tree (woods goes by the huts that
        stand and those on order), and a first farm that never came begins no group (orchard)."""
        tok = order.pop("_ledger_token", None)
        if tok is not None and getattr(self, "ledger", None) is not None:
            self.ledger.release(tok)
        self.orders.remove(order)
        self.wood_built = max(0, self.wood_built - self.cost[order["code"]])

    def count_in(self, picture, s, code):
        """The numbers of her brain as they are with this building standing: one more of it, its workplaces open, the
        room it gives - and what it costs taken off the store (`picture`, in place)."""
        price = self.price[code]
        self._deduct_materials(
            picture,
            wood=self.cost[code],
            stone=price.get("stone", 0),
            iron=price.get("iron", 0),
            pitch=price.get("pitch", 0),
            gold=price.get("gold", 0),
        )
        return dict(growth.counted_in(s, code), wood=picture["wood"])

    def build(self, view, picture):
        """Everything her own wood pays for at this view, ordered in one go - each building counted as standing when
        she looks for the next one, like the orders of hers the eye has not shown yet. Where the wood ends she buys
        what the next ones lack (stock_up). The code names of what she has ordered.
        Until 25.12.2026 one building at a time, and none before the eye had shown the last: 8 to 16 by tick 1000 in
        Daniel's three matches of that noon, with up to 2000 gold in her store."""
        s = economy.counted(picture, view, self.slot, self.types)
        # a need for fighters that is open comes before a new workplace: the peasants she has just asked the post
        # for are not free (the second checker's P1, team probe 14)
        s["peasants"] = max(0, s["peasants"] - self.mustered)
        # what her workshops fetch in a game week stays in her stockpile: until 26.12.2026 her builds took every piece,
        # and at 4 to 20 of 100 looks her poleturners found none (belege/2026-12-26_werkstaetten/warum_so_wenig.txt)
        self.held_back = min(picture["wood"], self.shop_wood(economy.WEEK_TICKS))
        picture["wood"] -= self.held_back
        s["wood"] = picture["wood"] if self.held_back else s["wood"]
        try:
            return self.build_with(view, picture, s)
        finally:
            picture["wood"] += self.held_back
            self.held_back = 0

    def build_with(self, view, picture, s):
        """The go itself (build), with the wood and the numbers named."""
        tick = view["tick"]
        for order in self.orders:
            s = self.count_in(picture, s, order["code"])
        self.opening = self.next_of_opening(s, tick, picture) is not None
        self.back = self.held_up(picture, s, tick)
        self.castle_gold = self.castle_wants(picture, s, tick)
        led = getattr(self, "ledger", None)
        if led is not None:
            led.begin_look(
                tick,
                gold=float(picture.get("gold", 0) or 0),
                stone=float(self._material_stock(picture, "stone", works.STONE) or 0),
                wood=float(picture.get("wood", 0) or 0),
                peasants=max(0, int(s.get("peasants", 0) or 0)),
            )
        go, searches = [], 0  # [(order, her numbers at that moment, the spot, the choice)]
        try:
            while searches < SEARCHES:
                # she builds what she would build with all the wood her gold can buy at her market
                code, chosen, begins = self.next_wish(picture, s, tick)
                if code is not None and self.cost[code] > picture["wood"]:
                    pays = self.pays_back(code, chosen, picture) is not None
                    # nothing is bought into a stockpile she is about to tear down
                    empties = self.move is not None and self.move["empties"]
                    bought = pays and not empties and self.stock_up(view, picture, s)
                    if bought is None:
                        # a building on her list has no place: she plans again without it
                        searches += 1
                        continue
                    if bought:
                        break
                    # not worth buying for, or no wood to be had: what her own wood allows
                    code, chosen, begins = self.wish(picture, s, tick)
                if code is None:
                    break
                if self.missing_materials(picture, code):
                    if self.place_for(tick, code, s, chosen) is None:
                        searches += 1
                        continue
                    self.buy_materials(view, picture, code)
                    break
                found = self.placed(tick, code, s, chosen, begins)
                if found is None:
                    searches += 1
                    continue
                order_obj = found[0]
                p_info = self.price.get(code) or {}
                c_wood = float(self.cost.get(code, p_info.get("wood", 0)) or 0)
                c_stone = float(p_info.get("stone", 0) or 0)
                c_gold = float(p_info.get("gold", 0) or 0)
                if led is not None and (c_gold > 0.0 or c_wood > 0.0 or c_stone > 0.0):
                    tok = led.reserve(
                        "economy",
                        gold=c_gold,
                        wood=c_wood,
                        stone=c_stone,
                        allow_below_defense_chest=True,
                        label=f"build:{code}",
                    )
                    if tok is None:
                        self.forget(order_obj)
                        break
                    order_obj["_ledger_token"] = tok
                go.append(found)
                s = self.count_in(picture, s, code)
        except hands.NoAnswer:
            # the channel is silent, and nothing of this go has been sent
            for order, *_rest in go:
                self.forget(order)
            raise
        return self.send_off(tick, go)

    def placed(self, tick, code, s, chosen, begins):
        """The next building of a go with its place: (order, `s`, the spot it was looked for around, `chosen`), the order
        noted as open - or None when the game has no place for it."""
        found = self.place_for(tick, code, s, chosen)
        if found is None:
            return None
        place, around = found
        # the order is noted before it is sent: if the channel fails after the game took the command, no second one
        # goes out - and the next building of this go keeps off its ground
        order = {"code": code, "place": place, "tick": tick, "count": s["have"].get(code, 0) + 1}
        self.orders.append(order)
        self.wood_built += self.cost[
            code
        ]  # also when the bridge does not say whether the game took it
        if begins:
            self.group_first = place
        if chosen and chosen[2] == "trial":
            self.trial_month = tick // economy.MONTH_TICKS
        source = works.ALL_WORKS.get(code, {}).get("from")
        if source is not None:
            # the pile this workshop takes from has one more taker: whether it still grows, her next month end tells
            self.fed.add(source)
            self.piled.discard(source)
        return order, s, around, chosen

    def place_for(self, tick, code, s, chosen):
        """(the place the game has for this building, the spot it was looked for around - of a hut its tree), or None
        when there is none: then she passes it over - the building, the tree or the well's spot."""
        if code in IN_BLOCKS and chosen:
            return self.block_place(tick, code, s, chosen)
        around = self.home
        try:
            place, around = self.nearest_place(tick, code)
        except hands.NoAnswer:
            if code not in self.unanswered:
                self.unanswered.add(code)
                raise  # her next look asks again
            # twice in a row: what she wants next must not wait for this one
            self.unanswered.discard(code)
            self.no_place.add(code)
            self.full.add(code)
            self.say(
                "Takt %d: Die Platzsuche für %s blieb zweimal ohne Antwort. Sie fragt im nächsten Monat wieder danach."
                % (tick, self.name(code))
            )
            self.decided(tick, code, s, around, None, "no_answer", chosen)
            return None
        self.unanswered.discard(code)
        if place is None and code == growth.HUT and around != self.home:
            # no place is left at the best trees (hut_place): her next hut goes to another one
            self.decided(tick, code, s, around, None, "tree_full", chosen)
            return None
        if place is None and code == economy.WELL and around != self.home:
            # no place for a well within its reach of this building: she passes the building over this month
            self.dry.add(around)
            self.decided(tick, code, s, around, None, "no_place", chosen)
            return None
        if place is None:
            self.no_place.add(code)
            self.full.add(code)
            if code not in self.no_place_said:
                self.no_place_said.add(code)
                further = "weiteren " if s["have"].get(code) else ""
                self.say(
                    "Takt %d: Das Spiel bietet im Umkreis von %d Feldern keinen %sfreien Platz für %s. Sie fragt "
                    "jeden Monat wieder danach." % (tick, self.reach, further, self.name(code))
                )
            self.decided(tick, code, s, around, None, "no_place", chosen)
            return None
        return place, around

    def nearest_place(self, tick, code):
        """(the place the game has for this building, None without one; the spot it was looked for around)."""
        around = self.site(code)
        if code == growth.HUT and around != self.home:
            # a hut stands at a tree or not at all
            return self.hut_place() or (None, around)
        reach = self.reach
        if code == economy.WELL:
            # a well farther from its building than its reach covers nothing there: the next one was
            # ordered at once, 20 wells in one game month for one hut (the sixth checker's T8)
            reach = min(reach, layout.WELL_REACH)
        if code == STOCKPILE:
            reach = self.pile_reach(around)
        fits = self.allowed(code)
        place = self.hands.place(self.table[code], around, self.bad, reach, fits, self.known_places)
        if place is None and code == growth.APPLE_FARM:
            place = self.far_field(tick, around, fits)
        if place is None and self.mason.small and self.mason.ring and not self.mason.begun:
            # what finds no place but on the ground of the ring she has only planned gets it: her castle comes first, and the ring is
            # planned anew around it (mason.outgrown)
            fits = self.allowed(code, gives_way=True)
            place = self.hands.place(
                self.table[code], around, self.bad, reach, fits, self.known_places
            )
        return place, around

    def far_field(self, tick, around, fits):
        """The nearest place for an apple farm on her own land beyond the circle she searches month by month, or None: nearer to her
        keep than to any other one, an ally's, too. That circle ends at the nearest other castle. On Green Haven place 3 had
        room for five farms in it, and for as many again on the rest of its land (belege/2026-12-25_eroeffnung/farmen_nach_reichweite.txt); a farm 40 to 54 tiles off
        still brings half of what one beside the granary does, and costs five pieces of wood (aepfel_je_entfernung.txt). The game
        stands still while it answers for all of that land, about half a second: she asks once, and again a year later."""
        farm = self.table[growth.APPLE_FARM]
        if self.outlying_at is None or tick - self.outlying_at >= ASKED_AGAIN:
            self.outlying_at = tick
            others = [tile for place, tile in self.castles.items() if place != self.slot]
            reach = hands.own_land(self.home, others)
            if reach <= self.reach:
                return None
            try:
                low, rows = self.hands.free_ground(
                    self.read_file, farm, farm["b"], self.home, reach
                )
            except hands.NoAnswer:
                return None
            free = [
                (low[0] + i, low[1] + j)
                for j, row in enumerate(rows)
                for i, sign in enumerate(row)
                if sign == "+"
            ]
            hers = [
                place
                for place in free
                if hands.distance(place, around) > self.reach
                and all(
                    hands.distance(place, self.home) < hands.distance(place, other)
                    for other in others
                )
            ]
            self.outlying = ground.laid(around, hers, len(hers))
        while self.outlying:
            place = self.outlying[0]
            if place not in self.bad and (fits is None or fits(place)):
                if self.hands.place(farm, place, (), 0) == place:
                    return place  # it stays on the list until something stands there: she may only be looking (look_ahead)
            self.outlying.pop(0)
        return None

    def block_place(self, tick, code, s, chosen):
        """The place of a workshop or of the armoury: the one her blocks name (shop_place), when the game agrees - else
        that place is left out until the next game month. No door rule: her blocks keep the lanes (ai/brain/shops.py)."""
        ware = chosen[1]
        place, _clear = self.shop_place(code, ware)
        if place is None:
            return None
        if self.hands.place(self.table[code], place, (), 0) is None:
            self.shop_refused.add(place)
            self.decided(tick, code, s, place, None, "no_place", chosen)
            return None
        if code in WORKSHOPS:
            self.place_gold[place] = self.shop_gold(ware, place)
        return place, place

    def send_off(self, tick, go):
        """The orders of a go into the game, in one list. The code names of those it took."""
        if self.stopped or not go:
            for order, *_rest in go:
                self.forget(order)
            return []
        codes = [order["code"] for order, *_rest in go]
        try:
            answers = self.hands.build_all(
                [(self.table[o["code"]], o["place"]) for o, *_rest in go]
            )
        except hands.NotStamped:
            for order, s, around, chosen in go:
                self.decided(tick, order["code"], s, around, order["place"], "not_stamped", chosen)
            self.halt(tick, "Der Bauauftrag für %s" % self.named(codes))
            return []
        built, given = [], self.given(tick)
        for (order, s, around, chosen), taken in zip(go, answers, strict=True):
            code, place = order["code"], order["place"]
            order["given"] = given
            if not taken:
                self.say(
                    "Takt %d: Das Spiel hat den Bauauftrag für %s bei (%d,%d) nicht angenommen. Nächster Platz."
                    % ((tick, self.name(code)) + place)
                )
                self.decided(tick, code, s, around, place, "refused", chosen)
                self.came_to_nothing(tick, code)
                self.leave_out(code, place)
                self.forget(order)
                if chosen and chosen[2] == "trial":
                    self.trial_month = None  # no trial has begun
                continue
            self.decided(tick, code, s, around, place, "queued", chosen)
            cost, wood = self.price[code], (self.prices or {}).get(works.WOOD, 0)
            self.pays(tick, cost["gold"] + cost["wood"] * wood)
            built.append(code)
            self.say(
                "Takt %d: baut %s bei (%d,%d). Zweck: %s. Holz %d, Bauern am Feuer %d, unbesetzte Arbeitsplätze "
                "%d, Bevölkerung %d von %d."
                % (
                    tick,
                    self.name(code),
                    place[0],
                    place[1],
                    self.what_for(code, chosen, place),
                    s["wood"],
                    s["peasants"],
                    s["open_jobs"],
                    s["population"],
                    s["housing"],
                )
            )
        return built


class Seats:
    """Every place her program plays in the match that runs (Daniel 24.12.2026: he and SamurAI against a team that
    "hat auch eine samurai"): one Player for each place that shows SamurAI - each deciding for itself, with a record of
    its own - or one Player for the place Daniel named with --slot. Where no place shows SamurAI and none was named,
    one Player looks for her place as before (the match's record, else she says that she finds none).
    `also` are places she plays as well, whoever sits there (--also: the human's place in a probe match).
    `make(place, how, say)` builds a Player; `say` prints a line for Daniel. `fresh()` gives what the eye shows by now, or
    None: with it she looks at the fighters of all her places while one of them is at work on its castle (glance)."""

    def __init__(
        self, make, say, slot=None, also=(), fresh=None, clock=time.perf_counter, press=None
    ):
        self.make, self.say, self.slot, self.also = make, say, slot, tuple(also)
        self.press = press  # her quick hand
        self.press_said = None  # what last went wrong with it
        self.fresh, self.clock, self.glancing, self.next_glance = fresh, clock, False, None
        # place -> Player; None: the one that looks for her place. One stands ready from the start: for the place Daniel
        # named, else the one that looks for her place - until a match shows where SamurAI sits
        self.players = {}
        # place -> the enemy buildings its slaves go at: one list for all of her places, so that no two of them go at
        # the same one (Daniel 25.12.2026 saw several of them go at one house: nobody knew what was taken already)
        self.board = {}
        self.fronts = {}  # place -> what the others have to know of its assassins (strike.Front)
        self.roads = roads.Roads()  # and one map of ways for all of them (ai/brain/roads.py)
        self.seat(slot, "told")
        self.named = None  # the match for which she has said which places she plays
        self.trouble = {}  # place -> the trouble last said for it, so that the same line does not come at every view

    def seat(self, place, how):
        """A Player for a place, with the list all her places share."""
        self.players[place] = self.make(place, how, self.voice(place))
        self.players[place].board, self.players[place].roads = self.board, self.roads
        self.players[place].fronts = self.fronts
        self.players[place].between = self.glance
        self.players[place].press = self.press

    def hear_press(self, view):
        """What has become of her quick hand since her last view: a command of it that went in without her stamp stops all her
        places, any other trouble is said - once, not at every view."""
        if self.press is None:
            return
        if self.press.unstamped:
            for player in self.players.values():
                player.halt(view.get("tick", 0), "Ein wiederholter Befehl an ihre Männer")
        trouble, self.press.trouble = self.press.trouble, None
        if trouble and trouble != self.press_said:
            self.press_said = trouble
            self.say(
                "Takt %s: Ihre schnelle Hand kam nicht durch (%s). Sie versucht es nach dem nächsten Blick wieder."
                % (view.get("tick"), trouble)
            )

    def glance(self):
        """Between two questions one of her places puts to the game about its castle: the fighters of every place that were
        led long enough ago are looked at again (Player.glance). Her castle gets at least as much time as these looks took:
        in a fast game with many men out, the work of a game month would never end otherwise. While men of hers go at an
        enemy's lord it gets less (IN_A_STORM): there every look counts, and that is soon over. When one of her places
        has stopped, the one at work sends nothing more (step)."""
        began = self.clock()
        if self.glancing or not self.fresh or (self.next_glance or began) > began:
            return
        self.glancing = True
        try:
            for place, player in self.players.items():
                view = self.fresh()
                if view is None:
                    return
                try:
                    player.glance(view)
                except hands.NotStamped:
                    player.halt(view["tick"], "Ein Befehl")
                except Exception as error:
                    self.troubled(place, view, error)
                if player.stopped:
                    raise hands.NotStamped("place %s" % place)
        finally:
            self.glancing, now = False, self.clock()
            storms = any(front.storms for front in self.fronts.values())
            self.next_glance = now + (now - began) * (IN_A_STORM if storms else 1)

    def troubled(self, place, view, error):
        """One place's trouble must not stop the others: said once, not at every view."""
        text = "%s: %s" % (type(error).__name__, error)
        if self.trouble.get(place) != text:
            self.trouble[place] = text
            self.voice(place)(
                "Takt %s: Das ging nicht (%s). SamurAI versucht es mit den nächsten Ansichten wieder."
                % (view.get("tick"), text)
            )

    def places(self, view):
        """The places she plays in the match this view shows."""
        if self.slot is not None:
            return [self.slot]
        players = view.get("players") or []
        shown = {p["slot"] for p in players if p.get("current_ai") == HER_COMPUTER}
        return sorted(shown | set(self.also)) or [None]

    def voice(self, place):
        """What a Player says goes out with her place in front as soon as she plays more than one."""

        def say(text):
            several = place is not None and len(self.players) > 1
            self.say("Platz %d: %s" % (place, text) if several else text)

        return say

    def step(self, view):
        self.hear_press(view)
        if (
            view.get("view") != MATCH_VIEW
        ):  # a menu, the lobby, or an eye that does not name the screen
            for player in self.players.values():
                player.step(view)
            return
        wanted = self.places(view)
        for place in [place for place in self.players if place not in wanted]:
            self.players.pop(place).leave()
        for place in wanted:
            if place not in self.players:
                how = "told" if self.slot is not None or place in self.also else "shown"
                self.seat(place, how)
        self.name_places(view, wanted)
        for turn, place in enumerate(wanted):
            if turn and self.fresh:
                # the game has run on while she was at work for the place before
                now = self.fresh()
                if now is None or any(now.get(n) != view.get(n) for n in ("view", "seed", "map")):
                    break  # what has become of the match her next view tells
                view = now
            try:
                self.players[place].step(view)
                self.trouble.pop(place, None)
            except Exception as error:
                self.troubled(place, view, error)
            # a command without her stamp may have been any place's (the bridge stamps an order for units a tick or more
            # after it took it): when one place has stopped for that, they all stop
            if self.players[place].stopped:
                for player in self.players.values():
                    player.halt(view.get("tick", 0), "Ein Befehl eines ihrer Plätze")
                break

    def name_places(self, view, wanted):
        """Once per match, when she plays more than one place: which ones, and who is on whose side."""
        match = (view.get("seed"), view.get("map"))
        if len(wanted) < 2 or self.named == match:
            return
        self.named = match
        line = "In diesem Gefecht spiele ich die Plätze %s." % " und ".join(
            [", ".join(str(p) for p in wanted[:-1]), str(wanted[-1])]
        )
        sides = allies(view)
        if sides:
            parts = []
            for place in wanted:
                mates = [str(p) for p in sides.get(place, [])]
                if mates:
                    parts.append("Platz %d ist im Team mit Platz %s" % (place, " und ".join(mates)))
                else:
                    parts.append("Platz %d spielt allein" % place)
            line += " " + "; ".join(parts) + "."
        self.say(line)

    def closing(self):
        for player in self.players.values():
            player.closing()


def learn(paths, say):
    """What these matches teach goes into her memory (ai/record/memory.py). It never keeps her from ending."""
    for path in paths:
        try:
            found = taught.read(path)
            taught.keep(found, LEARNED)
        except Exception as error:
            say(
                "Aus der Partie %s konnte ich nichts lernen (%s: %s)."
                % (os.path.basename(path), type(error).__name__, error)
            )
            continue
        for match in found:
            say(taught.tell(match))


def allies(view):
    """{place: [the other places on its side]} for every place that holds a keep, from the team numbers the eye shows
    (players with the same number are allies - the game's own test). Empty when the eye does not show teams."""
    held = set()
    for key, number in view["buildings"].items():
        owner, kind = (int(part) for part in key.split(":"))
        if kind in KEEPS and number > 0:
            held.add(owner)
    teams = {
        p["slot"]: p["team"] for p in view.get("players") or [] if "team" in p and p["slot"] in held
    }
    return {
        place: sorted(p for p in teams if p != place and teams[p] == team)
        for place, team in teams.items()
    }


A_SECOND = 1000  # milliseconds
WAIT_OBJECT_0 = (
    0  # source: WinBase.h WAIT_OBJECT_0 - what a wait answers for a process that has ended
)


def ended(k32, process):
    """True when the game's process has ended. Asked before every command of hers: a command into a game that is gone
    waits for its answer as long as the command channel allows. Measured 24.12.2026 (team probe 5): the game was
    closed while she played three places, and her program went on for minutes - every command of every place waited
    20 seconds and was said to have failed."""
    if not process:
        return False
    k32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    return k32.WaitForSingleObject(process, 0) == WAIT_OBJECT_0


def only_one(name):
    """A named lock of Windows. None when another SamurAI already holds it - two of them would both build for her place."""
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateMutexW.restype = wintypes.HANDLE
    k32.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
    handle = k32.CreateMutexW(None, False, name)
    return None if ctypes.get_last_error() == ALREADY_EXISTS else handle


def whole_view(text):
    """The view in the text of the eye's file, or None while the eye is in the middle of writing it: a view has the same number at its
    beginning and at its end (ai/eye/eye.lua, write)."""
    try:
        view = json.loads(text.decode("utf-8"))
    except ValueError:
        return None
    if isinstance(view, dict) and view.get("write") != view.get("written"):
        return None
    # the eye writes an empty table as a list (Lua knows one kind of table): on 24.12.2026 a view of tick 23 with four
    # castles and no unit counted yet stopped her for that view ("'list' object has no attribute 'get'")
    for table in ("units", "buildings"):
        if isinstance(view, dict) and not isinstance(view.get(table), dict):
            view[table] = {}
    return view


class Eye:
    """The eye's file for her brain and her quick hand together. It stays open: opening a file the game has just written is dear
    (belege/2026-12-26_raubzug/datei_dauer.txt), and between two questions her brain looks at it for every place of hers."""

    def __init__(self, path):
        self.path, self.reading, self.files = path, threading.Lock(), Rewritten()
        self.known, self.shown = None, (None, None)

    def look(self):
        """(view, written): what the eye shows and the time stamp of its file; (None, None) when there is no whole view. A view is taken apart once: its text tells whether it is another one, for each has
        its number in it. The file's time stamp alone does not - two views can be written within one step of the clock behind it."""
        with self.reading:
            try:
                written = os.stat(self.path).st_mtime_ns
                text = self.files.read(self.path)
            except OSError:  # no file yet
                return None, None
            if self.known != (text, written):
                view = whole_view(text)
                self.known, self.shown = (
                    (text, written),
                    (None, None) if view is None else (view, written),
                )
            return self.shown


def watch_eye(k32, handle, look):
    """A call for her quick hand: it sleeps until something has been written in the folder `handle` watches - a second at most, so that it
    sees when it is over -, and gives what the eye shows then, or None. `look` is Eye.look."""

    def shown():
        k32.WaitForSingleObject(handle, A_SECOND)
        k32.FindNextChangeNotification(handle)
        return look()[0]

    return shown


def mark(view, written):
    """What tells one view of the eye from another: the moment its file was written, and its tick, map and screen.

    A view is new when the eye wrote its file again - also with the same tick, map and screen. That is a saved game
    loaded at the tick the last view stood at. Measured on the laptop on 23.12.2026 (pruefe_probelauf_laptop.txt, steps 8
    and 9): she had attached to a match held at tick 318, the save was loaded twice, the eye wrote tick 318 on the match
    screen again each time, and she took it for the view she already knew and said nothing. The eye's own number of the
    view, its tick, map and screen are in the mark because the file's time can be too coarse to tell two writes apart."""
    return (written, view.get("write"), view["tick"], view.get("map"), view.get("view"))


def refresh_eye(bridge):
    """Put the repo's eye.lua next to the bridge if the one there differs. True when it was replaced. The game loads the
    file once, so this helps only before the game starts."""
    source = os.path.join(HERE, "eye", "eye.lua")
    target = os.path.join(bridge, "eye.lua")
    new = io.open(source, "rb").read()
    try:
        old = io.open(target, "rb").read()
    except OSError:
        old = None
    if old == new:
        return False
    with io.open(target, "wb") as f:
        f.write(new)
    return True


# one at a time: a question to the game, whichever of her two threads asks it, and a line for Daniel - while a question is on its way what
# the command channel prints goes into its log (main, send)
SAYING = threading.Lock()


def say(text):
    line = "%s  %s" % (datetime.datetime.now().strftime("%d.%m.%Y %H:%M:%S"), text)
    with SAYING:
        print(line, flush=True)
        try:
            os.makedirs(os.path.dirname(LOG), exist_ok=True)
            with io.open(LOG, "a", encoding="utf-8") as f:
                f.write(line + "\n")
        except OSError:
            pass


def game_trouble(bridge):
    """What keeps her from playing in this game, as lines for Daniel; none when its bridge fits. Looked at before she
    starts or changes anything there (#371)."""
    try:
        with io.open(os.path.join(bridge, "logik.lua"), encoding="utf-8", errors="replace") as f:
            text = f.read()
    except OSError:
        return [
            "In diesem Spielordner liegt keine Brücke (%s fehlt). Ich spiele hier nicht."
            % os.path.join(bridge, "logik.lua")
        ]
    lines = [
        "Dieses Spiel versteht den Befehl „%s“ nicht. Ich spiele hier nicht." % word
        for word in hands.unknown_commands(text)
    ]
    if not hands.loads_eye(text):
        lines.append(
            "Die Brücke dieses Spiels lädt das Auge nicht (ai/eye/install.py baut es ein). Ich spiele hier nicht."
        )
    return lines


def fills_moats(bridge):
    """Whether the bridge of this game knows the order for slaves to fill in a moat (hands.fills_moats)."""
    try:
        with io.open(os.path.join(bridge, "logik.lua"), encoding="utf-8", errors="replace") as f:
            return hands.fills_moats(f.read())
    except OSError:
        return False


def seat_order(slot, also=()):
    """Which seats the eye in the game keeps hers (ai/eye/eye.lua, keep_seats): the place Daniel named, whichever
    computer player sits there; else every place of her own kind, and the places she plays as well."""
    if slot is not None:
        return "%d:*" % slot
    return " ".join(["*:%d" % HER_COMPUTER] + ["%d:*" % place for place in also])


def hold_seats(bridge, slot, also=()):
    """Write the order for the eye and keep the file open for as long as this program runs; returns what to hand to
    release_seats (a list with the open file's number). Others may read the file, nobody else may write it: by that the
    eye tells an order of a starter that runs from one left over by a starter that was closed or died - Windows gives the
    file free when this program ends, however it ends. An order nobody holds is not followed, so no built-in computer
    player is silenced by an old file."""
    import msvcrt

    path = os.path.join(bridge, SEATS)
    k32 = kernel()
    access = GENERIC_READ | GENERIC_WRITE
    handle = k32.CreateFileW(path, access, SHARE_READ, None, CREATE_ALWAYS, 0, None)
    if handle in (None, ctypes.c_void_p(-1).value):  # WinBase.h INVALID_HANDLE_VALUE
        raise ctypes.WinError(ctypes.get_last_error())
    number = msvcrt.open_osfhandle(handle, 0)
    os.write(number, seat_order(slot, also).encode("ascii"))
    return [number]


def release_seats(held, bridge):
    """She is gone: the order ends. Safe to call twice - the file's number is taken out of `held` at the first call, so
    a second one cannot close whatever file got that number since."""
    if not held:
        return
    number = held.pop()
    for end in (lambda: os.close(number), lambda: os.remove(os.path.join(bridge, SEATS))):
        try:
            end()
        except OSError:
            pass


def drop_seat(held, bridge, others):
    """One of her places gives up while she goes on playing others: the order for the eye is written anew and
    names the others, each by its number - the order "every place of her kind" would hold the place that gave up
    too, and the eye would hand it back to her at every view (the second checker's P16). With no other place the
    order ends."""
    if not held or not others:
        release_seats(held, bridge)
        return
    os.lseek(held[0], 0, os.SEEK_SET)
    os.truncate(held[0], 0)
    os.write(held[0], " ".join("%d:*" % place for place in sorted(others)).encode("ascii"))


def _normalize_prior_key(game, rules=None):
    """Resolve a balance-qualified prior key via `economy.canonical_prior_key` while preserving
    exact custom test keys (e.g. 'vanilla:0', 'vanilla:1', 'liga:2') on Vanilla."""
    if rules is not None:
        bal_fp = corpus.balance_fingerprint(rules)
        if bal_fp != _VANILLA_BALANCE_FP:
            return economy.canonical_prior_key(rules, instance_name=game)
        if game is None:
            return _VANILLA_CANONICAL_KEY
    if game is None:
        return _VANILLA_CANONICAL_KEY
    raw = str(game).strip()
    if raw in (
        "vanilla",
        _VANILLA_CANONICAL_KEY,
        f"{_VANILLA_PHYSICS_FP}:{_VANILLA_BALANCE_FP}",
    ):
        return _VANILLA_CANONICAL_KEY
    if ":" in raw:
        left, right = raw.split(":", 1)
        left_l = left.strip().lower()
        right_s = right.strip()
        if right_s.isdigit() and int(right_s) in economy.VANILLA_EXE_BYTES:
            if "ascension" in left_l:
                return "ascension:unprobed"
            return _VANILLA_CANONICAL_KEY
        if right_s == _VANILLA_BALANCE_FP and "ascension" not in left_l:
            return _VANILLA_CANONICAL_KEY
    return raw


def _row_matches_prior(row, game, rules=None):
    """True when a `worths.jsonl` experience/lesson row belongs to `(game, rules)` without mixing
    Vanilla and modded/Ascension balances even on the same Steam executable."""
    row_game = row.get("game")
    row_fp = row.get("balance_fingerprint")
    target_key = _normalize_prior_key(game, rules=rules)
    target_fp = corpus.balance_fingerprint(rules) if rules is not None else None

    if target_fp is not None and target_fp != _VANILLA_BALANCE_FP:
        if row_fp is not None:
            return str(row_fp) == target_fp
        return isinstance(row_game, str) and (
            row_game == game or row_game == target_key or row_game.endswith(f":{target_fp}")
        )

    if row_fp is not None and str(row_fp) != _VANILLA_BALANCE_FP:
        return False

    if target_key == _VANILLA_CANONICAL_KEY:
        row_key = _normalize_prior_key(row_game)
        return row_key == _VANILLA_CANONICAL_KEY

    if target_key.startswith(("ascension:", "mod:")):
        row_key = _normalize_prior_key(row_game)
        return row_key == target_key

    return row_game == game


def experience(path, game, *, rules=None):
    """({ware: the gold a worker of its chain brought in a month - the mean of every month end she has written
    down for this game/balance}, how many month ends), from the file of her month ends. Nothing without the file."""
    try:
        with io.open(path, encoding="utf-8") as f:
            lines = f.read().splitlines()
    except (OSError, TypeError):
        return {}, 0
    wares = {name: ware for ware, name in works.ALL_NAMES.items()}
    sums, months = {}, 0
    for line in lines:
        try:
            row = json.loads(line)
        except ValueError:
            continue  # a line a closed program left half written
        if not _row_matches_prior(row, game, rules=rules) or row.get("books") != BOOKS:
            continue  # another game/balance - or other books: a month end from before her stockpile grew (BOOKS)
        months += 1
        for name, gold in row.get("worth", {}).items():
            if name in wares:
                total, counted = sums.get(wares[name], (0, 0))
                sums[wares[name]] = (total + gold, counted + 1)
    return {ware: total / counted for ware, (total, counted) in sums.items()}, months


def lessons(path, game, *, rules=None):
    """What the storms on lords of her earlier matches of this game/balance cost: so many times the losses she had
    reckoned, each of them (Player.storms_out, aims.Aims.learn). Only as she reckons today (aims.RECKONING) and
    strictly isolated by balance fingerprint. Nothing without the file."""
    try:
        with io.open(path, encoding="utf-8") as f:
            lines = f.read().splitlines()
    except (OSError, TypeError):
        return []
    found = []
    for line in lines:
        try:
            row = json.loads(line)
        except ValueError:
            continue  # a line a closed program left half written
        as_today = row.get("reckoning") == army.strike.aims.RECKONING
        if _row_matches_prior(row, game, rules=rules) and row.get("storm") is not None and as_today:
            found.append(row["storm"])
    return found


def remember(path, row):
    """One month end, or what a storm on a lord has taught her, into the file of her experience. Without a file (a Player in
    a test) nothing; a file that cannot be written costs her this experience, not the match."""
    if path is None:
        return
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with io.open(path, "a+b") as lines:
            lines.seek(0, os.SEEK_END)
            torn = False
            if lines.tell():  # a line a closed program left half written must not swallow this one
                lines.seek(-1, os.SEEK_END)
                torn = lines.read(1) != b"\n"
            text = ("\n" if torn else "") + json.dumps(row, sort_keys=True) + "\n"
            lines.write(text.encode("ascii"))
    except OSError:
        pass


def retools(path):
    """Whether her selection file switches the crossbows on ("retool_fletchers": true). Off for a file that cannot
    be read or does not say so."""
    try:
        return json.load(io.open(path, encoding="utf-8")).get("retool_fletchers") is True
    except (OSError, ValueError, AttributeError):
        return False


def told(path, game, *, rules=None):
    """{ware: the gold a worker of its chain brings in a month} as measured for this game/balance before
    (ai/catalog/worths.json). Unifies all Vanilla 1.41 aliases (`hillclimb-vanilla:8376320`, `steam:8376320`,
    `vanilla:8383664`) via `economy.resolve_prior_entry` while isolating Ascension/modded balances."""
    try:
        with io.open(path, encoding="utf-8") as f:
            entries = json.load(f)["measured"]
    except (OSError, ValueError, KeyError):
        return {}
    norm = _normalize_prior_key(game, rules=rules)
    if (
        rules is not None
        or norm == _VANILLA_CANONICAL_KEY
        or norm.startswith(("ascension:", "mod:"))
    ):
        return economy.resolve_prior_entry(entries, rules=rules, instance_name=game)
    wares = {name: ware for ware, name in works.ALL_NAMES.items()}
    for entry in entries:
        if game == entry.get("game") or game in entry.get("same_code", ()):
            return {wares[name]: gold for name, gold in entry["worth"].items() if name in wares}
    return {}


def game_description(base):
    """What tells this game and its balance from another one, for the header of a record."""
    from selfaware.game.ucp import instanzen

    return record.describe_game(base, instanzen.eintrag()["name"])


def utc_now():
    return datetime.datetime.now(datetime.timezone.utc)


def new_id():
    return uuid.uuid4().hex


def commit():
    """The commit this starter runs from, or None when git does not say."""
    try:
        answer = subprocess.run(
            ["git", "-C", REPO, "rev-parse", "HEAD"], capture_output=True, text=True
        )
    except OSError:
        return None
    return answer.stdout.strip() or None


def main(argv):
    since = int(
        time.time()
    )  # what the game marks a match with is this clock's second (Player, `since`)
    if "--instance" in argv:  # the tool reads the instance from here at every call
        os.environ["SHC_INSTANZ"] = argv[argv.index("--instance") + 1]
    from selfaware import limits
    from selfaware.game.ucp import shc

    check = load("start_check", "tools", "windows", "start_check.py")
    k32, u32 = check.k32, check.u32
    base = check.folder()
    bridge = os.path.join(base, "ucp", "villagestudio")
    eye_file = os.path.join(bridge, "eye.json")
    slot = int(argv[argv.index("--slot") + 1]) if "--slot" in argv else None
    also, aside = (
        [int(argv[at + 1]) for at, word in enumerate(argv) if word == option]
        for option in ("--also", "--aside")
    )
    lock = only_one(shc.starter_lock_name())
    if lock is None:
        say("SamurAI läuft für dieses Spiel schon. Dieses Fenster kann zu.")
        try:  # keep the window open so that the line can be read; without a keyboard there is nothing to keep open
            if sys.stdin and sys.stdin.isatty():
                input("Eingabetaste schließt dieses Fenster. ")
        except EOFError:
            pass
        return 1
    say("SamurAI startet (Spielordner %s)." % base)
    unfit = game_trouble(bridge)
    if unfit:
        for line in unfit:
            say(line)
        return 1
    # before the game is started: the eye keeps her seat from the first tick of the first match, also a loaded one
    try:
        held, seat_kept = hold_seats(bridge, slot, also), True
    except OSError as error:
        held, seat_kept = [], False
        say(
            "Ich kann dem Auge im Spiel meine Plätze nicht nennen (%s). Es gäbe jeden Platz eines Computerspielers, den "
            "ich übernehme, sofort an ihn zurück. Ich spiele darum nur Plätze, auf denen kein Computerspieler sitzt."
            % error
        )
    atexit.register(release_seats, held, bridge)
    pid, proc = check.game_process(base)
    running = {"process": proc}  # the game's process as the loop below knows it, for send()
    if not proc and "--attach" not in argv:
        say("Das Spiel läuft noch nicht. Ich starte es.")
        if refresh_eye(bridge):
            say("Das Auge im Spielordner war älter als dieser Stand. Ich habe es erneuert.")
        try:
            # The one start of the game: past the intro, straight to its main menu. Until 29.12.2026 only the exe was started here,
            # and whoever opened the game with her saw the whole intro
            say(shc.start() + ".")
        except shc.Fehler as error:
            say("Das Spiel ist nicht bis ins Hauptmenü gekommen: %s" % error)
    names = building_names(say)

    lists = Rewritten()

    def read_file(name):
        """What the bridge has written into its folder abzug under this name."""
        text = lists.read(os.path.join(bridge, "abzug", name)).decode("utf-8")
        return text.replace("\r\n", "\n")

    os.makedirs(os.path.join(bridge, "abzug"), exist_ok=True)
    table, game, head = building_table(), game_description(base), commit()
    game_key = "%s:%s" % (game.get("instance"), game.get("exe_bytes"))
    learnt = lessons(os.path.join(MATCHES, EXPERIENCE), game_key)  # one list for all her places
    fills = fills_moats(bridge)

    def send(commands):
        """Through the command channel - but nothing into a game that has ended (ended() says why)."""
        if ended(k32, running["process"]):
            raise hands.NoAnswer("the game has ended")
        return shc.senden(commands)

    # as a partner: a look with shc beside her (pruefe, zustand) must not lock her out of the command channel
    channel = shc.share_channel()
    atexit.register(channel.freigeben)
    channel.OUT = io.open(COMMAND_LOG, "a", encoding="utf-8")  # what it notes about her commands
    asks = wire.Line(send)  # one line to the game for her brain and her quick hand

    def lord_lock(tick, units, place):
        """Daniel's rule of 11.10.2026 sits in the command channel (selfaware.execution.lordschutz): her own lord is taken out of
        every attack on another one. The lock acts only on lords it knows; the older controller told it every round, and so
        does she."""
        from selfaware.execution import lordschutz

        known = {u["nr"]: {"typ": u["type"], "besitzer": u["owner"]} for u in units}
        lordschutz.aktualisieren(tick, known, place)

    journals = []  # one for each place she has played since she was started

    def make(place, how, speak):
        """A Player for one place of the match, with the record of that place."""
        journals.append(record.Journal(MATCHES, game, utc_now, new_id, speak, head, seat=place))
        return Player(
            asks.ask,
            table,
            read_file,
            speak,
            names,
            getattr(limits, "BUILD_ORDER_TICKS", None),
            place,
            journal=journals[-1],
            since=since,
            snapshot_ticks=getattr(limits, "SNAPSHOT_TICKS", None),
            release=lambda: drop_seat(
                held, bridge, [p for p in player.players if p not in (None, place)]
            ),
            how=how,
            lock=lord_lock,
            seat_kept=seat_kept,
            experience=os.path.join(MATCHES, EXPERIENCE),
            game_key=game_key,
            known=told(PRIOR, game_key),
            learnt=learnt,
            retool=retools(SELECTION),
            aside=aside,
            fills=fills,
            ring_plans=mason.aside,
            probe_rules=True,
        )

    press, eye = hands.Press(asks.ride), Eye(eye_file)
    player = Seats(make, say, slot, also, fresh=lambda: eye.look()[0], press=press)
    stale, written = eye.look()
    # what lies in the file when she starts is not new: it can be the last view of an earlier game run. Everything the
    # eye writes from now on is new (mark) - also a view with the same tick, map and screen as this one. That holds for
    # a place Daniel named too: on 24.12.2026 she took such a view for the running match when started with --slot, and
    # sent her take-over into a game that was just starting (SAI_2026-12-24_probe_uebernahme-neu.txt, step 11).
    seen = mark(stale, written) if stale else None
    change = k32.FindFirstChangeNotificationW(base, True, check.FILE_NOTIFY)
    if change in (None, check.BAD_HANDLE):
        say("Ich kann den Spielordner nicht beobachten (Fehler %d)." % ctypes.get_last_error())
        return 1
    # her quick hand works beside this loop and sleeps on the eye's folder by itself (hands.Press)
    beside = k32.FindFirstChangeNotificationW(bridge, False, check.FILE_NOTIFY)
    if beside not in (None, check.BAD_HANDLE):
        shown = watch_eye(k32, beside, eye.look)
        threading.Thread(target=press.work, args=(shown,), name="quick hand", daemon=True).start()
    if slot is None:
        say(
            "SamurAI wartet auf ein Gefecht, in dem sie gewählt ist - als Gegner oder als Verbündete (letzter Kopf in "
            "der Auswahl)." + ("".join(" Platz %d spielt sie auch." % place for place in also))
        )
    else:
        say("SamurAI wartet auf ein Gefecht und spielt dort Platz %d." % slot)
    trouble = None
    while True:
        if not proc:
            pid, proc = check.game_process(base)
            running["process"] = proc
            if proc:
                say("Das Spiel läuft (Prozess %d)." % pid)
        handles = [change] + ([proc] if proc else [])
        arr = (check.H * len(handles))(*handles)
        woke = u32.MsgWaitForMultipleObjects(len(handles), arr, False, check.INFINITE, NO_MESSAGES)
        if woke == len(handles) - 1 and proc:
            press.close()
            asks.quiet(shc.empty_command_file)  # her last command must not run in the next game
            player.closing()
            release_seats(held, bridge)
            learn(sorted(set().union(*(one.written for one in journals))), say)
            say("Das Spiel ist beendet. SamurAI hört auf.")
            return 0
        if not k32.FindNextChangeNotification(change):
            say(
                "Ich kann den Spielordner nicht mehr beobachten (Fehler %d)."
                % ctypes.get_last_error()
            )
            return 1
        view, written = eye.look()
        if view is None or mark(view, written) == seen:
            continue
        seen = mark(view, written)
        try:
            player.step(view)
            trouble = None
        except Exception as error:  # one bad view must not end her; the same trouble is said once, not at every tick
            text = "%s: %s" % (type(error).__name__, error)
            if text != trouble:
                trouble = text
                say(
                    "Takt %s: Das ging nicht (%s). SamurAI versucht es mit den nächsten Ansichten wieder."
                    % (view.get("tick"), text)
                )


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
