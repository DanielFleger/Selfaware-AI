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
import collections
import contextlib
import copy
import ctypes
import dataclasses
import datetime
import importlib.util
import inspect
import io
import json
import math
import os
import signal
import subprocess
import sys
import threading
import time
import traceback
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
    open_shared,
)

_FAIRNESS_HIDDEN_TRAP_IDS = frozenset((67, 68))
_FAIRNESS_TUNNELER_TYPE = 5
_FAIRNESS_TUNNELER_UNDERGROUND_STATES = frozenset((3, 4, 9))
_FAIRNESS_FIGHTING_STATES = frozenset((106, 107))
_FAIRNESS_PUBLIC_FOREIGN_PLAYER_KEYS = frozenset(
    (
        "slot",
        "team",
        "ai_type",
        "human_entry",
        "current_ai",
        "alive",
        "winning_team",
        "lord_killed_by",
        "troops_lost",
        "troops_killed",
        "name",
        "seat_kind",
    )
)
_FAIRNESS_PRIVATE_PLAYER_KEYS = frozenset(
    (
        "gold",
        "goods",
        "tax",
        "tax_level",
        "rations",
        "fear",
        "fear_level",
        "popularity",
        "pop_ale",
        "pop_religion",
        "pop_fear",
        "pop_tax",
        "pop_food",
        "pop_crowding",
        "pop_fair",
        "peasant_clock",
        "at_fire",
        "weeks_without_food",
        "last_month_tax",
        "pending_start_gold",
        "pending_start_wood",
        "pending_start_stone",
        "pending_start_bread",
        "population",
        "housing",
        "army",
    )
)


def _is_mind_hold(action):
    """True when Mind military intent indicates a hold, defensive, chest-building, massing,
    or fallback-defensive posture (any non-commit action so launch thresholds never drop!)."""
    if not action:
        return False
    act = str(action).strip()
    if act == "launch_strike" or act.startswith(("focused_strike:", "multi_front_strike:")):
        return False
    if act in (
        "hold_and_build",
        "build_defence_chest",
        "defend_home",
        "emergency_home_defense",
        "buildup",
    ):
        return True
    return act.startswith(("hold_and_", "recruit_and_mass", "fallback_"))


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
    cached = sys.modules.get(name)
    if cached is not None:
        return cached
    spec = importlib.util.spec_from_file_location(name, os.path.join(REPO, *parts))
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        sys.modules.pop(name, None)
        raise
    return module


def _accepts_kwarg(fn, name):
    """True when `fn` accepts keyword argument `name` (or **kwargs)."""
    try:
        params = inspect.signature(fn).parameters
    except (TypeError, ValueError):
        return False
    return name in params or any(p.kind == inspect.Parameter.VAR_KEYWORD for p in params.values())


hands = load("samurai_hands", "ai", "hands", "hands.py")
wire = load("samurai_wire", "ai", "hands", "wire.py")
economy = load("samurai_economy", "ai", "brain", "economy.py")
growth = economy.growth
situation = load("samurai_situation", "ai", "brain", "situation.py")
army = load("samurai_army", "ai", "brain", "army.py")
fortress = army.fortress
diplomacy = army.diplomacy
siege = load("samurai_siege", "ai", "brain", "siege.py")
tactics = load("samurai_tactics", "ai", "brain", "tactics.py")
riders = load("samurai_riders", "ai", "brain", "riders.py")
emplacement = load("samurai_emplacement", "ai", "brain", "emplacement.py")
raid = army.raid
roads = load("samurai_roads", "ai", "brain", "roads.py")
layout = load("samurai_layout", "ai", "brain", "layout.py")
forest = load("samurai_forest", "ai", "brain", "forest.py")
ledger = load("samurai_ledger", "ai", "brain", "ledger.py")
takings = load("samurai_takings", "ai", "brain", "takings.py")
castle = load("samurai_castle", "ai", "brain", "castle.py")
mason = load("samurai_mason", "ai", "brain", "mason.py")
ditch = load("samurai_ditch", "ai", "brain", "ditch.py")
ground = load("samurai_ground", "ai", "brain", "ground.py")
works = load("samurai_works", "ai", "brain", "works.py")
shops = load("samurai_shops", "ai", "brain", "shops.py")
fear = load("samurai_fear", "ai", "brain", "fear.py")
watch = situation.watch
record = load("samurai_record", "ai", "record", "record.py")
yield_memory = load("samurai_yield_memory", "ai", "record", "yield_memory.py")


def _corpus():
    module = sys.modules.get("ai.corpus")
    if module is not None:
        return module
    if REPO not in sys.path:
        sys.path.insert(0, REPO)
    import ai.corpus as _mod

    return _mod


corpus = _corpus()
_VANILLA_BALANCE_FP = corpus.balance_fingerprint(corpus.VANILLA)
_VANILLA_PHYSICS_FP = corpus.physics_fingerprint(corpus.VANILLA)
_VANILLA_CANONICAL_KEY = economy.canonical_prior_key(corpus.VANILLA)

MATCHES = os.path.join(
    REPO, "data", "research", "matches"
)  # one record per match (ai/record/record.py)
SAMURAI = 17  # source: measured 22.12.2026, probe 1 - the eye shows aiType 17 on the abbot's place, which is SamurAI's
HER_COMPUTER = (
    SAMURAI - 1
)  # source: measured 24.12.2026 - the Rat read aiType 2 and computer player (currentAI) 1; hers by the same rule
# what an order for her units goes at, for hands.order; the verbs not named here are walks to a tile
WHAT = {
    "attack": "unit",
    "attack_building": "building",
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
DEPOSIT_REACH = 14  # source: own choice SAI 30.12.2026 - max radius around an uncovered deposit cluster for quarry/mine platzsuche (6x6 / 4x4 footprints must sit on ore, capping 201x201 full-map scans)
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
RECENT = 3  # source: own choice SAI 25.12.2026, not measured - Daniel's to decide: the month ends of a chain her
# reckoning looks back on
DELIVERED_RECENT = 12  # Wave 10: 12-month realization window for workshop delivered() & bounded shop_months history
_WITS_CADENCE_SCALE = {
    "casual": 1.5,
    "easy": 1.5,
    "standard": 1.0,
    "tactician": 0.75,
    "hard": 0.75,
    "nemesis": 0.5,
    "novice": 2.0,
    "veteran": 0.75,
    "grandmaster": 0.5,
}
_DIFFICULTY_TIER_ALIASES = {
    "easy": "casual",
    "hard": "tactician",
}
_TENT_TO_ENGINE_UNIT = {
    corpus.schema.BT_CATAPULT: siege.facts.CATAPULT,
    corpus.schema.BT_TREBUCHET: siege.facts.TREBUCHET,
    corpus.schema.BT_BATTERINGRAM: siege.facts.BATTERING_RAM,
    corpus.schema.BT_SHIELD: siege.facts.PORTABLE_SHIELD,
}
_SIEGE_TENT_SPECS = {
    siege.facts.TREBUCHET: (
        corpus.schema.BT_TREBUCHET,
        siege.facts.M_MAPPER_TREBUCHET,
        "BT_TREBUCHET",
        "trebuchet_tent",
        3,
    ),
    siege.facts.CATAPULT: (
        corpus.schema.BT_CATAPULT,
        siege.facts.M_MAPPER_CATAPULT,
        "BT_CATAPULT",
        "catapult_tent",
        3,
    ),
    siege.facts.BATTERING_RAM: (
        corpus.schema.BT_BATTERINGRAM,
        siege.facts.M_MAPPER_BATTERING_RAM,
        "BT_BATTERINGRAM",
        "ram_tent",
        3,
    ),
    siege.facts.PORTABLE_SHIELD: (
        corpus.schema.BT_SHIELD,
        siege.facts.M_MAPPER_PORTABLE_SHIELD,
        "BT_SHIELD",
        "shield_tent",
        3,
    ),
}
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
QUARTER = (growth.HOVEL, economy.INN, economy.MARKET, economy.CHAPEL)
STORES = (
    STOCKPILE,
    economy.BARRACKS,
)  # what she builds so that her wares have somewhere to lie, plus barracks when table has it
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
ENGINE_CONFIG_NAME = "selfaware_engine_config.json"
WARES = {
    works.FRUIT: ("Äpfel", "Äpfeln"),
    works.WOOD: ("Holz", "Holz"),
    works.BREAD: ("Brot", "Brot"),
    works.CHEESE: ("Käse", "Käse"),
    works.MEAT: ("Fleisch", "Fleisch"),
    works.STONE: ("Stein", "Stein"),
    works.IRON: ("Eisen", "Eisen"),
    works.PITCH: ("Pech", "Pech"),
    works.ALE: ("Bier", "Bier"),
    works.BOWS: ("Bögen", "Bögen"),
    works.SPEARS: ("Lanzen", "Lanzen"),
    works.PIKES: ("Piken", "Piken"),
    works.MACES: ("Streitkolben", "Streitkolben"),
    works.SWORDS: ("Schwerter", "Schwertern"),
    works.LEATHER: ("Lederrüstung", "Lederrüstungen"),
    works.IRON_ARMOR: ("Eisenrüstung", "Eisenrüstungen"),
    works.HOPS: ("Hopfen", "Hopfen"),
    works.WHEAT: ("Getreide", "Getreide"),
    works.FLOUR: ("Mehl", "Mehl"),
    works.CROSSBOWS: ("Armbrüste", "Armbrüsten"),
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
    siege.facts.HORSE_ARCHER: "berittene Bogenschützen",
    siege.facts.ARCHER: "europäische Bogenschützen",
    siege.facts.CROSSBOWMAN: "Armbrustschützen",
    siege.facts.SPEARMAN: "Speerträger",
    siege.facts.PIKEMAN: "Pikenier",
    siege.facts.MACEMAN: "Streitkolbenkämpfer",
    siege.facts.SWORDSMAN: "europäische Schwertkämpfer",
    siege.facts.KNIGHT: "Ritter",
    siege.facts.ENGINEER: "Ingenieure",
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
PURPOSE_TEXT = {  # what a purpose is called in her lines (ai/record/record.py PURPOSES)
    "keep_guard": "Wache am Bergfried",
    "defence": "Abwehr gegen Platz %d (sein Heer auf dem Weg zu ihr oder seine Brandstifter an ihren Gebäuden)",
    "lord_guard": "Wache neben ihrem Lord, denn Platz %d kann Meuchelmörder schicken",
    "escort": "Schützen, die beim Angriff auf Gebäude von Platz %d mitgehen",
    "raid": "Raubzug gegen Platz %d",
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
    "siege": "Belagerung",
    "tribute": "Tribut",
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
_DEFAULT_LOG = LOG
# what the command channel prints for every order to units ("BEFEHL Tick ..."): into a file of its own, not into
# her window - a quarter of the lines there were such lines (the second checker's P17, team probe 13)
COMMAND_LOG = os.path.join(os.path.dirname(LOG), "SAI_samurai_befehle.txt")


def building_table():
    """{code name: {"mapper", "b", "laufzeit", ...}} from VillageStudio's building table."""
    vs_dir = os.environ.get("SELFAWARE_VILLAGE_STUDIO_PATH") or os.path.join(
        os.path.dirname(REPO), "VillageStudio"
    )
    path = os.path.join(vs_dir, "lib", "gebaeude.json")
    with io.open(path, encoding="utf-8") as f:
        table = json.load(f)["gebaeude"]
    return {v["laufzeitName"]: v for v in table.values() if v.get("laufzeitName")}


_FAIRNESS_STRICTNESS = {
    "godmode_dev": 0,
    "samurai_daniel_legacy": 1,
    "fair_vs_shc_ai": 2,
    "fair_human_strict": 3,
    "handicap_human_apm": 3,
}

_MIND_ROLE_TO_MERC_UNIT = {
    "stealth_strike": siege.facts.ASSASSIN,
    "fire_raider": siege.facts.SLAVE,
    "mobile_skirmish": siege.facts.HORSE_ARCHER,
    "ranged_dps": siege.facts.ARAB_ARCHER,
    "heavy_melee": siege.facts.ARAB_SWORDSMAN,
    "siege_breach": siege.facts.ARAB_SWORDSMAN,
}

_MIND_FALLBACK_ARMY_CAP = 64
ENGINEERS_GUILD = "BT_ENGINEERSGUILD"


def _load_mind_pack(profile, engine_config, slot, *, ai_id=None):
    """Resolve an optional v2 or `strategy-author.v1` personality pack for `Player`.

    Returns `(AIPackV2 | None, operation_policy | None)`. Legacy selection files such as
    `{"retool_fletchers": true}` cleanly return `(None, None)` without breaking existing play.
    """
    from pathlib import Path

    from ai.mind.profile import AIPackV2, validate_pack

    if isinstance(profile, AIPackV2):
        return profile, None

    target_path = None
    explicit_profile = False
    if isinstance(profile, (str, os.PathLike)):
        if os.path.isfile(profile):
            target_path = Path(profile)
            explicit_profile = True
    elif profile is None and engine_config is not None and (slot is not None or ai_id is not None):
        resolver = getattr(engine_config, "resolve_personality_pack", None)
        if callable(resolver):
            target_path = resolver(
                slot if slot is not None else "",
                ai_id=ai_id,
                repo_root=Path(REPO),
            )
    if target_path is None:
        return None, None
    try:
        raw = json.loads(target_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        if explicit_profile:
            raise ValueError(f"Failed parsing personality pack {target_path}: {exc}") from exc
        return None, None
    if not isinstance(raw, dict):
        if explicit_profile:
            raise ValueError(f"Personality pack {target_path} must be a JSON object")
        return None, None
    schema_name = raw.get("schema")
    if schema_name == "strategy-author.v1":
        from ai.mind.author import compile_author_spec

        author_core = dict(raw)
        author_slot = author_core.pop("lobby_slot", None)
        compiled = compile_author_spec(author_core)
        pack_v2 = compiled.pack_v2
        if isinstance(author_slot, str) and author_slot.strip():
            pack_dict = pack_v2.to_dict()
            pack_dict["lobby_slot"] = author_slot.strip().lower()
            pack_v2 = validate_pack(pack_dict)
        return pack_v2, compiled.operation_policy
    if raw.get("schema_version") == "ai-pack.v2" or "portfolio" in raw:
        pack = validate_pack(raw)
        op_policy = None
        sibling_policy = target_path.parent / "operation_policy.json"
        if sibling_policy.is_file():
            try:
                loaded_pol = json.loads(sibling_policy.read_text(encoding="utf-8"))
                if isinstance(loaded_pol, dict):
                    op_policy = loaded_pol
            except (OSError, ValueError):
                if explicit_profile:
                    raise
        return pack, op_policy
    return None, None


class MatchCache:
    """Shared match-scoped cache for all SamurAI seats on one Seats table (Marjapussi Table pattern).

    Holds ONLY public/static match invariants and raw tick-stamped bridge dumps (`lagebild.txt`,
    `gebaeude.txt`, `feuer.txt`, `baeume.txt`). Every seat still filters unit observations strictly
    through `situation.units_seen(..., self.slot)` and deposit tiles to its own `self.reach`, so zero
    private information ever leaks between seats.
    """

    def __init__(self):
        self.match = None  # (seed, map)
        self.last_tick = None
        self.seats_kept = None
        self.outside_tick = None
        self.load_epoch = 0
        self.reset_data()

    def reset_data(self):
        self.costs = {}  # building_type (int) -> {"wood", "stone", "iron", "pitch", "gold"}
        self.prices = None  # {ware: gold_per_piece} (sale)
        self.buying = None  # {ware: gold_per_piece} (buy)
        self.keeps = {}  # keep_type (int) -> [(number, owner, x, y), ...]
        self.all_deposits = (
            None  # {"stone": [(x, y), ...], "iron": [(x, y), ...]} from full-map rohstoffkarte
        )
        self.trees_text = None  # (tick, raw_text) of abzug/baeume.txt
        self.trees_parsed = None  # (tick, [(x, y), ...])
        self.logs_parsed = None  # (tick, [((x, y), rest), ...])
        self.orchards_parsed = None  # (tick, {(x, y): stage})
        self.tree_kinds_parsed = None  # (tick, [(x, y, state, kind), ...])
        self.lists_cache = None  # (view_tick, {"tick", "units", "buildings", "flames"})
        self.lists_owner = None  # slot whose `fuer`/`von` produced `lists_cache`
        self.snapped_ticks = set()  # (slot, view_tick, snap_tick) already snapshotted on this table

    def note_outside(self, view):
        """Record the highest tick observed while outside MATCH_VIEW for the current match."""
        if self.match is not None and (view.get("seed"), view.get("map")) == self.match:
            tick = view.get("tick")
            if tick is not None:
                self.outside_tick = (
                    tick if self.outside_tick is None else max(self.outside_tick, tick)
                )

    def sync(self, view, reloaded=False):
        """Synchronize cache with `view`. Returns True if a new match or load reset the cache."""
        key = (view.get("seed"), view.get("map"))
        tick = view.get("tick")
        kept = view.get("seats_kept", 0)
        if self.match is None:
            self.match, self.last_tick, self.seats_kept = key, tick, kept
            self.outside_tick = None
            return False
        changed = (
            reloaded
            or key != self.match
            or (tick is not None and self.last_tick is not None and tick < self.last_tick)
            or (tick is not None and self.outside_tick is not None and tick < self.outside_tick)
            or kept != self.seats_kept
        )
        self.outside_tick = None
        if changed:
            self.match, self.last_tick, self.seats_kept = key, tick, kept
            self.load_epoch += 1
            self.reset_data()
            return True
        if tick is not None and (self.last_tick is None or tick > self.last_tick):
            self.last_tick = tick
        return False

    def store_baeume(self, tick, text):
        self.trees_text = (tick, text)
        self.trees_parsed = None
        self.logs_parsed = None
        self.orchards_parsed = None
        self.tree_kinds_parsed = None

    def _baeume(self, hands_obj, read_file, tick, same_week=False):
        """Return cached abzug/baeume.txt text if valid for `tick` (or same game week), else query once."""
        if self.trees_text is not None:
            cached_tick, cached_text = self.trees_text
            if cached_tick == tick:
                return cached_text
            if (
                same_week
                and tick >= cached_tick
                and cached_tick // economy.WEEK_TICKS == tick // economy.WEEK_TICKS
            ):
                return cached_text
        hands_obj.ask({"rohstoffkarte": {"x0": 0, "y0": 0, "x1": 0, "y1": 0}}, "ROHSTOFFKARTE")
        text = read_file("baeume.txt")
        self.store_baeume(tick, text)
        return text

    def trees(self, hands_obj, read_file, tick, same_week=False):
        text = self._baeume(hands_obj, read_file, tick, same_week=same_week)
        cached_tick = self.trees_text[0]
        if self.trees_parsed is None or self.trees_parsed[0] != cached_tick:
            self.trees_parsed = (cached_tick, hands.trees(text))
        return list(self.trees_parsed[1])

    def tree_logs(self, hands_obj, read_file, tick, same_week=False):
        """[((x, y), rest), ...] parsed from the same cached abzug/baeume.txt read (zero extra queries)."""
        text = self._baeume(hands_obj, read_file, tick, same_week=same_week)
        cached_tick = self.trees_text[0]
        if self.logs_parsed is None or self.logs_parsed[0] != cached_tick:
            self.logs_parsed = (cached_tick, hands.logs(text))
        return list(self.logs_parsed[1])

    def orchards(self, hands_obj, read_file, tick, same_week=False):
        text = self._baeume(hands_obj, read_file, tick, same_week=same_week)
        cached_tick = self.trees_text[0]
        if self.orchards_parsed is None or self.orchards_parsed[0] != cached_tick:
            self.orchards_parsed = (cached_tick, hands.apple_trees(text))
        return self.orchards_parsed[1]

    def tree_kinds(self, hands_obj, read_file, tick, same_week=False):
        text = self._baeume(hands_obj, read_file, tick, same_week=same_week)
        cached_tick = self.trees_text[0]
        if self.tree_kinds_parsed is None or self.tree_kinds_parsed[0] != cached_tick:
            self.tree_kinds_parsed = (
                cached_tick,
                hands.tree_rows(text, ("x", "y", "zustand", "art")),
            )
        return self.tree_kinds_parsed[1]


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

    rules = corpus.VANILLA
    _non_vanilla = False
    _cached_rules_obj = corpus.VANILLA
    _cached_rules_key = None
    _explicit_rules = False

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
        match_cache=None,
        frozen=False,
        profile=None,
        rules=None,
        probe_rules=False,
        yield_memory_path=None,
        engine_config=None,
        match_uid=None,
        match_uid_file=None,
        frozen_prior=None,
        physics_priors=None,
    ):
        self.aside = frozenset(aside)  # places that are nobody to her, whoever sits there (--aside)
        self.frozen = bool(frozen)
        self._frozen_prior = copy.deepcopy(frozen_prior) if frozen_prior is not None else None
        self._explicit_known_arg = known is not None
        self._use_physics_priors = (
            bool(physics_priors)
            if physics_priors is not None
            else (
                rules is not None
                or profile is not None
                or engine_config is not None
                or yield_memory_path is not None
                or frozen_prior is not None
            )
        )
        self.match_uid = match_uid
        self._match_uid_file = match_uid_file
        self._active_match_uid = match_uid
        self._last_garrison_walk_ok = True
        self.profile = profile
        self.send, self.table, self.read_file, self.say = self.watched(send), table, read_file, say
        self.seat_kept = seat_kept
        # how long the parts of this look took her, and (how many questions she put to the game, how long she waited for it)
        self.clock, self.took, self.waited = clock, {}, (0, 0.0)
        # what is done before each question she puts to the game while she is at work on her castle (Seats.glance), and
        # how long that has taken her in this look
        self.between, self.at_work, self.glanced, self.mustering = None, False, 0.0, False
        self.press = None  # her quick hand (hands.Press), one for all her places; without it nobody hears an order twice
        # what the storms of her earlier matches cost against what she had reckoned (aims.Aims.learn): one list for all her
        # places, so that what one of them learns the others know at once
        self.learnt = [] if learnt is None else learnt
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
        # place of hers -> {"target", "tick", "size", "mode"} for active combined-arms campaigns (2v2 shared target)
        self.campaigns = {}
        # the game's map of ways (ai/brain/roads.py): one for all her places, too
        self.roads = roads.Roads()
        # the file her month ends are written to (her experience for later matches) and what tells this game and
        # its balance from another one in it
        self.experience, self.game_key = experience, game_key
        # live balance ruleset (defaults to Vanilla 1.41; overridable directly or via Tick-0 RAM probe)
        self._explicit_rules = rules is not None
        self._set_rules(corpus.VANILLA if rules is None else rules)
        self._probe_rules = bool(probe_rules)
        self._rules_probed = rules is not None
        self.yield_memory_path = None if self.frozen else yield_memory_path
        self.yield_mem = (
            yield_memory.YieldMemory.load(yield_memory_path)
            if (not self.frozen and yield_memory_path and os.path.exists(yield_memory_path))
            else yield_memory.YieldMemory()
        )
        self._yield_mem_base = self._snapshot_yield_mem(self.yield_mem)
        # what she is told a worker of each chain brings before she has a month end of her own: ware -> gold
        self.told_worth = dict(known or {})
        self.engine_config = engine_config
        self.fairness_gate = None
        self.wits_cadence_scale = 1.0
        self._explicit_wits_tier = None
        if engine_config is not None and getattr(engine_config, "enabled", False):
            self.fairness_profile = engine_config.fairness_profile or "fair_human_strict"
            self._explicit_wits_tier = engine_config.wits_tier
            self.wits_tier = engine_config.wits_tier or "standard"
            self.telemetry_enabled = bool(engine_config.telemetry_enabled)
            self.balance_auto_probe = bool(engine_config.balance_auto_probe)
            if not self.balance_auto_probe:
                self._probe_rules = False
            if not self.telemetry_enabled:
                snapshot_ticks = None
            elif snapshot_ticks is None and engine_config.snapshot_interval_ticks is not None:
                snapshot_ticks = engine_config.snapshot_interval_ticks
            if self.fairness_profile != "godmode_dev":
                from ai.observe.seat_view import FairnessGate

                self.fairness_gate = FairnessGate(profile=self.fairness_profile)
            self.wits_cadence_scale = _WITS_CADENCE_SCALE.get(self.wits_tier, 1.0)
        else:
            # Fail-closed default: enforce strict fairness filtering (traps 67/68, private enemy
            # eco, underground tunnelers) even when no bridge engine_config JSON is present.
            from ai.observe.seat_view import FairnessGate

            self.fairness_profile = "fair_human_strict"
            self.fairness_gate = FairnessGate(profile=self.fairness_profile)
            self.wits_tier = "standard"
            self.telemetry_enabled = True
            self.balance_auto_probe = True
        self._base_wits_tier = self.wits_tier
        self._base_wits_cadence_scale = self.wits_cadence_scale
        self.slot = slot
        self._base_retool = bool(retool)
        self._base_fairness_profile = self.fairness_profile
        self._explicit_mind_pack = False
        self.mind_pack = None
        self.mind_policy = None
        self.mind_engine = None
        self.mind_state = None
        self.mind_decision = None
        self._mind_last_tick = None
        self._mind_last_seen_tick = None
        self._mind_bound_ai_id = None
        self._tick_spent = 0
        init_pack, init_policy = _load_mind_pack(profile, engine_config, slot)
        if init_pack is not None:
            self._explicit_mind_pack = profile is not None
            self._bind_mind_pack(
                init_pack, init_policy, slot=slot, explicit=self._explicit_mind_pack
            )
        if self.frozen:
            self._apply_frozen_prior()
        self.snapshot_ticks = snapshot_ticks
        self.release = release or (lambda: None)
        self.lock = lock or (lambda tick, units, place: None)
        self.names = names or {}
        self.order_ticks = order_ticks
        self.types = {name: table[name]["laufzeit"] for name in PLAN}
        self.types.update(
            {name: table[name]["laufzeit"] for name in COMFORTS + SAFETY + STORES if name in table}
        )
        self._sync_types_for_rules()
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
        self.match_cache = match_cache
        self._load_epoch = 0
        self.new_match()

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
        council = getattr(self, "council", None)
        if council is not None:
            council.fight = self._live_fight()
        mason_obj = getattr(self, "mason", None)
        if mason_obj is not None:
            mason_obj.rules = self._eco_rules()
        season_obj = getattr(self, "forest_season", None)
        if season_obj is not None:
            season_obj.rules = rules
        takings_obj = getattr(self, "takings", None)
        if takings_obj is not None:
            takings_obj.rules = rules
            takings_obj.unit_prices = self._live_unit_prices()
        siege_tr = getattr(self, "siege_tracker", None)
        if siege_tr is not None:
            siege_tr.rules = rules

    def _policy_fingerprint(self):
        """Stable SHA-256 fingerprint of the active Mind policy pack (or 'packless')."""
        import hashlib

        pack = getattr(self, "mind_pack", None)
        if pack is None:
            return "packless"
        payload = pack.to_dict() if hasattr(pack, "to_dict") else {"id": getattr(pack, "id", "")}
        encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
        return hashlib.sha256(encoded).hexdigest()

    def _apply_frozen_prior(self):
        """Apply pinned immutable `self._frozen_prior` (`yield_memory`, `learnt`, `known`) when
        `self.frozen` is True and fingerprints match `(balance_fingerprint, policy_fingerprint)`."""
        if not self.frozen or not self._pinned_prior_matches(getattr(self, "_frozen_prior", None)):
            return False
        prior = self._frozen_prior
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
            self.learnt = [float(x) for x in prior["learnt"]]
            council = getattr(self, "council", None)
            if council is not None and getattr(council, "strikes", None) is not None:
                council.strikes.aims.learnt = self.learnt
        if prior.get("known") is not None:
            self.told_worth = {int(k): float(v) for k, v in (prior.get("known") or {}).items()}
        return True

    def _pinned_prior_matches(self, prior):
        """True iff `prior` is an explicitly pinned immutable prior matching active
        `(balance_fingerprint, policy_fingerprint)`."""
        if not isinstance(prior, dict):
            return False
        bal_fp = corpus.balance_fingerprint(self.rules)
        pol_fp = self._policy_fingerprint()
        return (
            prior.get("balance_fingerprint") == bal_fp and prior.get("policy_fingerprint") == pol_fp
        )

    def _live_fight(self):
        """Balance-agnostic combat table (Ascension/modded overlay when rules diverge, else Vanilla FIGHT)."""
        return army.fight_for_rules(self.rules) if self._is_non_vanilla() else army.FIGHT

    def _read_situation(self, view, units, keeps, moves=None, stuck=(), lords=()):
        """Call `situation.read` with live `fight`/`ranges` kwargs when supported (safe against monkeypatches)."""
        live_fight = self._live_fight()
        live_ranges = (
            dict(live_fight["reach"])
            if isinstance(live_fight, dict) and live_fight.get("reach")
            else None
        )
        rules_range = getattr(self.rules, "unit_range", None)
        if self._is_non_vanilla() and rules_range:
            live_ranges = {
                **(live_ranges or {}),
                **{int(k): int(v) for k, v in rules_range.items()},
            }
        extra = {}
        if _accepts_kwarg(situation.read, "fight"):
            extra["fight"] = live_fight
        if _accepts_kwarg(situation.read, "ranges") and live_ranges is not None:
            extra["ranges"] = live_ranges
        if extra:
            try:
                return situation.read(view, units, keeps, self.slot, moves, stuck, lords, **extra)
            except TypeError:
                pass
        return situation.read(view, units, keeps, self.slot, moves, stuck, lords)

    def _is_non_vanilla(self):
        """True when active `self.rules` diverges from Vanilla 1.41 balance fingerprint (O(1) cached)."""
        if self.rules is not self._cached_rules_obj:
            self._set_rules(self.rules)
        return self._non_vanilla

    def _eco_rules(self):
        """Active `LiveRuleset` for extended chains/opening/surplus when non-vanilla, else None."""
        return self.rules if self._is_non_vanilla() else None

    def active_chains(self):
        return works.chains_for(self._eco_rules())

    def active_works(self):
        return works.works_for(self._eco_rules())

    def active_names(self):
        return works.ALL_NAMES if self._is_non_vanilla() else works.NAMES

    def active_store(self):
        return works.STORE_ALL if self._is_non_vanilla() else works.STORE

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

    def _sync_types_for_rules(self):
        """Register extended production, siege, & fear building codes present in `self.table` when rules diverge."""
        if not self._is_non_vanilla():
            return
        for code in (*works.EXTENDED_WORKS, ENGINEERS_GUILD):
            if code in self.table:
                self.types[code] = self.table[code]["laufzeit"]
        for bid in (*corpus.schema.BAD_FEAR_BUILDINGS, *corpus.schema.GOOD_FEAR_BUILDINGS):
            code = corpus.schema.BUILDING_CODE_BY_ID.get(bid)
            if code and code in self.table:
                self.types[code] = self.table[code]["laufzeit"]

    def _sync_opening_plan_buildings(self):
        """Ensure buildings planned by `growth.opening_plan` (3k/10k Vanilla & Ascension) are
        registered in `self.types` and have `self.price` / `self.cost` populated from live `rules`."""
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

    def probe_balance(self, view):
        """Run one Tick-0 batched RAM probe to populate `self.rules` when `probe_rules` is enabled."""
        if not self._probe_rules or self._rules_probed or self.hands is None or self.slot is None:
            return self.rules

        def _peek_ram(batch):
            if not batch:
                return {}
            lines = self.hands.send([dict(command) for command in batch])
            if not any("PEEK" in line for line in lines):
                raise hands.NoAnswer("PEEK")
            return hands.read_back(lines)

        try:
            probed = corpus.probe_live(_peek_ram, player_slot=self.slot, base=corpus.VANILLA)
        except hands.NotStamped:
            self.halt(view.get("tick", 0), "Das Prüfen der Spielwerte")
            return self.rules
        except hands.NoAnswer:
            return self.rules
        self._rules_probed = True
        if probed.capabilities.building_costs or probed.capabilities.trampoline_hooks:
            was_non_vanilla = self._is_non_vanilla()
            self._set_rules(probed)
            self._sync_types_for_rules()
            if self._is_non_vanilla() and not was_non_vanilla:
                # Re-isolate priors & storm lessons when tick-0 probe discovers a modded balance
                # (e.g. Ascension 1.2.0 running on Steam's 8,376,320-byte exe).
                if not self.frozen:
                    self.told_worth = told(PRIOR, self.game_key, rules=self.rules)
                    if self.experience is not None:
                        mod_learnt = lessons(
                            self.experience, self.effective_game_key(), rules=self.rules
                        )
                        self.learnt[:] = mod_learnt
                        if getattr(self, "council", None) is not None:
                            self.council.strikes.aims.learnt = self.learnt
        return self.rules

    def watched(self, send):
        """`send` with a look at every answer. The bridge stamps an order for units only when it works its queue off,
        a tick or more after it answered the command - so the warning that a command went in without her place as its
        sender can stand in the answer to ANY later command, also another place's (the checker's finding R8 of
        24.12.2026). Whatever she had asked: NotStamped."""

        def sent(commands):
            if getattr(self, "stopped", False):
                raise hands.NotStamped("halted: post-halt command refused")
            began = self.clock()
            if self.at_work and self.between is not None:
                waited = self.waited
                self.between()  # raises NotStamped when that stops one of her places: then this is not sent either
                now, self.waited = self.clock(), waited
                self.glanced, began = self.glanced + now - began, now
            if getattr(self, "stopped", False):
                raise hands.NotStamped("halted: post-halt command refused")
            try:
                lines = send(commands)
            finally:
                self.waited = self.waited[0] + 1, self.waited[1] + self.clock() - began
            if any(hands.UNSTAMPED in line for line in lines):
                raise hands.NotStamped(" ".join(lines))
            return lines

        line = getattr(send, "_wire_line", None)
        if line is None:
            cur = send
            seen_funcs = set()
            while cur is not None and id(cur) not in seen_funcs:
                seen_funcs.add(id(cur))
                owner = getattr(cur, "__self__", None)
                if (
                    owner is not None
                    and type(owner).__name__ == "Line"
                    and callable(getattr(owner, "ask", None))
                    and callable(getattr(owner, "ride", None))
                ):
                    line = owner
                    break
                cur = getattr(cur, "__wrapped__", None)
        sent._wire_line = line
        sent.__wrapped__ = send
        return sent

    def new_match(self):
        self.unclaim()
        self.slot = self.how = self.hands = self.home = self.trees = None
        # the buildings she has ordered and the eye has not shown yet, in the order she gave them; the corner tiles of
        # her buildings by type, from the list of this view (None without it); whether her opening is still under way
        self.orders, self.corners, self.opening = [], None, False
        self.settled = False  # whether it has stood once: a hovel may be due again at any look
        self._seen_huts = False
        self._last_mind_gold_floor = army.GOLD_RESERVE
        # corner tile of each building of hers at her last look -> (its type, whether it burned); what raids have cost her since the
        # match began: [(tick, the building's type, whether it burned)]
        self.stood, self.raided = {}, []
        self.trees_read, self.known_places = False, {}
        self._trees_tick, self._tick, self._keep_known = None, 0, False
        self.outside_tick = None
        self.blocks, self.farms, self.stone_piles, self.tethers = [], [], [], []
        self._quarry_boxes, self._mine_boxes = [], []
        self._allies = ()
        self._press_epoch = None
        self._tick_spent = 0
        self.mind_decision = None
        self._mind_last_tick = None
        self._mind_last_seen_tick = None
        self._mind_bound_ai_id = None
        self._mind_home_threat_ids = set()
        self._mind_home_threat_key = None
        self.retool = getattr(self, "_base_retool", False)
        base_fp = getattr(self, "_base_fairness_profile", "fair_human_strict")
        self.fairness_profile = base_fp
        if base_fp != "godmode_dev":
            from ai.observe.seat_view import FairnessGate

            self.fairness_gate = FairnessGate(profile=base_fp)
        else:
            self.fairness_gate = None
        if (
            getattr(self, "_explicit_mind_pack", False)
            and getattr(self, "mind_engine", None) is not None
            and getattr(self, "mind_pack", None) is not None
        ):
            self._bind_mind_pack(
                self.mind_pack, self.mind_policy, slot=self.fixed_slot or 0, explicit=True
            )
        else:
            self.mind_pack = None
            self.mind_policy = None
            self.mind_engine = None
            self.mind_state = None
            if (
                self.profile is None
                and self.engine_config is not None
                and self.fixed_slot is not None
            ):
                slot_pack, slot_policy = _load_mind_pack(None, self.engine_config, self.fixed_slot)
                if slot_pack is not None:
                    self._bind_mind_pack(
                        slot_pack, slot_policy, slot=self.fixed_slot, explicit=False
                    )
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
        self.ring_at, self.ring_whole, self.ring_looked, self.ring_open = None, False, None, None
        # ware -> the whole months a chain has been staffed and brought nothing; the game month in which the
        # market took no purchase of hers; the gold that lay ready for her defence at her last view with the lists
        self.barren, self.shut, self.chest_seen = {}, {}, 0
        self.back = None  # within how many ticks her castle would bring back the gold her fighters hold back (held_up)
        # the parts of her stockpile in the list of this view (None without it); whether a ware she wanted to
        # buy found no room there at her last view; lots in a row that did not arrive, by ware; whether a
        # building of hers has burned in this match; the buildings she found no place for a well at this month
        self.slots, self.no_room, self.missed, self.burned, self.dry = None, False, {}, False, set()
        # what she chose her rations by (economy.household); the pieces of food a month her farms leave open
        # at that level; the game months in a row in which she set out to brew and no barrel came; whether a
        # barrel of her own has come in this match
        self.fed_by, self.food_short, self.ale_dry, self.ale_seen = None, 0, 0, False
        # her fletchers in the list of this view - (number, uid) each -, the ones of them she has set to
        # crossbows, and whether the game refused that command in this match
        self.fletchers, self.retooled, self.retool_off = [], set(), False
        # her workshops (lay_out): the blocks and the ways of their places (shops.Plan), the game month she last asked
        # for their ground, what her record says of them after a restart (blocks, the armoury's place); the places
        # the game had no room at this month; the place that waits for huts of hers to go; ware -> the gold a month
        # the next workshop of its chain brings by its place; what a piece of wood cost her in the month that ended
        # place -> the ways of it as they were last reckoned: what stands is no longer among the plan's places
        self.shop_plan, self.shop_month, self.shop_told, self.shop_ways = None, None, [], {}
        self._shop_laid_tick, self._shop_laid_sig = -10_000, None
        self.pile_next = None  # the place kept for another block of her stockpile (lay_out)
        self.shop_refused, self.to_clear, self.place_worth = set(), None, {}
        # place -> the gold a month she reckoned with when she ordered the workshop there
        self.place_gold = {}
        # since when each of them stands, and ware -> [(pieces that came in, pieces reckoned)] of her month ends
        self.shop_since, self.shop_months = {}, {}
        self.wood_cost = None
        self.iron_cost = None
        self.wood_used = []
        self.tree_logs = None
        self.hut_doors_map = {}
        self.hut_since = {}
        self.forest_season = forest.Season(rules=self.rules)
        self.season_wood_expected = 0.0
        self._relocate_month = None
        self._relocating_hut = None
        self.huts_gone = 0
        self.ledger = ledger.ResourceLedger(pack=getattr(self, "mind_pack", None))
        self._ledger_epoch = int(getattr(self, "_load_epoch", 0))
        self._ledger_cmd_seq = 0
        self._refresh_res_ids = set()
        self.takings = takings.TakingsBook(
            rules=self.rules,
            unit_prices=self._live_unit_prices(),
            frozen=bool(self.frozen),
        )
        self._takings_epoch = int(getattr(self, "_load_epoch", 0))
        self._takings_tracked_units = {}
        self.multi_front_assignments = {}
        self._seat_telemetry = {
            "last_obs_tick": None,
            "last_decision_tick": None,
            "snapshot_age": None,
            "cache_hits": 0,
            "live_reads": 0,
            "dispatches": 0,
        }
        # from the list of this view: her huts (corner -> number), the corners of her workshops and armouries, the
        # doors of everything but those and her huts, the tiles her people fetch wood at
        self.hut_numbers, self.shop_sites, self.far_doors, self.wood_at = {}, set(), set(), []
        # the ring around her castle (rampart): what is planned of it and what stands, the tick she last reckoned with it, what is
        # worth doing now (mason.Work), and how many slaves at home her next raid waits for
        self.mason = mason.Mason(reckon=self.ring_plans, rules=self._eco_rules())
        self.ring_tick, self.ring_work, self.raid_size = None, None, 0
        self._bastion_tick, self._bastion_asked, self._bastion_bad = None, None, set()
        self._siege_costs_cache = {}
        self._guild_asked, self._guild_bad = None, set()
        self._tower_engines_asked = {}
        self._tower_ballista_ordered = self._tower_engines_asked
        self._tower_mount_pending = {}
        self._tower_mount_failures = {}
        self._tower_mount_losses = {}
        self._tower_mount_cooldown_until = {}
        self._tower_was_occupied = set()
        self._siege_tents_asked, self._siege_bad = [], set()
        self._engineer_recruit_tick = None
        self._engineer_pending = None
        self._engineer_fail_streak = 0
        self._engineer_backoff_until = None
        self._engineer_assigned = {}
        self._engine_manned_assigned = {}
        self.water = None  # the moat around her granary (ditch.Ditch)
        # enemy -> the kinds of the largest army he has had in the field in this match (army.watch_chest)
        self.field_most = {}
        self.lord_guards = 0  # the most swordsmen beside her lord she has spoken of
        self._enemy_assassins_seen = (
            set()
        )  # enemy slots actually observed fielding/losing assassins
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
        self.siege_tracker = siege.SiegeAmmoTracker(rules=self.rules)
        self.euro_pending = {}
        self._euro_reservations = []
        self._euro_obs_units = {}
        self._euro_obs_weapons = {}
        self._euro_sync_tick = None
        self.garrison_orders = []
        self.last_garrison_sig = None
        self._garrison_targets = {}
        self.focus_fire_map = {}
        self._last_focus_fire = {}
        self.last_tribute_tick = {}
        self.last_weave_plan = None
        self.weave_plans = {}
        self.raids_told = (
            None  # (game month, what her raids had come to) of her last line about them
        )
        self.strikes_told = None  # the same for her strikes
        # (tick, gold) of everything her gold rose by from one view to the next in the last game month, and her gold then
        # for her income: (tick, what her gold and her goods are worth) at her looks of the last game month, and (tick, gold) she has
        # paid in that time for men, wood, stone and buildings
        self.wealth, self.paid = [], []
        self.over_at = (
            set()
        )  # the enemies at whose castle no wave of hers is worth it any more, as she has said
        self.failed = {}  # part of her army -> what last went wrong in it, as she has said it
        # hut of hers -> the tree she ordered it for; trees no place is left at; her stockpiles and her quarries
        # in the list of this view; ware -> the pieces she keeps of it
        self.hut_tree, self.full_trees, self.piles, self.quarries, self.keep = {}, set(), [], [], {}
        self.grove_seen = (
            None  # (her trees, what else the answer hangs on, the answer) of tree_with_room
        )
        self.said_for = {}  # what a line was last said for, by the kind of line (once_for)
        self.castles = {}  # place -> the tile of its keep, asked of the game once per match
        # of this view, from the list of every building: the tile in front of every door, every building's footprint,
        # and where her granaries and her woodcutters' huts stand
        self.doors, self.other_doors, self.built = None, None, []
        self.stores, self.huts = [], []
        # what her fighters were last told; what she last said of each thing they do - mode -> (reason, place,
        # building) -; what her council played first of all at her last view; the tick of her last line about her guard
        self.council = army.Council(self.learnt, fight=self._live_fight())
        self.council.strikes.aims.frozen = self.frozen
        self.council.strikes.sync_storm = self._wants_sync_storm()
        if getattr(self, "riders", None) is None:
            self.riders = riders.Riders()
        else:
            self.riders.reset()
        self._owned_rider_ids = set()
        self._worker_hunt_targets = {}
        self._worker_hunt_slots = {}
        self._worker_hunt_mode = {}
        self._worker_hunt_dest = {}
        self._worker_hunt_leg = {}
        self._worker_hunt_spot = {}
        self._worker_hunt_woven_final = set()
        self._worker_hunt_idle_stall = {}
        self._worker_hunt_no_way = set()
        self._pending_worker_hunt = {}
        self._ledger_synced_obs = {}
        self._last_garrison_walk_ok = True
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
        # her household leaves by her reckoning, the inns that pay now, whether she brews her ale herself, and for
        # each ware she bought beside wood the stock, the tick and the pieces of a purchase that has not shown in
        # her store yet
        self.food_brought, self.gold_left, self.inns_due, self.own_ale = None, None, 0, False
        self.awaited = {}
        self.fear_plan, self.variety_target, self.opening_strategy = None, None, None
        self._opening_start_sig = None
        self._opening_start_gold = 0
        self._start_gold_seen = 0
        self._peak_gold_seen = 0
        self._road_reach_cache = {}
        self._road_reach_rev = None
        self._fortress_terrain_cache = None
        if self._probe_rules and not self._explicit_rules:
            self._set_rules(corpus.VANILLA)
            self._sync_types_for_rules()
            self._rules_probed = False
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
        self.market_pending = {}
        self._market_expired_ops = []
        self._observed_enemy_deaths = {}
        self._prev_raider_unit_targets = {}
        self._enemy_walls_cache = None
        self._last_emplacement_choice = None
        # the wood her builds of the month that runs took, and of the month before (None: no month behind her)
        self.wood_built, self.wood_most = 0, None
        self.ended = None  # the month that ended with this view (books)
        self.asked = (
            None  # her last recruit order until her next view tells what the game took of it
        )
        # unit type -> recruits the game took that the eye does not show yet / the eye's count at her last view / how many of
        # them have come in this match
        self.coming, self.shown, self.had = {}, {}, {}
        # the assassins of her enemies (F14 seen-only):
        # his_shown: nr -> owner currently visible; his_known: (owner, nr) -> {"uid", "last_pos", "last_tick"}
        # retained through fog/blind observations; his_met / his_fell: enemy -> seen / retired counts;
        # his_home: enemy -> (met_then, seen_at_castle_then) when a soldier last stood before his lord.
        self.his_shown, self.his_fell, self.his_home = {}, {}, {}
        self.his_known, self.his_met = {}, {}
        self._assassin_obs_tick = None
        self._assassin_obs_epoch = self._load_epoch
        # legacy attributes kept initialized for backwards compatibility; F14 never guesses from self.had or AI files
        self.his_raised, self.raised_was, self.posts = {}, 0, set()
        self.at_once = 0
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

    def name(self, code):
        """The game's German name; where the lexicon has none (it then hands back the code name), the building table's."""
        name = self.names.get(self.types[code], code)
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
                "ai_type": p["ai_type"],
                "current_ai": p[
                    "current_ai"
                ],  # on a place that is hers the AI type reads 0; this names who sat there
                "population": p.get("population", 0),
                "housing": p.get("housing", 0),
            }
            for p in view["players"]
            if p["slot"] in held
        ]

    def her(self, view):
        """Her place as this view shows it, or None."""
        return ([p for p in view["players"] if p["slot"] == self.slot] or [None])[0]

    def _close_journal(self):
        """Explicitly flush and close any open snapshot gzip stream and record handle."""
        journal = getattr(self, "journal", None)
        if journal is None:
            return
        stream = getattr(journal, "stream", None)
        stream_file = getattr(stream, "file", None)
        if stream_file is not None:
            try:
                stream_file.flush()
            except OSError:
                pass
        rec = getattr(journal, "record", None)
        if rec is not None and hasattr(rec, "close"):
            try:
                rec.close()
            except OSError:
                pass
        try:
            journal.close()
        except OSError:
            pass

    def leave(self):
        """The game left the match she was in (a menu, a load, the end) - or her place is no longer hers to play."""
        had_match = self.last is not None
        try:
            if had_match and not self.outside:
                self.note("event", self.last["tick"], name="match_left")
        finally:
            self.outside = True
            self.unclaim()
            stream = getattr(getattr(self, "journal", None), "stream", None)
            if had_match or getattr(stream, "file", None) is not None:
                self._close_journal()

    def unclaim(self):
        """Her place gives the buildings its slaves went at free: it has left the match, lost its keep, or begins a
        new match - the game gives a building's number to the next building, and a place that is gone raids nothing."""
        place = getattr(self, "slot", None)
        if place is not None:
            self.board.pop(place, None)
            self.fronts.pop(place, None)
            if getattr(self, "campaigns", None) is not None:
                self.campaigns.pop(place, None)
            self.rest_hand()

    def rest_hand(self):
        """Her quick hand has nobody of this place to look after any more, and nobody to raise for it."""
        if self.press is not None:
            self.press.send_out(self.slot, {})
            self.press.stay(self.slot, {})
            self.press.weave(self.slot, {})
            self.press.enlist(self.slot, None)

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

    def _open_yield_memory_file_lock(self):
        """Acquire an OS kernel exclusive file lock alongside `yield_memory_path`.

        Uses blocking OS locks (`msvcrt.locking` on Windows, `fcntl.flock` on POSIX) so there
        is zero busy-waiting / `time.sleep`, instant handoff under contention, and guaranteed
        kernel lock release if a process terminates unexpectedly.
        """
        lock_path = f"{self.yield_memory_path}.lock"
        lock_dir = os.path.dirname(os.path.abspath(lock_path))
        if lock_dir:
            os.makedirs(lock_dir, exist_ok=True)
        fh = open(lock_path, "a+b")
        try:
            fh.seek(0)
            if os.name == "nt":
                import msvcrt

                if os.path.getsize(lock_path) == 0:
                    fh.write(b"\x00")
                    fh.flush()
                    fh.seek(0)
                msvcrt.locking(fh.fileno(), msvcrt.LK_LOCK, 1)
            else:
                import fcntl

                fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
            return fh
        except Exception:
            fh.close()
            raise

    @staticmethod
    def _close_yield_memory_file_lock(fh):
        """Release and close an OS kernel lock handle acquired by `_open_yield_memory_file_lock`."""
        try:
            if os.name == "nt":
                import msvcrt

                fh.seek(0)
                msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl

                fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
        finally:
            fh.close()

    def _save_yield_memory_merged(self):
        """Reload concurrent `yield_memory.json` entries from disk, merge only this seat's
        newly observed sufficient statistics, and persist atomically via temp file + `os.replace()`
        under BOTH an in-process thread lock and an OS kernel file lock."""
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

    def closing(self, reason="game_closed"):
        """The game or starter has ended: write the closing line of the match record and close snapshots."""
        try:
            if self.last is not None:
                event_name = reason if reason in record.EVENTS else "game_closed"
                self.note("event", self.last["tick"], name=event_name)
            if not self.frozen and self.yield_memory_path and self.yield_mem.cell_count() > 0:
                try:
                    self._save_yield_memory_merged()
                except OSError:
                    pass
        finally:
            self._close_journal()

    def enforce_fairness_view(self, view):
        """Enforce active `engine_config.fairness_profile` directly on live `eye.json` views:
        strips hidden enemy killing pits (67) / pitch ditches (68) and private enemy economy fields,
        and warns once if `fair_human_strict` requests camera-frustum fog not exposed by `eye.json`."""
        gate = getattr(self, "fairness_gate", None)
        if gate is None or not isinstance(view, dict):
            return view
        profile = getattr(self, "fairness_profile", "")
        if (
            profile == "fair_human_strict"
            and getattr(self, "engine_config", None) is not None
            and view.get("view") == MATCH_VIEW
        ):
            self.once(
                "Fairness profile 'fair_human_strict': trap & private-economy filtering enforced; "
                "camera-frustum fog requires L0 SeatView camera coordinates (not emitted by eye.json)."
            )
        if profile == "godmode_dev":
            return view
        own_slot = self.slot if self.slot is not None else self.fixed_slot
        if own_slot is None:
            return view
        raw_players = view.get("players")
        view_allies = None
        if isinstance(raw_players, list):
            by_slot = {p["slot"]: p for p in raw_players if isinstance(p, dict) and "slot" in p}
            her = by_slot.get(own_slot)
            if her is not None and "team" in her:
                her_team = her.get("team")
                view_allies = tuple(
                    p["slot"]
                    for p in by_slot.values()
                    if p["slot"] != own_slot
                    and her_team is not None
                    and her_team > 0
                    and p.get("team") == her_team
                )
        friendly_slots = {
            own_slot,
            *(view_allies if view_allies is not None else (getattr(self, "_allies", ()) or ())),
        }
        filtered = dict(view)
        raw_buildings = view.get("buildings")
        if isinstance(raw_buildings, dict):
            hidden_ids = _FAIRNESS_HIDDEN_TRAP_IDS
            clean_b = {}
            for key, count in raw_buildings.items():
                parts = str(key).split(":")
                if len(parts) == 2 and parts[0].isdigit() and parts[1].isdigit():
                    btype = int(parts[1])
                    if btype in hidden_ids and int(parts[0]) not in friendly_slots:
                        continue
                clean_b[key] = count
            filtered["buildings"] = clean_b
        raw_units = view.get("units")
        if isinstance(raw_units, dict):
            hidden_unit_types = (army.ASSASSIN, _FAIRNESS_TUNNELER_TYPE)
            clean_u = {}
            for key, count in raw_units.items():
                parts = str(key).split(":")
                if len(parts) == 2 and parts[0].isdigit() and parts[1].isdigit():
                    utype = int(parts[1])
                    if utype in hidden_unit_types and int(parts[0]) not in friendly_slots:
                        continue
                clean_u[key] = count
            filtered["units"] = clean_u
        if isinstance(raw_players, list):
            public_keys = _FAIRNESS_PUBLIC_FOREIGN_PLAYER_KEYS
            clean_p = []
            for p in raw_players:
                if isinstance(p, dict) and p.get("slot") != own_slot:
                    clean_p.append({k: v for k, v in p.items() if k in public_keys})
                else:
                    clean_p.append(p)
            filtered["players"] = clean_p
        return filtered

    def enforce_fairness_buildings(self, buildings):
        """Filter hidden enemy traps (killing pits 67 / pitch ditches 68) from `seen['buildings']`.

        Handles the live bridge table shape `{"columns": [...], "rows": [...]}` returned by
        `Player.lists()` (without mutating the input or `MatchCache`) as well as list-of-dicts.
        """
        gate = getattr(self, "fairness_gate", None)
        if gate is None or getattr(self, "fairness_profile", "") == "godmode_dev":
            return buildings
        own_slot = self.slot if self.slot is not None else self.fixed_slot
        if own_slot is None:
            return buildings
        friendly_slots = {own_slot, *(getattr(self, "_allies", ()) or ())}
        hidden_ids = _FAIRNESS_HIDDEN_TRAP_IDS
        if isinstance(buildings, dict) and "columns" in buildings and "rows" in buildings:
            columns = buildings["columns"]
            owner_idx = (
                columns.index("owner")
                if "owner" in columns
                else (columns.index("besitzer") if "besitzer" in columns else None)
            )
            type_idx = (
                columns.index("type")
                if "type" in columns
                else (columns.index("typ") if "typ" in columns else None)
            )
            if owner_idx is None or type_idx is None:
                return buildings
            orig_rows = buildings["rows"]
            # Fast-path: short-circuit on type_idx first (99%+ rows are non-traps); zero dict/column
            # allocation when no enemy traps are present in the snapshot.
            rows = [
                row
                for row in orig_rows
                if not (row[type_idx] in hidden_ids and row[owner_idx] not in friendly_slots)
            ]
            if len(rows) == len(orig_rows):
                return buildings
            return {"columns": list(columns), "rows": rows}
        if isinstance(buildings, list):
            filtered = [
                b
                for b in buildings
                if not (
                    isinstance(b, dict)
                    and b.get("type") in hidden_ids
                    and b.get("owner") not in friendly_slots
                )
            ]
            if len(filtered) == len(buildings):
                return buildings
            return filtered
        return buildings

    def enforce_fairness_units(self, units):
        """Filter hidden underground enemy tunnelers (OpenSHC states {3, 4, 9}) from `seen['units']`
        BEFORE `situation.units_seen()` discards enemy unit state.

        Handles the live bridge table shape `{"columns": [...], "rows": [...]}` without mutating
        the input or shared `MatchCache`, as well as list-of-dicts.
        """
        gate = getattr(self, "fairness_gate", None)
        if gate is None or getattr(self, "fairness_profile", "") == "godmode_dev":
            return units
        own_slot = self.slot if self.slot is not None else self.fixed_slot
        if own_slot is None:
            return units
        friendly_slots = {own_slot, *(getattr(self, "_allies", ()) or ())}
        tunneler_type = _FAIRNESS_TUNNELER_TYPE
        underground_states = _FAIRNESS_TUNNELER_UNDERGROUND_STATES
        fighting_states = _FAIRNESS_FIGHTING_STATES
        if isinstance(units, dict) and "columns" in units and "rows" in units:
            columns = units["columns"]
            owner_idx = (
                columns.index("owner")
                if "owner" in columns
                else (
                    columns.index("besitzer")
                    if "besitzer" in columns
                    else (columns.index("herr") if "herr" in columns else None)
                )
            )
            type_idx = (
                columns.index("type")
                if "type" in columns
                else (
                    columns.index("typ")
                    if "typ" in columns
                    else (columns.index("art") if "art" in columns else None)
                )
            )
            state_idx = (
                columns.index("state")
                if "state" in columns
                else (columns.index("zustand") if "zustand" in columns else None)
            )
            if owner_idx is None or type_idx is None or state_idx is None:
                return units
            rev_idx = columns.index("revealed") if "revealed" in columns else None
            fight_idx = columns.index("is_fighting") if "is_fighting" in columns else None
            orig_rows = units["rows"]
            rows = []
            dropped = False
            for row in orig_rows:
                if (
                    row[type_idx] == tunneler_type
                    and row[owner_idx] not in friendly_slots
                    and row[state_idx] in underground_states
                ):
                    revealed = bool(row[rev_idx]) if rev_idx is not None else False
                    fighting = (
                        bool(row[fight_idx])
                        if fight_idx is not None
                        else (row[state_idx] in fighting_states)
                    )
                    if not revealed and not fighting:
                        dropped = True
                        continue
                rows.append(row)
            if not dropped:
                return units
            return {"columns": list(columns), "rows": rows}
        if isinstance(units, list):
            filtered = []
            dropped = False
            for u in units:
                if isinstance(u, dict):
                    ut = u.get("type", u.get("typ", u.get("art")))
                    owner = u.get("owner", u.get("besitzer", u.get("herr")))
                    state = u.get("state", u.get("zustand"))
                    if (
                        ut == tunneler_type
                        and owner not in friendly_slots
                        and (
                            state in underground_states
                            or u.get("underground") is True
                            or u.get("is_underground") is True
                            or u.get("digging_underground") is True
                            or u.get("tunneler_underground") is True
                            or u.get("tunneler_finished_digging") == 2
                            or u.get("tunnelerFinishedDigging") == 2
                        )
                        and u.get("revealed") is not True
                        and u.get("is_fighting") is not True
                        and state not in fighting_states
                    ):
                        dropped = True
                        continue
                filtered.append(u)
            if not dropped:
                return units
            return filtered
        return units

    def enforce_fairness_seen(self, seen):
        """Return a shallow copy of `seen` with hidden enemy traps stripped from `seen['buildings']`
        and underground enemy tunnelers stripped from `seen['units']` without mutating `seen` or
        any shared `MatchCache` table."""
        if not seen or not isinstance(seen, dict):
            return seen
        new_buildings = (
            self.enforce_fairness_buildings(seen["buildings"]) if "buildings" in seen else None
        )
        new_units = self.enforce_fairness_units(seen["units"]) if "units" in seen else None
        b_changed = "buildings" in seen and new_buildings is not seen["buildings"]
        u_changed = "units" in seen and new_units is not seen["units"]
        if not b_changed and not u_changed:
            return seen
        out = dict(seen)
        if b_changed:
            out["buildings"] = new_buildings
        if u_changed:
            out["units"] = new_units
        return out

    def step(self, view):
        """One view of the eye. A command that went in without her stamp stops her, whichever answer told of it."""
        self._ensure_mind_for_view(view)
        view = self.enforce_fairness_view(view)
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
            if (
                self.last is not None
                and view.get("seed") == self.last.get("seed")
                and view.get("map") == self.last.get("map")
            ):
                tick = view.get("tick")
                if tick is not None:
                    self.outside_tick = (
                        tick if self.outside_tick is None else max(self.outside_tick, tick)
                    )
            self.leave()
            return None
        if self.came_in(view):
            self.enter(view, self.load_seen(view))
        self.outside = False
        self.outside_tick = None
        self.last = view
        self._press_epoch = getattr(self.press, "epoch", None)
        self.met[view.get("seed")] = view["tick"]
        if self.leaving:
            self.let_go(view)
        if self.stopped or self.watching:
            return None
        if self.slot is None and not self.find_place(view):
            return None
        self._ensure_mind_for_view(view)
        view = self.enforce_fairness_view(view)
        players = {p["slot"]: p for p in view.get("players") or ()}
        her = players.get(self.slot)
        her_team = her.get("team") if her is not None else None
        self._allies = (
            tuple(
                p["slot"]
                for p in players.values()
                if p["slot"] != self.slot
                and her_team is not None
                and her_team > 0
                and p.get("team") == her_team
            )
            if her is not None
            else ()
        )
        # nothing is asked of a game and nothing written into it for a place that is nobody's, and nothing is written
        # before her keep is found in the game's own list
        if not (self.fits(view) and self.located(view)):
            return None
        sat = self.sat
        if not (self.seated(view) and sat and self.supplied(view)) or self.stopped:
            return None  # the view that shows the place as hers ends with that: she takes stock and plays from the next
        self.took, self.waited, self.glanced, began = {}, (0, 0.0), 0.0, self.clock()
        try:
            with self.part("lists"):
                seen, trouble = self.look(view)
                self.snapshot(seen)
                seen = self.enforce_fairness_seen(seen)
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
        """True while the eye shows fighters/siege of hers, a mercenary post, or Euro barracks+armoury."""
        mine = situation.owned(view["units"], self.slot)
        if any(
            mine.get(kind)
            for kind in (
                *situation.MELEE,
                *situation.RANGED,
                *situation.SIEGE_RELOADABLE,
                siege.facts.BATTERING_RAM,
                siege.facts.BALLISTA,
                siege.facts.MANGONEL,
                siege.facts.ENGINEER,
            )
        ):
            return True
        b = situation.owned(view["buildings"], self.slot)
        return bool(
            b.get(army.POST_TYPE)
            or b.get(siege.facts.ENGINEERS_GUILD_TYPE)
            or (b.get(siege.facts.BARRACKS_TYPE) and b.get(siege.facts.ARMOURY_TYPE))
        )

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
        return dict(seen, due=due, view_tick=tick), None

    @staticmethod
    def _neutralize_reachable(table, *, mask_uid=False):
        """Return a shallow copy of a bridge table with observer-dependent columns (`reachable`,
        `stone_ammo`, and `uid` on unit tables) reset to -1 (unknown) so another seat's masked
        view never leaks."""
        columns = table.get("columns") or []
        masked = ("reachable", "stone_ammo", "uid") if mask_uid else ("reachable", "stone_ammo")
        idxs = [columns.index(c) for c in masked if c in columns]
        if not idxs:
            return table
        rows = []
        for row in table.get("rows") or ():
            r = list(row)
            for idx in idxs:
                r[idx] = -1
            rows.append(r)
        return {"columns": list(columns), "rows": rows}

    @staticmethod
    def _has_own_reloadable_siege(units_table, slot):
        """True when `slot` owns at least one reloadable siege engine in `units_table`."""
        if slot is None or not isinstance(units_table, dict):
            return False
        cols = units_table.get("columns") or ()
        if "owner" not in cols or "type" not in cols:
            return False
        o_idx, t_idx = cols.index("owner"), cols.index("type")
        reloadable = situation.SIEGE_RELOADABLE
        return any(
            row[o_idx] == slot and row[t_idx] in reloadable for row in units_table.get("rows") or ()
        )

    def lists(self, tick):
        """Every unit and every building of the map as the game holds them at this moment, the tiles that burn - as the bridge
        writes them down with the two -, and the tick they are of."""
        tel = getattr(self, "_seat_telemetry", None)
        cache = self.match_cache
        if cache is not None and cache.lists_cache is not None:
            cached_tick, cached_seen = cache.lists_cache
            if cached_tick == tick:
                reused = None
                if cache.lists_owner == self.slot:
                    reused = dict(cached_seen)
                else:
                    seat_map = getattr(cache, "lists_by_seat", None)
                    if seat_map is not None and (tick, self.slot) in seat_map:
                        reused = dict(seat_map[(tick, self.slot)])
                    elif not self._has_own_reloadable_siege(cached_seen.get("units"), self.slot):
                        reused = {
                            **cached_seen,
                            "units": self._neutralize_reachable(
                                cached_seen["units"], mask_uid=True
                            ),
                            "buildings": self._neutralize_reachable(cached_seen["buildings"]),
                        }
                if reused is not None:
                    if tel is not None:
                        obs_t = reused.get("tick")
                        obs_i = int(obs_t) if obs_t is not None else int(tick)
                        tel["cache_hits"] = int(tel.get("cache_hits", 0)) + 1
                        tel["last_obs_tick"] = obs_i
                        tel["snapshot_age"] = max(0, int(tick) - obs_i)
                    return reused
        units, buildings = self.hands.everything(self.read_file, self.home)
        taken, units = record.tables.table(units, record.tables.UNIT_COLUMNS)
        buildings = record.tables.table(buildings, record.tables.BUILDING_COLUMNS)[1]
        flames = self.read_file("feuer.txt")
        taken = tick if taken is None else taken
        if tel is not None:
            tel["live_reads"] = int(tel.get("live_reads", 0)) + 1
            tel["last_obs_tick"] = int(taken)
            tel["snapshot_age"] = max(0, int(tick) - int(taken))
        result = {
            "tick": taken,
            "requested_tick": tick,
            "units": units,
            "buildings": buildings,
            "flames": flames,
        }
        if cache is not None:
            if cache.lists_cache is None or cache.lists_cache[0] != tick:
                cache.lists_cache = (tick, result)
                cache.lists_owner = self.slot
                cache.lists_by_seat = {(tick, self.slot): result}
            else:
                if not hasattr(cache, "lists_by_seat") or cache.lists_by_seat is None:
                    cache.lists_by_seat = {}
                cache.lists_by_seat[(tick, self.slot)] = result
        return dict(result)

    def snapshot(self, seen):
        """Beside the record: the lists she has just had, when a snapshot is due. They hold what no player sees."""
        if seen and seen["due"]:
            cache = self.match_cache
            if cache is not None:
                snap_key = (self.slot, seen.get("view_tick", seen["tick"]), seen["tick"])
                if snap_key in cache.snapped_ticks:
                    return
                if len(cache.snapped_ticks) > 128:
                    cache.snapped_ticks.clear()
                cache.snapped_ticks.add(snap_key)
            self.note(
                "snapshot",
                seen["tick"],
                all_knowing=True,
                units=seen["units"],
                buildings=seen["buildings"],
            )

    def came_in(self, view):
        """True when this view is her first of a match - or of the match as a load left it.
        A brief Esc/menu pause (`view != MATCH_VIEW`) preserves static match state on held computer
        seats when the same match resumes at the same or later tick without a load; on human seats
        (where the eye keeps no seat, so loading a later save leaves no sign) we re-enter after a menu."""
        last = self.last
        if last is None:
            return True
        if view.get("seed") != last.get("seed") or view.get("map") != last.get("map"):
            return True  # another match
        if self.outside:
            if not self.sat:
                return True
            if self.outside_tick is not None and view["tick"] < self.outside_tick:
                return True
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

    def _resolve_match_uid(self, loaded, *, tick=None):
        """Resolve per-match-attempt journal UID so mirrored same-seed runs never cross-contaminate.

        In `--frozen` competitive mode without an explicit static UID, leaving to a menu/lobby
        (`self.outside`) or restarting at tick <= 20 ALWAYS rotates to a fresh attempt UID so a
        restarted match with the same `(seed, map)` never reopens a prior journal or inherits a halt.
        """
        if self.match_uid is not None:
            self._active_match_uid = self.match_uid
            return self._active_match_uid
        uid_file = getattr(self, "_match_uid_file", None)
        if uid_file and os.path.isfile(uid_file):
            try:
                raw_uid = io.open(uid_file, encoding="utf-8").read().strip()
                if raw_uid:
                    self._active_match_uid = raw_uid
                    return self._active_match_uid
            except OSError:
                pass
        if self.frozen:
            fresh_restart = (
                not loaded
                or self.outside
                or self._active_match_uid is None
                or (tick is not None and tick <= 20)
            )
            if fresh_restart:
                self._active_match_uid = "frozen-%s" % new_id()
            return self._active_match_uid
        self._active_match_uid = None
        return None

    def enter(self, view, loaded=False):
        """She comes into a match. Whatever she knew of the one before is dropped, and the record is settled first: the
        one that tells of this very match, found by the mark the game gives a match, or a new one.
        self.came says how she came: "fresh" (she sees the match from its start), "unrecorded" (it was under way and she
        has no record of it), "resumed" (she has its record) or "loaded" (she has its record, and the match stood further
        once than it does now, or she has seen the load: `loaded`). Which part of the record the match goes on from she
        reckons here, once, and writes it down (record.coming_back)."""
        seed, tick = view.get("seed"), view["tick"]
        before = self.met.get(seed)
        if loaded:
            self._load_epoch += 1
        attempt_uid = self._resolve_match_uid(loaded, tick=tick)
        self.new_match()
        self.say("Gefecht auf der Karte „%s“ (Takt %d)." % (view.get("map"), tick))
        if self.journal is not None:
            find_kw = {}
            if attempt_uid is not None and _accepts_kwarg(self.journal.find, "match_uid"):
                find_kw["match_uid"] = attempt_uid
            if _accepts_kwarg(self.journal.find, "frozen_runtime"):
                find_kw["frozen_runtime"] = bool(self.frozen)
            found = self.journal.find(seed, view.get("map"), **find_kw)
        else:
            found = None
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
            resume_kw = {}
            if attempt_uid is not None and _accepts_kwarg(self.journal.resume, "match_uid"):
                resume_kw["match_uid"] = attempt_uid
            if _accepts_kwarg(self.journal.resume, "frozen_runtime"):
                resume_kw["frozen_runtime"] = bool(self.frozen)
            self.journal.resume(path, lines, tick, parent, **resume_kw)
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
            enter_kw = {}
            if attempt_uid is not None and _accepts_kwarg(self.journal.enter, "match_uid"):
                enter_kw["match_uid"] = attempt_uid
            if _accepts_kwarg(self.journal.enter, "frozen_runtime"):
                enter_kw["frozen_runtime"] = bool(self.frozen)
            self.journal.enter(view, self.places(view), **enter_kw)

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
                    if line["wanted"] == growth.HUT and spot and line.get("around"):
                        self.hut_tree[spot] = tuple(line["around"])  # the tree she ordered it for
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
            self.mason = mason.Mason(
                (tuple(tile), out, bool(bridge)), self.ring_plans, rules=self._eco_rules()
            )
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
            cache = self.match_cache
            primary = mine[0]
            if cache is not None and primary in cache.keeps:
                first_kind = cache.keeps[primary]
            else:
                first_kind = self.hands.where(primary, everyone=True)
                if cache is not None and first_kind:
                    cache.keeps[primary] = first_kind
            keeps = [b for b in first_kind if b[1] == self.slot]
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
            everyone = []
            for kind in self.keep_types(view):
                if kind == primary:
                    rows = first_kind
                elif cache is not None and kind in cache.keeps:
                    rows = cache.keeps[kind]
                else:
                    rows = self.hands.where(kind, everyone=True)
                    if cache is not None and rows:
                        cache.keeps[kind] = rows
                everyone.extend(rows)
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

    def _fetch_prices(self):
        """Read market sale and buying price tables in a single batched peek round-trip."""
        lines = self.hands.send(
            [
                {"peek": hands.SALE_PRICES, "worte": hands.WARE_COUNT},
                {"peek": hands.BUY_PRICES, "worte": hands.WARE_COUNT + 1},
            ]
        )
        if not any("PEEK" in line for line in lines):
            raise hands.NoAnswer("PEEK")
        return hands.sale_prices(lines, hands.SALE_PRICES), hands.sale_prices(
            lines, hands.BUY_PRICES
        )

    def supplied(self, view):
        """The trees of the map, what her buildings cost, what the market pays and where stone and iron ore lie -
        asked once per match, when the place is hers. Nothing of it is a guess (Daniel 25.12.2026): the costs and the
        prices are the game's own tables, the trees and the deposits the game's own map."""
        tick = view["tick"]
        if self.stopped:
            return False
        if self._probe_rules and not self._rules_probed:
            self.probe_balance(view)
            if self.stopped:
                return False
        cache = self.match_cache
        # Fetch deposits first (rohstoffkarte also writes abzug/baeume.txt in the exact same command,
        # avoiding a separate opening tree_list() dump and sharing across all seats on MatchCache).
        if self.deposits is None:
            if cache is not None:
                if cache.all_deposits is None:
                    self.hands.ask(
                        {
                            "rohstoffkarte": {
                                "x0": 0,
                                "y0": 0,
                                "x1": hands.MAP_TILES - 1,
                                "y1": hands.MAP_TILES - 1,
                            }
                        },
                        "ROHSTOFFKARTE",
                    )
                    cache.all_deposits = hands.deposits(self.read_file("rohstoffe.txt"))
                    cache.store_baeume(tick, self.read_file("baeume.txt"))
                self.deposits = {
                    kind: [t for t in tiles if hands.distance(t, self.home) <= self.reach]
                    for kind, tiles in cache.all_deposits.items()
                }
            else:
                self.deposits = self.hands.resources(self.read_file, self.home, self.reach)
                if self.trees is None:
                    self.trees = hands.trees(self.read_file("baeume.txt"))
                    self._trees_tick = tick
                    self.say("%d Bäume auf der Karte gelesen." % len(self.trees))
                    self.note("event", tick, name="trees_read", trees=len(self.trees))
        if self.trees is None:
            if cache is not None:
                self.trees = cache.trees(self.hands, self.read_file, tick, same_week=True)
            else:
                self.trees = self.hands.tree_list(self.read_file)
            self._trees_tick = tick
            self.say("%d Bäume auf der Karte gelesen." % len(self.trees))
            self.note("event", tick, name="trees_read", trees=len(self.trees))
        codes = tuple(
            dict.fromkeys(
                PLAN
                + tuple(c for c in COMFORTS + SAFETY + STORES if c in self.types)
                + tuple(c for c in self.types if c in self.table)
            )
        )
        unknown = [code for code in codes if code not in self.price]
        if unknown:
            if cache is not None:
                missing = [code for code in unknown if self.types[code] not in cache.costs]
                if missing:
                    fetched = self.hands.costs([self.types[code] for code in missing])
                    cache.costs.update(fetched)
                prices = cache.costs
            else:
                prices = self.hands.costs([self.types[code] for code in unknown])
            for code in unknown:
                price = prices.get(self.types[code])
                if price is None:
                    if code not in PLAN:
                        w, st, ir, pi, g = self.rules.building_cost(code)
                        price = {
                            "wood": int(w),
                            "stone": int(st),
                            "iron": int(ir),
                            "pitch": int(pi),
                            "gold": int(g),
                        }
                    else:
                        self.once("Das Spiel nennt keine Baukosten für %s." % self.name(code))
                        return False
                self.price[code], self.cost[code] = price, price["wood"]
        if self.prices is None:
            if cache is not None and cache.prices is not None:
                self.prices = dict(cache.prices)
                self.buying = dict(cache.buying)
            else:
                lots, buy_lots = self._fetch_prices()
                if not lots:
                    self.once(
                        "Das Spiel nennt keine Verkaufspreise. Ohne sie kann SamurAI nicht rechnen, was sich lohnt, und "
                        "baut nicht."
                    )
                    return False
                self.prices = {ware: gold / economy.LOT for ware, gold in lots.items()}
                self.buying = {w: gold / economy.LOT for w, gold in buy_lots.items()}
                if cache is not None:
                    cache.prices = dict(self.prices)
                    cache.buying = dict(self.buying)
        if not self.costs_noted:
            self.costs_noted = True
            self.note("event", tick, name="costs_read", costs=dict(self.cost))
            active_names = self.active_names()
            known = {active_names[w]: self.prices[w] for w in active_names if w in self.prices}
            self.note("event", tick, name="prices_read", prices=known)
            stone, iron = (len(self.deposits[kind]) for kind in ("stone", "iron"))
            self.note("event", tick, name="deposits_read", stone=stone, iron=iron)
            sold = ", ".join(
                "%s %g" % (WARES[ware][0], self.prices[ware])
                for ware in sorted(self.active_chains(), key=lambda w: -self.prices.get(w, 0))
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
        ends are written to, next to her records. Said once, also when she has none.

        When `self.frozen` is True, NEVER loads mutable experience files from disk — uses only an
        explicitly pinned immutable prior matching `(balance_fingerprint, policy_fingerprint)` if
        provided, otherwise defaults to a clean empty prior."""
        if self.frozen:
            if self._pinned_prior_matches(getattr(self, "_frozen_prior", None)):
                prior_known = copy.deepcopy(self._frozen_prior.get("known") or {})
                counted = {int(k): float(v) for k, v in prior_known.items()}
                months = int(self._frozen_prior.get("months", 0) or 0)
                self.known = dict(counted)
            else:
                counted, months = {}, 0
                self.known = {} if self._frozen_prior is not None else dict(self.told_worth)
        else:
            counted, months = experience(
                self.experience, self.effective_game_key(), rules=self.rules
            )
            self.known = {**self.told_worth, **counted}
        active_names = self.active_names()
        told = {
            active_names[ware]: round(gold, 1)
            for ware, gold in self.known.items()
            if ware in active_names
        }
        self.note("event", tick, name="experience_read", months=months, worth=told)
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
        numbers = ", ".join("%s %d Gold" % (WARES[w][0], round(self.known[w])) for w in best)
        self.say("Aus %s weiß sie, was ein Arbeiter im Monat bringt: %s." % (where, numbers))

    def _estimate_chain_distance(self, ware):
        """Estimate candidate placement distance `way` (tiles) for the next workplace of `ware`."""
        depot = self.depot() if self.home else None
        granary = self.stores[0] if getattr(self, "stores", None) else depot
        if ware == works.STONE and depot is not None:
            tiles = self.open_deposits("stone") or ((self.deposits or {}).get("stone") or ())
            if tiles:
                nearest = hands.nearest(tiles, depot)
                return max(4.0, float(hands.distance(nearest, depot)))
        if ware == works.IRON and depot is not None:
            tiles = self.open_deposits("iron") or ((self.deposits or {}).get("iron") or ())
            if tiles:
                nearest = hands.nearest(tiles, depot)
                return max(4.0, float(hands.distance(nearest, depot)))
        if ware == works.PITCH and depot is not None:
            tiles = self.open_deposits("pitch") or ((self.deposits or {}).get("pitch") or ())
            if tiles:
                nearest = hands.nearest(tiles, depot)
                return max(4.0, float(hands.distance(nearest, depot)))
        if ware == works.WOOD and depot is not None:
            tree = None
            if getattr(self, "tree_logs", None):
                tree = self.hut_place()
            elif getattr(self, "trees", None):
                tree = self.tree_with_room()
            if tree is not None:
                return max(4.0, float(hands.distance(tree, depot)))
            return 10.0 + 2.0 * float(len(getattr(self, "huts", None) or ()))
        if ware in (works.FRUIT, works.CHEESE, works.BREAD, works.ALE):
            anchor = granary if ware in (works.FRUIT, works.CHEESE) else depot
            if anchor is not None and getattr(self, "fields", None):
                taken = set(getattr(self, "farms", None) or ())
                free_fields = [t for t in self.fields if t not in taken]
                if free_fields:
                    nearest = hands.nearest(free_fields, anchor)
                    return max(6.0, float(hands.distance(nearest, anchor)))
            farm_cnt = len(getattr(self, "farms", None) or ())
            return 10.0 + 2.5 * float(farm_cnt)
        if ware in (
            works.BOWS,
            works.CROSSBOWS,
            works.SPEARS,
            works.PIKES,
            works.MACES,
            works.SWORDS,
            works.LEATHER,
            works.IRON_ARMOR,
        ):
            if self.shop_plan is not None and ware in WORKSHOPS.values():
                place = self.next_shop(ware)
                if place is not None and place in getattr(self.shop_plan, "ways", {}):
                    w_pair = self.shop_plan.ways[place]
                    return max(4.0, float(sum(w_pair)) / max(1, len(w_pair)))
            return 8.0
        return 14.0

    def _effective_payback_months(self):
        """Resolve active payback horizon in game months from Mind directive or `DURABLE_MONTHS`."""
        directives = self._mind_directives()
        if directives and directives.get("effective_payback_months") is not None:
            try:
                val = float(directives["effective_payback_months"])
                if math.isfinite(val) and val > 0.5:
                    return val
            except (TypeError, ValueError):
                pass
        return float(DURABLE_MONTHS)

    def _value_by_way_live(self, ware, dist, *, fear_level=0):
        """Evaluate balance-agnostic marginal gold/worker/month at distance `dist` via
        `YieldMemory` (when empirical cells exist) + `economy.value_by_way` with live prices."""
        d = max(1.0, float(dist))
        sell_p = (self.prices or {}).get(ware)
        payback_m = self._effective_payback_months()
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
                    fear_level=fear_level,
                    payback_months=payback_m,
                )
                v_at_d = economy.value_by_way(
                    ware,
                    d,
                    rules=self.rules,
                    sell_price=sell_p,
                    fear_level=fear_level,
                    payback_months=payback_m,
                )
                if v_at_50 > 0.0:
                    est *= min(1.0, v_at_d / v_at_50)
            return est
        return economy.value_by_way(
            ware,
            d,
            rules=self.rules,
            sell_price=sell_p,
            fear_level=fear_level,
            payback_months=payback_m,
        )

    def value(self, ware, way=None):
        """The gold a worker of the chain that ends in this ware brings in a month: the mean of her last months
        counted in this match - RECENT of them, because a chain's first workplaces say little about its next one: a
        forest thins, and the farms near her granary are taken first. Before her first month, what her earlier
        matches say; on cold-start or when candidate distance `way` is supplied, uses distance-aware
        `economy.value_by_way` and `YieldMemory` on BOTH Vanilla 1.41 and Ascension 1.2.0."""
        if ware in WORKSHOPS.values() and self.shop_plan is not None and way is None:
            # her workshops stand where the ground was laid out for them: what the next one brings its place says, not
            # the ones of earlier matches, whose men walked two thirds of their time (belege/2026-12-26_werkstaetten/
            # warum_so_wenig.txt), nor the months in which half of hers had not finished a round yet
            place = self.next_shop(ware)
            if place is not None:
                self.place_worth[ware] = self.shop_gold(ware, place)
            if ware in self.place_worth:
                return self.place_worth[ware]
        if way is not None:
            return self._value_by_way_live(ware, way)
        months = self.sums.get(ware)
        if months:
            recent = months[-RECENT:]
            return sum(recent) / len(recent)
        known = self.known.get(ware)
        if known is not None:
            return known
        ym = getattr(self, "yield_mem", None)
        has_ym = ym is not None and ym.cell_count() > 0
        if self._is_non_vanilla() or getattr(self, "_use_physics_priors", False) or has_ym:
            dist = self._estimate_chain_distance(ware)
            if has_ym:
                cell = ym.cell(self.rules, ware, dist)
                if cell is not None and cell.weight_sum > 0.0:
                    return self._value_by_way_live(ware, dist)
            if self._is_non_vanilla() or getattr(self, "_use_physics_priors", False):
                return self._value_by_way_live(ware, dist)
        return None

    def decided(self, tick, code, numbers, around, place, answer, chosen=None):
        """Into the record: what her brain asked for and what for, the numbers it looked at, where, and what the game
        answered. `chosen` is (code, ware, why) when the building is the workplace her reckoning named."""
        because, purpose = dict(numbers), None
        if chosen:
            ware, why = chosen[1:]
            purpose = PURPOSE_OF[why]
            because.update(chain=works.ALL_NAMES[ware], why=why)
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
        if self.stopped:
            return
        self._ensure_mind_for_view(view)
        view = self.enforce_fairness_view(view)
        if not self.due(view):
            return
        self._press_epoch = getattr(self.press, "epoch", None)
        self.led = view["tick"]
        seen, _trouble = self.look(view)  # when it cannot be had, her next look says so
        if seen is None:
            return
        self.last = view
        self.snapshot(seen)
        seen = self.enforce_fairness_seen(seen)
        picture = self.sight(view, seen)
        self.lead(view, picture)
        if not self.mustering and (
            picture["buildings"].get(army.POST_TYPE)
            or (
                picture["buildings"].get(siege.facts.BARRACKS_TYPE)
                and picture["buildings"].get(siege.facts.ARMOURY_TYPE)
            )
        ):
            # a peasant stays at her fire until the game hands out work, once in 200 ticks: whoever comes there while she
            # builds is raised before that (probe 21, 27.12.2026: 85 ticks from one look at place 2 to the next)
            self.muster(view, picture)

    def due(self, view):
        """True when her fighters are to be looked at again in the match this view shows."""
        last = self.last
        min_gap = max(1, int(round(GLANCE * getattr(self, "wits_cadence_scale", 1.0))))
        return bool(
            self.led is not None
            and view["tick"] - self.led >= min_gap
            and view.get("view") == MATCH_VIEW
            and (view.get("seed"), view.get("map")) == (last.get("seed"), last.get("map"))
            and not (self.outside or self.load_seen(view))
            and self.keep_types(view, self.slot)
            and self.leads(view)
        )

    def sight(self, view, seen):
        """The picture of this view for her fighters, and for what she reckons with on her castle (situation.read)."""
        self._ensure_mind_for_view(view)
        view = self.enforce_fairness_view(view)
        tick = view["tick"]
        # the list is looked at for her play only while there is somebody to lead or to wait for
        leading = seen is not None and self.leads(view)
        safe_units = self.enforce_fairness_units(seen["units"]) if leading else None
        units = situation.units_seen(safe_units, self.slot) if leading else None
        # L0 fairness visibility gate: strip unseen enemy assassins BEFORE movement history, reading, or fall tracking
        visible = situation.visible_units(view, units, self.slot) if units else None
        # Exclude visibly dying/corpse units from living tactical counts while preserving cached `_SoldierGrid`
        # and passing full `visible` to `see_fall`
        living_visible = (
            visible.living()
            if hasattr(visible, "living")
            else ([u for u in visible if not u.get("dying")] if visible else None)
        )
        # how everybody has moved since her view before: only a view with the list of units tells
        # - by the list's own tick: it is read some ticks after the view (the seventh checker's U16)
        moves = self.watch.look(seen["tick"], living_visible) if living_visible else None
        stuck = self.watch.stuck
        keeps = self.standing(view)
        live_fight = self._live_fight()
        picture = self._read_situation(view, living_visible, keeps, moves, stuck, self.lords)
        if "_observed_goods" not in picture and isinstance(picture.get("goods"), dict):
            picture["_observed_goods"] = dict(picture["goods"])
        if leading and seen.get("tick") is not None:
            picture["_obs_tick"] = int(seen["tick"])
        picture["fight"] = live_fight
        picture["rules"] = self.rules
        picture["fairness_profile"] = self.fairness_profile
        picture["strict_fairness"] = self.fairness_profile == "fair_human_strict"
        eff_gold_now = int(picture.get("gold", 0) or 0) + int(
            picture.get("pending_start_gold", 0) or 0
        )
        if eff_gold_now > int(getattr(self, "_peak_gold_seen", 0) or 0):
            self._peak_gold_seen = eff_gold_now
        if tick < 400 and eff_gold_now > int(getattr(self, "_start_gold_seen", 0) or 0):
            self._start_gold_seen = eff_gold_now
        self.lords.update(picture["lord_tiles"])
        self.sighted(tick, picture)
        self.foes = [self.castles[place] for place in picture["enemies"] if place in self.castles]
        # the army of each enemy that would have taken most of her men, of all he has had in the field in this
        # match, by kind: what her defence reckons with (army.watch_need)
        for place, kinds in picture["field_kinds"].items():
            if army.harder(kinds, self.field_most.get(place), fight=live_fight, rules=self.rules):
                self.field_most[place] = dict(kinds)
        picture["field_most"] = self.field_most
        # Track verified observable death metadata `(owner, type, pos)` strictly from visible
        # dying/dead states & `dead_units` — NEVER storing or reading foreign engine UIDs
        # (L0 fairness boundary: live `logik.lua` masks foreign UIDs to `-1` and `situation.py`
        # discards them). Slot-reuse resistance uses pure L0 continuity `(owner, type, pos, no_fog_gap)`.
        _death_states = frozenset({111, 112, 113, 114, 115, 116})
        verified_dead_ids = set(picture.get("dead_units") or ())
        verified_dead_meta = {}
        for _u in visible or ():
            _nr = _u.get("nr")
            if _nr is None:
                continue
            if (
                _u.get("dying")
                or (_u.get("state") in _death_states)
                or (_u.get("health") is not None and _u["health"] <= 0)
            ):
                _nr_i = int(_nr)
                verified_dead_ids.add(_nr_i)
                _own = _u.get("owner")
                _typ = _u.get("type")
                _ux = _u.get("x")
                _uy = _u.get("y")
                _pos = (int(_ux), int(_uy)) if (_ux is not None and _uy is not None) else None
                if _own is not None and _typ is not None and _pos is not None:
                    verified_dead_meta[_nr_i] = (int(_own), int(_typ), _pos)
        picture["_verified_dead_ids"] = verified_dead_ids
        picture["_verified_dead_meta"] = verified_dead_meta
        # L0-fair living visible enemy workers for Sovereign worker-hunting harass (strictly from
        # `living_visible`, NEVER raw `view["units"]`, dying corpses, or hidden assassins).
        _enemy_set = set(picture.get("enemies") or ())
        enemy_workers = {}
        for _u in living_visible or ():
            _own = _u.get("owner")
            _typ = _u.get("type")
            _nr = _u.get("nr")
            _ux = _u.get("x")
            _uy = _u.get("y")
            if (
                _nr is not None
                and _own in _enemy_set
                and _typ in takings.WORKERS
                and _ux is not None
                and _uy is not None
            ):
                enemy_workers[int(_nr)] = {
                    "owner": int(_own),
                    "type": int(_typ),
                    "pos": (int(_ux), int(_uy)),
                }
        picture["enemy_workers"] = enemy_workers
        self._update_takings(tick, picture, visible or (), verified_dead_ids)
        self._sync_assassin_epoch(tick)
        if visible:
            self.lock(tick, visible, self.slot)
        if not picture.get("blind") and (
            visible is not None or picture.get("dead_units") or picture.get("keeps")
        ):
            self.see_fall(picture, visible or ())
        if seen and picture["home"] is not None:
            listed = self.enforce_fairness_buildings(seen["buildings"])
            standing = [enemy for enemy in picture["enemies"] if enemy in picture["keeps"]]
            picture["houses"] = raid.houses(listed, standing)
            mine = layout.tiles_of(listed, self.slot)
            picture["estate"] = mine
            picture["struck_unseen"] = self.struck_unseen(tick, picture, listed)
            picture["mine"] = self.houses_were[0]
            picture["doors"] = layout.doors_of(listed, self.slot)
            picture["struck_lately"] = [tile for _tick, tile in self.struck_at]
            self._extract_fortifications(picture, listed)
        if safe_units is not None:
            self._extract_own_siege(picture, safe_units)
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
        picture["his_assassins"] = self.his_assassins(view, picture)
        # no assassin gets to him while her ring is closed
        safe = self.mason.safe(picture["tick"])
        lg = None if safe else army.guard.wanted(picture)
        if lg is not None:
            lg_enemy, lg_num, lg_men = lg
            teams_map = picture.get("teams") or {}
            lg_team = teams_map.get(lg_enemy)
            seen_slots = getattr(self, "_enemy_assassins_seen", ())
            team_seen = any(
                e in seen_slots and (lg_team is None or teams_map.get(e) == lg_team)
                for e in picture.get("enemies", ())
            )
            if not team_seen and lg_men > 10:
                lg = (lg_enemy, lg_num, 10)
        picture["lord_guard"] = lg
        picture["moat"] = self.moat()
        picture["means"] = self.means(view, picture)
        picture["fills"], picture["spades"] = self.fills, self.council.spades(picture)
        if self.slot is not None and "team" in picture:
            teams_full = dict(picture.get("teams") or {})
            teams_full[self.slot] = picture["team"]
            picture["teams"] = teams_full
        picture["ready_combat_units"] = self._combat_unit_count(picture.get("units"))
        picture["critical_job_vacancies"] = self._critical_job_vacancies(view)
        if (
            getattr(self, "rules", None) is not None
            and siege.facts.CATAPULT in self.rules.unit_range
        ):
            picture["catapult_range"] = int(self.rules.unit_range[siege.facts.CATAPULT])
        self.survey(view, picture, seen)
        if getattr(self.roads, "map", None) is not None and not any(
            (picture.get("enemy_wall_tiles") or {}).values()
        ):
            self._extract_enemy_walls(picture)
        self._evaluate_mind(view, picture, living_visible)
        self._refresh_resource_ledger(picture, tick)
        return picture

    def _wants_sync_storm(self):
        """True when stealth storm synchronized departures (`sync_storm=True`) should be active
        (purely derived from `pack.military.role_affinity` — zero hardcoded pack IDs)."""
        pack = getattr(self, "mind_pack", None)
        if pack is None:
            return False
        mil = getattr(pack, "military", None)
        ra = getattr(mil, "role_affinity", None)
        if ra is not None and hasattr(ra, "as_mapping"):
            mapping = ra.as_mapping()
            if mapping:
                top_role = max(mapping.items(), key=lambda kv: kv[1])[0]
                if top_role == "stealth_strike":
                    return True
        return False

    def _update_takings(self, tick, picture, visible, verified_dead_ids):
        """Ingest strictly verified observable deaths into per-seat `self.takings` (L0-fair, frozen-safe)."""
        tb = getattr(self, "takings", None)
        if tb is None:
            return
        epoch = int(getattr(self, "_load_epoch", 0))
        if getattr(self, "_takings_epoch", epoch) != epoch:
            tb.reset(tick=tick)
            self._takings_tracked_units = {}
            self._takings_credited_dead = set()
            self._takings_slot_gen = {}
            self._takings_epoch = epoch
        tb.rules = self.rules
        tb.unit_prices = self._live_unit_prices()
        tb.frozen = bool(self.frozen)
        tpp = army.ticks_per_peasant(picture.get("popularity", 50.0), rules=self.rules)
        if tpp is not None:
            tb.ticks_per_peasant = float(tpp)
        if tb.tick is not None and tick < tb.tick:
            tb.reset(tick=tick)
            self._takings_tracked_units = {}
            self._takings_credited_dead = set()
            self._takings_slot_gen = {}
        # Advance committed raider/harasser unit-ticks per enemy and map active raider unit IDs -> target enemy.
        # Reads real `Raids.marches` + `Raids.goals` (not nonexistent `raids.squads`), `Strikes.squads`,
        # active `harass` campaign, `Riders`, and tracked worker-hunt squads (deduplicated per enemy).
        committed_units_by_enemy = {}
        raider_unit_targets = {}
        houses_map = picture.get("houses") or {}
        keeps = picture.get("keeps") or {}

        def _add_committed(enemy_slot, unit_ids):
            if enemy_slot is None:
                return
            e_i = int(enemy_slot)
            bucket = committed_units_by_enemy.setdefault(e_i, set())
            for uid_nr in unit_ids or ():
                u_i = int(uid_nr)
                bucket.add(u_i)
                raider_unit_targets[u_i] = e_i

        raids_ctrl = getattr(self.council, "raids", None)
        if raids_ctrl is not None:
            for sq in getattr(raids_ctrl, "marches", ()) or ():
                _add_committed(getattr(sq, "enemy", None), getattr(sq, "units", ()))
            for sq in getattr(raids_ctrl, "squads", ()) or ():
                _add_committed(getattr(sq, "enemy", None), getattr(sq, "units", ()))
            for r_nr, house_id in (getattr(raids_ctrl, "goals", None) or {}).items():
                r_i = int(r_nr)
                if r_i in raider_unit_targets:
                    continue
                h_obj = houses_map.get(house_id)
                owner_e = (
                    h_obj.get("owner") if isinstance(h_obj, dict) else getattr(h_obj, "owner", None)
                )
                if owner_e is not None:
                    _add_committed(owner_e, (r_i,))
        for sq in getattr(getattr(self.council, "strikes", None), "squads", ()) or ():
            _add_committed(getattr(sq, "enemy", None), getattr(sq, "units", ()))
        camp_st = getattr(self.council, "_campaign_state", None)
        if (
            camp_st is not None
            and camp_st.mode == "harass"
            and camp_st.target is not None
            and camp_st.unit_ids
        ):
            _add_committed(camp_st.target, camp_st.unit_ids)
        riders_ctrl = getattr(self, "riders", None)
        if riders_ctrl is not None and riders_ctrl.plan is not None and riders_ctrl.assigned:
            _add_committed(riders_ctrl.plan.enemy, riders_ctrl.assigned)
        for wh_nr, wh_slot in (getattr(self, "_worker_hunt_slots", None) or {}).items():
            if wh_slot is not None and int(wh_nr) not in raider_unit_targets:
                _add_committed(wh_slot, (wh_nr,))

        committed = {e: len(u_set) for e, u_set in committed_units_by_enemy.items() if u_set}
        prev_raider_targets = dict(getattr(self, "_prev_raider_unit_targets", None) or {})
        self._prev_raider_unit_targets = dict(raider_unit_targets)
        tb.advance(tick, committed_by_enemy=committed)
        if picture.get("blind"):
            return
        enemies = set(picture.get("enemies") or ())
        death_states = frozenset({111, 112, 113, 114, 115, 116})
        tracked = getattr(self, "_takings_tracked_units", None)
        if tracked is None:
            tracked = self._takings_tracked_units = {}
        credited_dead = getattr(self, "_takings_credited_dead", None)
        if credited_dead is None:
            credited_dead = self._takings_credited_dead = set()
        slot_gen = getattr(self, "_takings_slot_gen", None)
        if slot_gen is None:
            slot_gen = self._takings_slot_gen = {}
        obs_deaths = getattr(self, "_observed_enemy_deaths", None)
        if obs_deaths is None:
            obs_deaths = self._observed_enemy_deaths = {}

        home = picture.get("home") or self.home
        positions_pic = picture.get("positions") or {}
        kinds_pic = picture.get("kinds") or {}
        fights_pic = picture.get("fights") or {}
        live_reach = (self._live_fight() or {}).get("reach") or {}
        wh_targets_map = getattr(self, "_worker_hunt_targets", None) or {}

        # Build committed raider positions & active engagements per target enemy so we ONLY
        # credit an enemy death to a raid when engaged by or within combat proximity of our raiders!
        raider_info_by_enemy: dict[int, list[tuple[int, tuple[int, int], int]]] = {}
        raider_engaged_targets: dict[int, set[int]] = {}
        visible_own_pos: dict[int, tuple[tuple[int, int], int]] = {}
        for u in visible:
            if u.get("owner") == self.slot and u.get("nr") is not None:
                ux, uy = u.get("x"), u.get("y")
                if ux is not None and uy is not None:
                    visible_own_pos[int(u["nr"])] = (
                        (int(ux), int(uy)),
                        int(u.get("type", 0) or 0),
                    )
        for e_slot, u_set in committed_units_by_enemy.items():
            r_list = []
            e_targets = set()
            for r_nr in u_set:
                if r_nr in visible_own_pos:
                    r_pos, r_kind = visible_own_pos[r_nr]
                elif r_nr in positions_pic:
                    p_xy = positions_pic[r_nr]
                    r_pos = (int(p_xy[0]), int(p_xy[1]))
                    r_kind = int(kinds_pic.get(r_nr, 0) or 0)
                elif r_nr in tracked and tracked[r_nr][3] is not None:
                    r_pos = tracked[r_nr][3]
                    r_kind = int(tracked[r_nr][1])
                else:
                    r_pos = None
                    r_kind = int(kinds_pic.get(r_nr, 0) or 0)
                if r_pos is not None:
                    r_list.append((r_nr, r_pos, r_kind))
                f_tgt = fights_pic.get(r_nr)
                if f_tgt is not None:
                    e_targets.add(int(f_tgt))
                w_tgt = wh_targets_map.get(r_nr)
                if w_tgt is not None:
                    e_targets.add(int(w_tgt))
            if r_list:
                raider_info_by_enemy[e_slot] = r_list
            if e_targets:
                raider_engaged_targets[e_slot] = e_targets

        def _is_attributable_raid_kill(enemy_slot, victim_nr, victim_pos):
            """True ONLY when `victim_nr` was directly engaged by or within combat proximity of
            committed raiders targeting `enemy_slot` (separating observed enemy deaths from raid kills)."""
            if enemy_slot not in committed_units_by_enemy:
                return False
            if victim_nr in raider_engaged_targets.get(enemy_slot, ()):
                return True
            if victim_pos is None:
                return False
            for _r_nr, r_pos, r_kind in raider_info_by_enemy.get(enemy_slot, ()):
                if r_kind in siege.facts.RANGED_UNITS:
                    prox = float(live_reach.get(r_kind, 25) or 25) + 4.0
                    if math.hypot(r_pos[0] - victim_pos[0], r_pos[1] - victim_pos[1]) <= prox:
                        return True
                else:
                    if army.distance(r_pos, victim_pos) <= 12:
                        return True
            return False

        def _own_raider_loss_target(nr_val, utype_val, pos):
            """Only book own losses for genuine combat/raider units engaged in an active raid/harass
            (NEVER civilians/peasants or own defenders dying at home)."""
            if utype_val in takings.WORKERS or utype_val == army.LORD:
                return None
            direct = raider_unit_targets.get(nr_val)
            if direct is None:
                direct = prev_raider_targets.get(nr_val)
            if direct is not None:
                return direct
            if not committed:
                return None
            if pos is not None and home is not None:
                d_home = army.distance(pos, home)
                if d_home <= army.HOME_RADIUS:
                    return None
                best_e, best_d = None, d_home
                for ce in committed:
                    ek = keeps.get(ce)
                    if ek is not None:
                        de = army.distance(pos, ek)
                        if de < best_d:
                            best_e, best_d = int(ce), de
                return best_e
            return None

        seen_dead_now = set()
        for u in visible:
            nr = u.get("nr")
            owner = u.get("owner")
            utype = u.get("type")
            if nr is None or owner is None or utype is None:
                continue
            nr_i, own_i, typ_i = int(nr), int(owner), int(utype)
            raw_uid = u.get("uid")
            uid_i = int(raw_uid) if (raw_uid is not None and int(raw_uid) > 0) else None
            _ux, _uy = u.get("x"), u.get("y")
            pos = (int(_ux), int(_uy)) if (_ux is not None and _uy is not None) else None
            is_dead = bool(
                u.get("dying")
                or (u.get("state") in death_states)
                or (u.get("health") is not None and u["health"] <= 0)
            )
            if is_dead:
                seen_dead_now.add(nr_i)
                dead_key = (
                    ("uid", uid_i)
                    if uid_i is not None
                    else ("slot", nr_i, own_i, typ_i, slot_gen.get(nr_i, 0))
                )
                if dead_key not in credited_dead:
                    credited_dead.add(dead_key)
                    event_id = ("obs_death", *dead_key)
                    if own_i in enemies:
                        obs_deaths[own_i] = obs_deaths.get(own_i, 0) + 1
                        if _is_attributable_raid_kill(own_i, nr_i, pos):
                            tb.record_verified_kill(
                                own_i,
                                unit_kind=typ_i,
                                tick=tick,
                                event_id=event_id,
                                verified_death=True,
                                cause="observed_death",
                            )
                    elif own_i == self.slot:
                        raider_target = _own_raider_loss_target(nr_i, typ_i, pos)
                        if raider_target is not None:
                            tb.record_verified_loss(
                                int(raider_target),
                                unit_kind=typ_i,
                                tick=tick,
                                event_id=event_id,
                                verified_death=True,
                                cause="observed_death",
                            )
                tracked.pop(nr_i, None)
            else:
                prev = tracked.get(nr_i)
                if (
                    prev is None
                    or prev[0] != own_i
                    or prev[1] != typ_i
                    or (uid_i is not None and prev[2] is not None and prev[2] != uid_i)
                ):
                    slot_gen[nr_i] = slot_gen.get(nr_i, 0) + 1
                tracked[nr_i] = (own_i, typ_i, uid_i, pos)
        # Explicit `dead_units` for previously tracked living units (never fog disappearances!)
        for dead_nr in verified_dead_ids - seen_dead_now:
            dnr_i = int(dead_nr)
            meta = tracked.pop(dnr_i, None)
            if meta is None:
                continue
            own_i, typ_i, uid_i, pos = meta
            dead_key = (
                ("uid", uid_i)
                if uid_i is not None
                else ("slot", dnr_i, own_i, typ_i, slot_gen.get(dnr_i, 0))
            )
            if dead_key in credited_dead:
                continue
            credited_dead.add(dead_key)
            event_id = ("dead_unit", *dead_key)
            if own_i in enemies:
                obs_deaths[own_i] = obs_deaths.get(own_i, 0) + 1
                if _is_attributable_raid_kill(own_i, dnr_i, pos):
                    tb.record_verified_kill(
                        own_i,
                        unit_kind=typ_i,
                        tick=tick,
                        event_id=event_id,
                        verified_death=True,
                        cause="observed_death",
                    )
            elif own_i == self.slot:
                raider_target = _own_raider_loss_target(dnr_i, typ_i, pos)
                if raider_target is not None:
                    tb.record_verified_loss(
                        int(raider_target),
                        unit_kind=typ_i,
                        tick=tick,
                        event_id=event_id,
                        verified_death=True,
                        cause="observed_death",
                    )

    def _bind_mind_pack(self, pack, policy=None, *, slot=None, explicit=True):
        """Attach `pack` to this `Player`, reconstructing settings cleanly from immutable base defaults
        and keeping `Player` and `MindEngine` on identical strict fairness."""
        from dataclasses import replace

        from ai.mind.decision import EngineBridgeConfig, MindEngine

        self.mind_pack = pack
        self.mind_policy = policy
        if explicit:
            self._explicit_mind_pack = True
        self.retool = getattr(self, "_base_retool", False) or bool(pack.economy.retool_fletchers)
        base_fp = getattr(self, "_base_fairness_profile", self.fairness_profile)
        pack_fp = pack.fairness_profile
        eff_fp = (
            pack_fp
            if _FAIRNESS_STRICTNESS.get(pack_fp, 0) > _FAIRNESS_STRICTNESS.get(base_fp, 0)
            else base_fp
        )
        self.fairness_profile = eff_fp
        if eff_fp != "godmode_dev":
            from ai.observe.seat_view import FairnessGate

            self.fairness_gate = FairnessGate(profile=eff_fp)
        else:
            self.fairness_gate = None

        base_cfg = self.engine_config
        raw_pack_diff = str(getattr(pack, "difficulty", "") or "").strip().lower()
        norm_pack_diff = _DIFFICULTY_TIER_ALIASES.get(raw_pack_diff, raw_pack_diff) or "standard"
        if (
            base_cfg is not None
            and isinstance(base_cfg, EngineBridgeConfig)
            and getattr(base_cfg, "enabled", False)
        ):
            # Preserve `base_cfg.wits_tier` ONLY when explicitly configured; if `None`, honor `pack.difficulty`!
            eff_tier = base_cfg.wits_tier if base_cfg.wits_tier is not None else norm_pack_diff
            eff_cfg = replace(
                base_cfg,
                fairness_profile=self.fairness_profile,
                wits_tier=eff_tier,
            )
        else:
            eff_cfg = EngineBridgeConfig(
                enabled=True,
                fairness_profile=self.fairness_profile,
                wits_tier=norm_pack_diff,
                telemetry_enabled=self.telemetry_enabled,
                balance_auto_probe=self.balance_auto_probe,
            )
        self.mind_engine = MindEngine(
            pack,
            engine_config=eff_cfg,
            operation_policy=policy,
        )
        self.wits_tier = self.mind_engine.wits.tier
        self.wits_cadence_scale = _WITS_CADENCE_SCALE.get(self.wits_tier, 1.0)
        led = getattr(self, "ledger", None)
        if led is not None and hasattr(led, "set_priority_order_for_pack"):
            led.set_priority_order_for_pack(pack)
        eff_slot = self.slot if slot is None else slot
        self.mind_state = self.mind_engine.new_state(
            eff_slot or 0, load_epoch=getattr(self, "_load_epoch", 0)
        )
        self.mind_decision = None
        self._mind_last_tick = None
        self._mind_last_seen_tick = None
        self._mind_home_threat_ids = set()
        self._mind_home_threat_key = None
        council = getattr(self, "council", None)
        if council is not None and getattr(council, "strikes", None) is not None:
            council.strikes.sync_storm = self._wants_sync_storm()
        if self.frozen:
            self._apply_frozen_prior()

    def _ensure_mind_for_view(self, view):
        """Bind a UCP3 character-keyed personality from `engine_config.personalities` on match view."""
        if self.profile is not None or getattr(self, "_explicit_mind_pack", False):
            return
        if self.engine_config is None or not getattr(self.engine_config, "enabled", False):
            return
        eff_slot = self.slot if self.slot is not None else self.fixed_slot
        if eff_slot is None:
            return
        ai_id = None
        for p in view.get("players") or ():
            if int(p.get("slot", -1)) == eff_slot:
                ai_id = p.get("current_ai")
                break
        if self._mind_bound_ai_id == (eff_slot, ai_id) and self.mind_engine is not None:
            return
        if self._mind_bound_ai_id == (eff_slot, ai_id) and ai_id is not None:
            return
        if self.mind_engine is not None and self._mind_bound_ai_id is None:
            if ai_id is None:
                return
        self._mind_bound_ai_id = (eff_slot, ai_id)
        pack, policy = _load_mind_pack(None, self.engine_config, eff_slot, ai_id=ai_id)
        if pack is not None:
            self._bind_mind_pack(pack, policy, slot=eff_slot, explicit=False)
        else:
            # Reset to clean immutable defaults if character has no configured pack
            self.mind_pack = None
            self.mind_policy = None
            self.mind_engine = None
            self.mind_state = None
            self.mind_decision = None
            self._mind_last_tick = None
            self._mind_last_seen_tick = None
            self._mind_home_threat_ids = set()
            self._mind_home_threat_key = None
            self.retool = getattr(self, "_base_retool", False)
            self.wits_tier = getattr(self, "_base_wits_tier", "standard")
            self.wits_cadence_scale = getattr(self, "_base_wits_cadence_scale", 1.0)
            led = getattr(self, "ledger", None)
            if led is not None and hasattr(led, "set_priority_order_for_pack"):
                led.set_priority_order_for_pack(None)
            base_fp = getattr(self, "_base_fairness_profile", "fair_human_strict")
            self.fairness_profile = base_fp
            if base_fp != "godmode_dev":
                from ai.observe.seat_view import FairnessGate

                self.fairness_gate = FairnessGate(profile=base_fp)

    def _allow_computer_ai_rules(self):
        """True only when active fairness profile permits reading opponent computer-AI rules (F8 / R3)."""
        from ai.observe.fairness import get_fairness_profile

        try:
            return bool(get_fairness_profile(self.fairness_profile).allow_computer_ai_rules)
        except KeyError:
            return False

    def _unit_gold_price(self, kind):
        """Balance-agnostic unit recruitment gold cost (live probed ruleset > live fight table > vanilla fallback)."""
        rules = getattr(self, "rules", None)
        if rules is not None:
            cost = rules.unit_gold_cost.get(kind)
            if cost is not None:
                return int(cost)
        live_prices = (self._live_fight() or {}).get("prices") or {}
        if kind in live_prices and live_prices[kind] is not None:
            return int(live_prices[kind])
        if kind in army.PRICE:
            return int(army.PRICE[kind])
        if kind == siege.facts.HORSE_ARCHER:
            return 80
        if kind == siege.facts.ENGINEER:
            return 30
        return None

    def _soldier_worth(self, kind):
        """Full replacement gold worth of one soldier (recruitment gold + weapons/armor for Euro units)."""
        if kind in siege.facts.EURO_UNITS:
            if not self._is_non_vanilla():
                return int(army.strike.aims.SOLDIER.get(kind, self._unit_gold_price(kind) or 0))
            gold_fee = int(self._unit_gold_price(kind) or 0)
            gear_map = {
                siege.facts.ARCHER: (works.BOWS,),
                siege.facts.CROSSBOWMAN: (works.CROSSBOWS, works.LEATHER),
                siege.facts.SPEARMAN: (works.SPEARS,),
                siege.facts.PIKEMAN: (works.PIKES, works.IRON_ARMOR),
                siege.facts.MACEMAN: (works.MACES, works.LEATHER),
                siege.facts.SWORDSMAN: (works.SWORDS, works.IRON_ARMOR),
                siege.facts.KNIGHT: (works.SWORDS, works.IRON_ARMOR),
            }
            gear_gold = sum(
                int(round((self.buying or {}).get(w) or self.rules.buy_unit_price(w)))
                for w in gear_map.get(kind, ())
            )
            return gold_fee + gear_gold
        live_p = self._unit_gold_price(kind)
        if live_p is not None:
            return int(live_p)
        return int(army.strike.aims.SOLDIER.get(kind, 0))

    def _watch_chest(self, pic):
        """Invoke `army.watch_chest` with live `fight`/`rules`/`unit_prices` (safe under 1-arg test monkeypatches)."""
        live_fight = self._live_fight()
        enriched = dict(
            pic,
            fight=live_fight,
            rules=self.rules,
            unit_prices=self._live_unit_prices(),
        )
        if _accepts_kwarg(army.watch_chest, "fight"):
            return army.watch_chest(enriched, fight=live_fight)
        return army.watch_chest(enriched)

    def _watch_need(self, pic):
        """Invoke `army.watch_need` with live `fight`/`rules` (safe under 1-arg test monkeypatches)."""
        live_fight = self._live_fight()
        enriched = dict(pic, fight=live_fight, rules=self.rules)
        if _accepts_kwarg(army.watch_need, "fight"):
            return army.watch_need(enriched, fight=live_fight)
        return army.watch_need(enriched)

    def _iron_price(self):
        """Live opportunity cost of one piece of iron: buying price when buying iron, else selling price
        (falling back cleanly to `self.rules`)."""
        if getattr(self, "iron_cost", None) is not None:
            return float(self.iron_cost)
        buying = self.buying or {}
        prices = self.prices or {}
        if (self.bought or {}).get(works.IRON):
            p_buy = buying.get(works.IRON)
            return float(p_buy if p_buy else self.rules.buy_unit_price(works.IRON))
        p_sell = prices.get(works.IRON)
        if p_sell:
            return float(p_sell)
        rule_sell = self.rules.sell_unit_price(works.IRON)
        if rule_sell:
            return float(rule_sell)
        p_buy = buying.get(works.IRON)
        return float(p_buy if p_buy else self.rules.buy_unit_price(works.IRON))

    def _monthly_wood_demand(self, picture=None):
        """Rolling monthly wood demand (workshops + construction) from recent `wood_used` history & live burn."""
        hist = getattr(self, "wood_used", None) or ()
        live_burn = self._live_monthly_wood_burn(picture or {})
        if not hist:
            return max(5.0, float(live_burn))
        recent_hist = hist[-RECENT:]
        avg_hist = sum(float(x) for x in recent_hist) / len(recent_hist)
        return max(5.0, float(live_burn), avg_hist)

    def wood_coming(self, picture=None):
        """Expected monthly wood output from currently standing + ordered woodcutters."""
        huts_all = list(self.huts or ()) + list(self.ordered_at(growth.HUT))
        if not huts_all:
            b_map = (picture or {}).get("buildings") or {}
            hut_cnt = int(b_map.get(self.types.get(growth.HUT, siege.facts.HUT_TYPE), 0))
            if hut_cnt <= 0:
                return 0.0
            if self.sums.get(works.WOOD):
                sell_p = (
                    (self.prices or {}).get(works.WOOD)
                    or self.rules.sell_unit_price(works.WOOD)
                    or 1.0
                )
                val = self.value(works.WOOD)
                if val is not None and sell_p > 0:
                    return max(0.0, float(hut_cnt) * (float(val) / float(sell_p)))
            per_round = forest.wood_per_round(
                rules=self.rules,
                fear_level=int((picture or {}).get("fear_level", 0) or 0),
            )
            # Typical 12-tile walk round (~3400 ticks) -> ~0.235 rounds/month per hut
            return float(hut_cnt) * per_round * (economy.MONTH_TICKS / 3400.0)
        if self.tree_logs:
            stores = self._forest_stores()
            if stores:
                doors = layout.hut_doors(huts_all, recorded=self.hut_doors_map)
                fear_lvl = int((picture or {}).get("fear_level", 0) or 0)
                f = forest.Forest(
                    dict(self.tree_logs),
                    stores,
                    doors,
                    economy.MONTH_TICKS * 4,
                    rules=self.rules,
                    fear_level=fear_lvl,
                )
                return sum(f.brought) / 4.0
        sell_p = (
            (self.prices or {}).get(works.WOOD) or self.rules.sell_unit_price(works.WOOD) or 1.0
        )
        val = self.value(works.WOOD)
        if val is not None and val > 0 and sell_p > 0:
            return len(huts_all) * (float(val) / float(sell_p))
        per_round = forest.wood_per_round(
            rules=self.rules,
            fear_level=int((picture or {}).get("fear_level", 0) or 0),
        )
        return len(huts_all) * per_round * (economy.MONTH_TICKS / 3400.0)

    def wood_gold(self, wood_pieces, picture=None, *, already_coming=None):
        """Demand-tiered gold value of `wood_pieces` marginal monthly wood:
        valued at market buy price up to unmet monthly wood demand, then sell price for surplus."""
        pieces = max(0.0, float(wood_pieces))
        if pieces <= 0.0:
            return 0.0
        buy_p = float(
            (self.buying or {}).get(works.WOOD) or self.rules.buy_unit_price(works.WOOD) or 4.0
        )
        sell_p = float(
            (self.prices or {}).get(works.WOOD) or self.rules.sell_unit_price(works.WOOD) or 1.0
        )
        demand = self._monthly_wood_demand(picture)
        coming = self.wood_coming(picture) if already_coming is None else float(already_coming)
        deficit = max(0.0, demand - coming)
        at_buy = min(pieces, deficit)
        surplus = max(0.0, pieces - at_buy)
        return at_buy * buy_p + surplus * sell_p

    def _live_unit_prices(self):
        """Map mercenary and European barracks unit types to live balance-agnostic gold prices."""
        prices = {}
        for kind in (
            *army.PRICE.keys(),
            siege.facts.HORSE_ARCHER,
            siege.facts.ENGINEER,
            *siege.facts.EURO_UNITS,
        ):
            val = self._unit_gold_price(kind)
            if val is not None:
                prices[kind] = val
        return prices

    def _critical_job_vacancies(self, view):
        """Count open vacancies in essential wood/food/stone/fire-watch workplaces from live `view`."""
        if view is None or self.slot is None:
            return 0
        try:
            have, workers = growth.staff(view, self.slot, self.types)
            waiting_map = works.waiting(have, workers, rules=self._eco_rules())
        except (KeyError, TypeError, ValueError):
            return 0
        crit_codes = (
            growth.HUT,
            growth.APPLE_FARM,
            works.DAIRY_FARM,
            works.WHEAT_FARM,
            works.MILL,
            works.BAKERY,
            works.HUNTER,
            works.QUARRY,
            works.OX_TETHER,
            economy.WELL,
        )
        return sum(int(waiting_map.get(c, 0)) for c in crit_codes)

    def _live_monthly_wood_burn(self, picture):
        """Estimate live monthly wood consumption (workshops + construction) for Mind & reserves."""
        shop_burn = float(self.shop_wood(economy.MONTH_TICKS)) if self.corners else 0.0
        build_burn = (
            float(self.wood_most)
            if self.wood_most is not None
            else float(getattr(self, "wood_built", 0) or 0)
        )
        if shop_burn <= 0.0 and build_burn <= 0.0:
            buildings_map = picture.get("buildings") or {}
            ws_cnt = sum(
                int(buildings_map.get(self.types[c], 0)) for c in WORKSHOPS if c in self.types
            )
            return max(10.0, ws_cnt * 12.0 + (20.0 if self.opening else 12.0))
        return max(5.0, shop_burn + build_burn)

    def _live_eco_payback_months(self, picture):
        """Compute live payback (in game months) of the ACTUAL next preferred/marginal workplace.

        Avoids taking `min(paybacks)` over already-saturated cheap farms (which pinned payback at
        ~1.9 months forever and made `payback_max_months` dead code). Respects demand-tiered
        `wood_gold()`, `forest.Forest` marginal woodcutter yield, live `shop_gold()` (with live
        iron & rules), and current food/wood saturation.
        """
        wood_buy = float(
            (self.buying or {}).get(works.WOOD) or self.rules.buy_unit_price(works.WOOD) or 4.0
        )
        buildings_map = picture.get("buildings") or {}
        huts = int(buildings_map.get(self.types.get(growth.HUT, siege.facts.HUT_TYPE), 0))
        food_farms = sum(
            int(buildings_map.get(self.types.get(c, -1), 0))
            for c in (
                growth.APPLE_FARM,
                works.DAIRY_FARM,
                works.HUNTER,
                works.WHEAT_FARM,
                works.BAKERY,
            )
            if c in self.types
        )
        pop = max(8, int(picture.get("population", 16) or 16))
        food_needed_farms = max(2, min(10, pop // 8 + 1))
        wood_demand = self._monthly_wood_demand(picture)
        wood_inflow = self.wood_coming(picture)
        wood_saturated = huts >= 4 and wood_inflow >= wood_demand
        is_hungry = (
            self.hungry(picture)
            if ("food" in picture and "population" in picture and "rations" in picture)
            else False
        )
        food_saturated = food_farms >= food_needed_farms and not is_hungry
        active_chains = self.active_chains()
        works_tbl = self.active_works()

        def _cost_of(code):
            if code in self.price:
                return float(self.price_of(code))
            bid = corpus.schema.BUILDING_ID_BY_CODE.get(code)
            if bid is None:
                return None
            w, st, ir, pi, g = self.rules.building_cost(bid)
            return (
                float(g)
                + float(w) * wood_buy
                + float(st)
                * float(
                    (self.buying or {}).get(works.STONE) or self.rules.buy_unit_price(works.STONE)
                )
                + float(ir)
                * float(
                    (self.buying or {}).get(works.IRON) or self.rules.buy_unit_price(works.IRON)
                )
                + float(pi)
                * float(
                    (self.buying or {}).get(works.PITCH) or self.rules.buy_unit_price(works.PITCH)
                )
            )

        def _marginal_monthly_gain(code, ware):
            if ware == works.WOOD:
                marginal_wood = None
                if self.tree_logs:
                    stores = self._forest_stores()
                    if stores:
                        huts_all = list(self.huts or ()) + list(self.ordered_at(growth.HUT))
                        doors = layout.hut_doors(huts_all, recorded=self.hut_doors_map)
                        granaries = (
                            self.stores + self.ordered_at(growth.GRANARY)
                            if self.fields is None
                            else []
                        )
                        cands = layout.for_huts(
                            [t for t, _ in self.tree_logs],
                            self.home or stores[0],
                            granaries,
                            self.reach,
                        )
                        cands = [t for t in cands if t not in self.full_trees]
                        if cands:
                            f = forest.Forest(
                                dict(self.tree_logs),
                                stores,
                                doors,
                                economy.MONTH_TICKS * 4,
                                rules=self.rules,
                                fear_level=int(picture.get("fear_level", 0) or 0),
                            )
                            top = f.best(cands, sure=1, max_evals=16)
                            marginal_wood = (top[0][0] / 4.0) if top else 0.0
                if marginal_wood is None:
                    if self.sums.get(works.WOOD):
                        sell_w = float(
                            (self.prices or {}).get(works.WOOD)
                            or self.rules.sell_unit_price(works.WOOD)
                            or 1.0
                        )
                        val_w = self.value(works.WOOD)
                        crowding = 1.0 / (1.0 + 0.1 * max(0, huts - 3))
                        marginal_wood = (
                            max(0.0, (float(val_w) / sell_w) * crowding)
                            if (val_w is not None and sell_w > 0.0)
                            else 0.0
                        )
                    else:
                        per_round = forest.wood_per_round(
                            rules=self.rules, fear_level=int(picture.get("fear_level", 0) or 0)
                        )
                        # Diminishing distance penalty as hut count rises
                        est_ticks = 2600.0 + 240.0 * min(20, huts)
                        marginal_wood = per_round * (economy.MONTH_TICKS / est_ticks)
                return self.wood_gold(marginal_wood, picture, already_coming=wood_inflow)
            if ware in WORKSHOPS.values() or code in (
                works.FLETCHER,
                works.POLETURNER,
                works.BLACKSMITH,
                works.ARMOURER,
                works.TANNER,
            ):
                made = self.made_of(ware)
                if self.shop_plan is not None and ware in WORKSHOPS.values():
                    place = self.next_shop(ware)
                    if place is not None:
                        return max(0.0, float(self.shop_gold(ware, place)))
                if self.sums.get(ware):
                    measured = self.value(ware)
                    if measured is not None:
                        return max(0.0, float(measured))
                sell_p = float(
                    (self.prices or {}).get(made) or self.rules.sell_unit_price(made) or 0.0
                )
                wood_p = self.wood_price() if self.wood_cost is None else float(self.wood_cost)
                if not wood_p:
                    wood_p = wood_buy
                iron_p = self._iron_price()
                return max(
                    0.0,
                    float(
                        works.by_place(
                            made,
                            (6, 6),
                            sell_p,
                            wood_p,
                            economy.MONTH_TICKS,
                            iron=iron_p,
                            rules=self.rules,
                        )
                    ),
                )
            val = self.value(ware)
            if val is None:
                dist = self._estimate_chain_distance(ware) or 12.0
                val = corpus.openshc_physics.worker_cycle_prior(ware, dist, self.rules)
            crew = max(1, int(works_tbl[code].get("crew", 1)))
            return max(0.0, float(val or 0.0) * crew)

        def _eval_candidates(cands):
            scored = []
            for code, ware in cands:
                if ware not in active_chains or code not in works_tbl:
                    continue
                cost_gold = _cost_of(code)
                if cost_gold is None:
                    continue
                gain = _marginal_monthly_gain(code, ware)
                pb = 0.5 if cost_gold <= 0.0 else (cost_gold / gain if gain > 0.0 else 36.0)
                scored.append((gain, pb, code, ware))
            return scored

        # 1. Early / unsatisfied food or wood: payback of the immediate needed producer
        if not food_saturated and (food_farms < 2 or is_hungry):
            food_cands = [
                (c, w)
                for c, w in (
                    (works.DAIRY_FARM, works.CHEESE),
                    (growth.APPLE_FARM, works.FRUIT),
                    (works.HUNTER, works.MEAT),
                )
                if w in active_chains
            ]
            scored = _eval_candidates(food_cands)
            if scored:
                best = max(scored, key=lambda item: (item[0], -item[1]))
                return round(max(0.5, min(36.0, float(best[1]))), 2)

        if not wood_saturated and (huts < 3 or not self.settled):
            scored = _eval_candidates([(growth.HUT, works.WOOD)])
            if scored:
                return round(max(0.5, min(36.0, float(scored[0][1]))), 2)

        # 2. Settled / post-bootstrap marginal expansion workplace: pick the highest-net-gain
        #    marginal expansion candidate (workshops, uncovered mines/quarries, or unsaturated huts/farms)
        #    instead of taking `min(paybacks)` over already-saturated cheap farms!
        expand_cands = [
            (works.FLETCHER, works.BOWS),
            (works.POLETURNER, works.SPEARS),
        ]
        if self._is_non_vanilla():
            expand_cands.extend(
                [
                    (works.TANNER, works.LEATHER),
                    (works.BLACKSMITH, works.SWORDS),
                    (works.BLACKSMITH, works.MACES),
                    (works.ARMOURER, works.IRON_ARMOR),
                ]
            )
        if self.open_deposits("stone"):
            expand_cands.append((works.QUARRY, works.STONE))
        if self.open_deposits("iron"):
            expand_cands.append((works.IRON_MINE, works.IRON))
        if not wood_saturated:
            expand_cands.append((growth.HUT, works.WOOD))
        if not food_saturated:
            expand_cands.extend(
                [
                    (works.DAIRY_FARM, works.CHEESE),
                    (growth.APPLE_FARM, works.FRUIT),
                ]
            )

        scored = _eval_candidates(expand_cands)
        if not scored:
            # Fully saturated castle -> evaluate marginal hut (at sell price!) as fallback
            scored = _eval_candidates([(growth.HUT, works.WOOD)])
        if not scored:
            return 12.0
        # Choose the actual next workplace by highest monthly gold gain (net of amortized cost)
        chosen = max(
            scored, key=lambda item: (item[0] - (item[0] * item[1] / DURABLE_MONTHS), -item[1])
        )
        return round(max(0.5, min(36.0, float(chosen[1]))), 2)

    def _live_castle_perimeter_tiles(self, picture):
        """Estimate live castle enclosure perimeter in tiles from planned ring or own building footprint."""
        ring = getattr(self.mason, "ring", None)
        if ring is not None and getattr(ring, "line", None):
            return max(40, min(360, int(len(ring.line))))
        home = picture.get("home") or self.home
        pts = []
        if self.own_tiles:
            for tile in self.own_tiles:
                if home is None or army.distance(tile, home) <= 45:
                    pts.append(tile)
        if home is not None:
            pts.append(tuple(home))
        if len(pts) >= 2:
            xs = [p[0] for p in pts]
            ys = [p[1] for p in pts]
            perim = 2 * ((max(xs) - min(xs) + 10) + (max(ys) - min(ys) + 10))
            return max(40, min(360, int(perim)))
        buildings_map = picture.get("buildings") or {}
        n_b = sum(int(v or 0) for v in buildings_map.values())
        return max(48, min(360, 48 + n_b * 6))

    def _mind_directives(self, bundle=None):
        """Return `DecisionBundle.hand_directives()` when available, or `{}` for packless/stub runs."""
        dec = self.mind_decision if bundle is None else bundle
        if dec is None:
            return {}
        fn = getattr(dec, "hand_directives", None)
        if callable(fn):
            try:
                return dict(fn())
            except Exception:
                return {}
        out = {}
        if getattr(dec, "active_strategy", None) is not None:
            out["active_strategy"] = dec.active_strategy
        if getattr(dec, "active_ace", None) is not None:
            out["active_ace"] = dec.active_ace
        for attr in (
            "portfolio_intent",
            "economy_intent",
            "military_intent",
            "castle_intent",
            "team_intent",
        ):
            intent = getattr(dec, attr, None)
            params = getattr(intent, "params", None)
            if isinstance(params, dict) or hasattr(params, "items"):
                for k, v in params.items():
                    out[k] = v
        return out

    def _build_mind_context(self, picture, view=None):
        """Build a live own-seat / public-signal `DecisionContext` without foreign private fields.

        Computes balance-aware `tower_base_value`, `wall_base_value`, and `moat_base_roi` matching
        `tools/creator.py`, normalizes runtime castle phases (`"HARASS_AND_BREACH"` -> `"ENCLOSE"`),
        and passes live campaign/Lord-finish status plus L0-fair enemy Lord HP ratio!
        """
        from ai.mind.decision import DecisionContext, normalize_castle_phase

        allies = picture.get("allies") or ()
        enemies = picture.get("enemies") or ()
        threats = picture.get("threats") or {}
        lords_hp = picture.get("lords_health") or {}
        lords_full = picture.get("lords_full") or {}
        full_lord = int(self._live_fight()["health"].get(army.LORD, LORD_HEALTH))
        ally_under_attack = any(
            bool(threats.get(a)) or (a in lords_hp and lords_hp[a] < full_lord * 0.75)
            for a in allies
        )

        council = getattr(self, "council", None)
        camp_st = getattr(council, "_campaign_state", None)
        campaign_active = bool(
            camp_st is not None
            and camp_st.mode == "assault"
            and camp_st.target is not None
            and camp_st.unit_ids
        )
        assault_units_count = len(camp_st.unit_ids) if campaign_active else 0

        # L0-fair enemy Lord HP ratio (strictly gated by fairness profile `allow_enemy_lord_health`)
        fg = getattr(self, "fairness_gate", None)
        allow_enemy_lord_hp = (
            bool(getattr(getattr(fg, "profile", None), "allow_enemy_lord_health", True))
            if fg is not None
            else True
        )
        enemy_lord_hp_ratio = None
        if allow_enemy_lord_hp:
            hp_sources = lords_hp or (picture.get("enemy_lord_hp") or {})
            cand_slots = []
            if campaign_active and camp_st.target is not None:
                cand_slots.append(camp_st.target)
            for e_slot in enemies:
                if e_slot not in cand_slots:
                    cand_slots.append(e_slot)
            for e_slot in cand_slots:
                raw_hp = hp_sources.get(e_slot)
                if raw_hp is not None and float(raw_hp) > 0.0:
                    denom = float(max(1, int(lords_full.get(e_slot, full_lord) or full_lord)))
                    ratio = max(0.0, min(1.0, float(raw_hp) / denom))
                    if campaign_active and e_slot == camp_st.target:
                        enemy_lord_hp_ratio = ratio
                        break
                    if enemy_lord_hp_ratio is None or ratio < enemy_lord_hp_ratio:
                        enemy_lord_hp_ratio = ratio

        lord_finish_active = bool(
            council is not None
            and hasattr(council, "_is_lord_finish_locked")
            and council._is_lord_finish_locked(picture)
        )
        if (
            not lord_finish_active
            and campaign_active
            and enemy_lord_hp_ratio is not None
            and enemy_lord_hp_ratio <= 0.35
            and assault_units_count >= 2
        ):
            keeps_map = picture.get("keeps") or {}
            pos_map = picture.get("positions") or {}
            e_keep = keeps_map.get(camp_st.target)
            if e_keep is not None:
                engaged_cnt = sum(
                    1
                    for nr in camp_st.unit_ids
                    if nr in pos_map and army.distance(pos_map[nr], e_keep) <= army.HOME_RADIUS
                )
                if engaged_cnt >= 2:
                    lord_finish_active = True

        # Calibrated home_crisis_override: NEVER override small raids (<=3 units) or moderate
        # threats during an active assault (let MindEngine choose proportional partial recall!).
        threats_me = threats.get(self.slot) or ()
        if (campaign_active or lord_finish_active) and council is not None:
            collapsing, _lc, _at, _ed = council._home_genuinely_collapsing(
                picture, camp_st.unit_ids if camp_st is not None else ()
            )
            home_threat = bool(collapsing)
        else:
            home_threat = bool(
                len(threats_me) > 3
                and army.battle.outmatched_at_home(picture, (), self._live_fight())
            )
        fort_towers = picture.get("fortress_towers") or ()
        has_attached_tower = any(t.get("attached") is True for t in fort_towers)
        raw_phase = (
            "HARASS_AND_BREACH"
            if (self.settled and (has_attached_tower or self.ring_whole))
            else "PROTECT_VITALS"
        )
        phase = normalize_castle_phase(raw_phase)
        crit_vac = (
            int(picture["critical_job_vacancies"])
            if picture.get("critical_job_vacancies") is not None
            else self._critical_job_vacancies(view)
        )
        granary_type = self.types.get(growth.GRANARY, siege.facts.GRANARY_TYPE)
        has_granary = bool(self.stores) or bool(
            (picture.get("buildings") or {}).get(granary_type, 0)
        )
        granary_protected = bool(
            self.ring_whole
            or self.ring_done
            or (self.mason.shut and self.mason.safe(int(picture.get("tick", 0) or 0)))
        )
        # Balance-aware tower, wall, and moat values (aligned with `tools/creator.py`).
        van_t4_stone = float(max(1, corpus.VANILLA.building_cost(corpus.schema.BT_TOWER4)[1]))
        cur_t4_stone = float(max(1, self.rules.building_cost(corpus.schema.BT_TOWER4)[1]))
        tower_cost_ratio = van_t4_stone / cur_t4_stone
        under_pressure = bool(
            home_threat
            or threats.get(self.slot)
            or any((picture.get("approaching") or {}).values())
        )
        base_tower = 0.60 if (under_pressure or has_attached_tower) else 0.50
        tower_base_value = round(min(1.10, base_tower * tower_cost_ratio), 4)

        van_gate_stone = float(
            max(1, corpus.VANILLA.building_cost(corpus.schema.BT_GATEHOUSELARGE)[1])
        )
        cur_gate_stone = float(max(1, self.rules.building_cost(corpus.schema.BT_GATEHOUSELARGE)[1]))
        wall_base_value = round(0.55 * (van_gate_stone / cur_gate_stone), 4)
        moat_base_roi = 0.62 if under_pressure else 0.52

        ctx_kwargs = {
            "candidate_eco_payback_months": self._live_eco_payback_months(picture),
            "monthly_wood_burn": self._live_monthly_wood_burn(picture),
            "castle_perimeter_tiles": self._live_castle_perimeter_tiles(picture),
            "current_castle_phase": phase,
            "granary_exposed": bool(has_granary and not granary_protected),
            "moat_base_roi": moat_base_roi,
            "tower_base_value": tower_base_value,
            "wall_base_value": wall_base_value,
            "open_front_targets": max(1, len(enemies)),
            "lord_max_hp": full_lord,
            "ally_tribute_requested": bool(picture.get("tribute_requests")),
            "ally_under_attack": ally_under_attack,
            "critical_job_vacancies": max(0, crit_vac),
            "promised_recruits": sum(self.coming.values()) + sum(self.euro_pending.values()),
            "home_crisis_override": home_threat,
            "campaign_active": campaign_active,
            "lord_finish_active": lord_finish_active,
            "enemy_lord_hp_ratio": enemy_lord_hp_ratio,
            "assault_units_count": assault_units_count,
        }
        if self.prices:
            ctx_kwargs["crossbow_net_margin"] = float(self.round_gold(works.CROSSBOWS))
            ctx_kwargs["bow_net_margin"] = float(self.round_gold(works.BOWS))
        if "unit_gold_costs" in getattr(DecisionContext, "__dataclass_fields__", ()):
            ctx_kwargs["unit_gold_costs"] = self._live_unit_prices()
        return DecisionContext.from_engine_config(self.engine_config, **ctx_kwargs)

    def _evaluate_mind(self, view, picture, visible_units):
        """Run declarative `MindEngine.evaluate()` on an immutable fairness-gated L0 `SeatView`.

        Cached at `mind_decision.effective_cadence_ticks` (O(1) hot path between decision ticks).
        Resets complete `MindState` on any observed tick rewind, epoch change, seat switch, or
        fairness profile change, and immediately invalidates a cached `emergency_home_defense`
        bundle ONLY when previously tracked living home threats die via verified observable death
        (NEVER on fog disappearance, missing snapshot, hidden assassins, or slot reuse).
        """
        self._ensure_mind_for_view(view)
        engine = getattr(self, "mind_engine", None)
        if engine is None or self.slot is None:
            return None
        players = view.get("players") or ()
        if not any(int(p.get("slot", -1)) == self.slot for p in players):
            return None
        tick = int(view.get("tick", 0))
        _raw_obs_tick = picture.get("_obs_tick")
        if _raw_obs_tick is None:
            _raw_obs_tick = picture.get("obs_tick")
        if _raw_obs_tick is None:
            _raw_obs_tick = picture.get("units_tick")
        obs_tick = int(_raw_obs_tick) if _raw_obs_tick is not None else tick
        epoch = int(getattr(self, "_load_epoch", 0))
        threat_key = (self.slot, epoch, self.fairness_profile)
        last_seen = getattr(self, "_mind_last_seen_tick", None)
        prev_key = getattr(self, "_mind_home_threat_key", None)
        if (last_seen is not None and tick < last_seen) or (
            prev_key is not None and prev_key != threat_key
        ):
            # Tick rewound or seat/epoch/fairness changed: wipe transient state & future beliefs cleanly!
            self.mind_state = engine.new_state(self.slot, load_epoch=epoch)
            self.mind_decision = None
            self._mind_last_tick = None
            self._mind_home_threat_units = {}
        self._mind_home_threat_key = threat_key
        self._mind_last_seen_tick = tick

        death_states = frozenset({111, 112, 113, 114, 115, 116})

        def _is_dead_unit(u):
            return bool(
                u.get("dying")
                or (u.get("state") in death_states)
                or (u.get("health") is not None and u["health"] <= 0)
            )

        def _pos_of(u):
            ux, uy = u.get("x"), u.get("y")
            return (int(ux), int(uy)) if (ux is not None and uy is not None) else None

        def _complete_meta(u):
            own = u.get("owner")
            utype = u.get("type")
            pos = _pos_of(u)
            if own is None or utype is None or pos is None:
                return None
            return (int(own), int(utype), pos)

        def _spatially_continuous(prev_pos, cur_pos, prev_tick, cur_tick):
            if prev_pos is None or cur_pos is None:
                return False
            dt = int(cur_tick) - int(prev_tick)
            if dt < 0:
                return False
            max_move = max(4, (dt // 4) + 3)
            return army.distance(prev_pos, cur_pos) <= max_move

        # Require complete `(owner, type, pos)` metadata for verified deaths (never bare slot IDs
        # or missing coordinates), and apply L0 assassin visibility prefiltering for direct callers
        # whose `visible_units` did not already pass through `situation.visible_units()`.
        # Fail closed on partial player lists: ANY foreign owner (`owner != self.slot` and not in
        # known `ally_slots`) — including unknown/omitted slots — is treated as hostile!
        players_map = {int(p["slot"]): p for p in players if p.get("slot") is not None}
        her_p = players_map.get(self.slot)
        her_team = int(her_p.get("team", 0)) if her_p is not None else 0
        ally_slots = {
            slot
            for slot, p in players_map.items()
            if slot != self.slot and her_team > 0 and int(p.get("team", 0)) == her_team
        }

        def _is_hostile_owner(own):
            return own is not None and int(own) != self.slot and int(own) not in ally_slots

        raw_dead_meta = {}
        for k, v in (picture.get("_verified_dead_meta") or {}).items():
            if not isinstance(v, (tuple, list)) or len(v) != 3:
                continue
            m_own, m_type, m_pos = v
            if (
                m_own is None
                or m_type is None
                or not isinstance(m_pos, (tuple, list))
                or len(m_pos) != 2
                or m_pos[0] is None
                or m_pos[1] is None
            ):
                continue
            raw_dead_meta[int(k)] = (int(m_own), int(m_type), (int(m_pos[0]), int(m_pos[1])))

        prefiltered_units = visible_units
        dead_by_nr = dict(raw_dead_meta)
        has_enemy_assassin = any(
            (
                u.get("type") is not None
                and int(u["type"]) == situation.ASSASSIN
                and _is_hostile_owner(u.get("owner"))
            )
            for u in (visible_units or ())
        ) or any(
            (m_type == situation.ASSASSIN and _is_hostile_owner(m_own))
            for m_own, m_type, _m_pos in raw_dead_meta.values()
        )
        if has_enemy_assassin:
            # Reuse the cached `_SoldierGrid` when `visible_units` is a matching `_VisibleUnits`
            # (zero extra grid builds on the `Player.sight()` hot path!) while STILL validating
            # independently supplied `_verified_dead_meta` and any direct-call unit rows.
            if (
                isinstance(visible_units, situation._VisibleUnits)
                and visible_units._vis_me == self.slot
                and visible_units._vis_radius == situation.ASSASSIN_SEEN
                and visible_units._vis_grid is not None
            ):
                obs_grid = visible_units._vis_grid
            else:
                own_soldiers = []
                for u in visible_units or ():
                    own = u.get("owner")
                    utype = u.get("type")
                    if (
                        own is not None
                        and int(own) == self.slot
                        and utype is not None
                        and int(utype) in situation._SOLDIER_TYPES
                        and not _is_dead_unit(u)
                    ):
                        s_pos = _pos_of(u)
                        if s_pos is not None:
                            own_soldiers.append(s_pos)
                obs_grid = situation.soldier_grid(own_soldiers, situation.ASSASSIN_SEEN)

            def _is_visible_row(own, utype, pos):
                if utype is None or int(utype) != situation.ASSASSIN or not _is_hostile_owner(own):
                    return True
                if pos is None:
                    return False
                return obs_grid.sees(pos[0], pos[1])

            if visible_units is not None:
                prefiltered_units = [
                    u
                    for u in visible_units
                    if _is_visible_row(u.get("owner"), u.get("type"), _pos_of(u))
                ]
            dead_by_nr = {
                nr_k: meta
                for nr_k, meta in raw_dead_meta.items()
                if _is_visible_row(meta[0], meta[1], meta[2])
            }

        living_for_mind = []
        living_by_nr = {}
        for u in prefiltered_units or ():
            nr = u.get("nr")
            meta = _complete_meta(u)
            if _is_dead_unit(u):
                if nr is not None and meta is not None:
                    dead_by_nr[int(nr)] = meta
            else:
                if meta is not None:
                    living_for_mind.append(u)
                if nr is not None:
                    living_by_nr[int(nr)] = meta

        tracked_home_threats = getattr(self, "_mind_home_threat_units", None)
        if tracked_home_threats is None:
            tracked_home_threats = self._mind_home_threat_units = {}

        if self.mind_decision is not None and tracked_home_threats:
            mil_int = getattr(self.mind_decision, "military_intent", None)
            mil_act = getattr(mil_int, "action", "")
            mil_params = getattr(mil_int, "params", None) or {}
            port_params = (
                getattr(getattr(self.mind_decision, "portfolio_intent", None), "params", None) or {}
            )
            is_cached_emergency = (
                mil_act in ("emergency_home_defense", "defend_home")
                or bool(mil_params.get("home_crisis_active", False))
                or bool(port_params.get("home_crisis_preempted", False))
            )
            if is_cached_emergency:
                matched_dead = set()
                for t_nr, entry in list(tracked_home_threats.items()):
                    t_own = entry["owner"]
                    t_type = entry["type"]
                    t_pos = entry["pos"]
                    t_tick = entry["tick"]
                    was_fogged = bool(entry.get("fogged", False))
                    if t_nr in living_by_nr:
                        l_meta = living_by_nr[t_nr]
                        if l_meta is not None:
                            l_own, l_type, l_pos = l_meta
                            if (
                                not was_fogged
                                and l_own == t_own
                                and l_type == t_type
                                and _spatially_continuous(t_pos, l_pos, t_tick, obs_tick)
                            ):
                                entry["pos"] = l_pos
                                entry["tick"] = obs_tick
                            else:
                                # Reused slot, incomplete/teleported observation, or return after fog gap -> lock fogged!
                                entry["fogged"] = True
                        else:
                            # Missing owner/type/pos on living row -> lock fogged without clearing `entry["pos"]`!
                            entry["fogged"] = True
                        continue
                    d_meta = dead_by_nr.get(t_nr)
                    if d_meta is not None:
                        d_own, d_type, d_pos = d_meta
                        if (
                            not was_fogged
                            and d_own == t_own
                            and d_type == t_type
                            and _spatially_continuous(t_pos, d_pos, t_tick, obs_tick)
                        ):
                            matched_dead.add(t_nr)
                        else:
                            # Unrelated corpse / teleported slot reuse / death after fog gap -> lock fogged!
                            entry["fogged"] = True
                    else:
                        # Vanished into fog or bare dead_units without complete `(owner, type, pos)` -> lock fogged!
                        entry["fogged"] = True
                # Always retire confirmed continuous deaths immediately so staggered deaths
                # (e.g. 3 die at tick 1201, remaining 2 die at tick 1202) accumulate cleanly!
                for dead_nr in matched_dead:
                    tracked_home_threats.pop(dead_nr, None)
                if matched_dead and not tracked_home_threats:
                    self.mind_decision = None
                    self._mind_last_tick = None

        if (
            self.mind_decision is not None
            and self._mind_last_tick is not None
            and self.mind_state is not None
            and self.mind_state.seat == self.slot
            and self.mind_state.load_epoch == epoch
            and tick >= self._mind_last_tick
            and (tick - self._mind_last_tick) < self.mind_decision.effective_cadence_ticks
        ):
            picture["mind_decision"] = self.mind_decision
            return self.mind_decision
        from ai.observe.seat_view import build_seat_view

        seat_view = build_seat_view(
            view,
            living_for_mind,
            picture.get("keeps") or {},
            self.slot,
            fairness=self.fairness_profile,
            load_epoch=epoch,
            engine_config=self.engine_config,
        )
        if self.mind_state is None or self.mind_state.seat != self.slot:
            self.mind_state = engine.new_state(self.slot, load_epoch=epoch)
        ctx = self._build_mind_context(picture, view=view)
        bundle = engine.evaluate(seat_view, self.mind_state, context=ctx)
        self.mind_decision = bundle
        self._mind_last_tick = tick
        # Record observable living enemy COMBAT home-threat continuity `(owner, type, pos, obs_tick)`
        # strictly from L0-fair observables (NEVER reading foreign engine UIDs, excluding workers!).
        from ai.mind.decision import COMBAT_UNIT_TYPES

        home = picture.get("home") or self.home
        enemies_set = set(picture.get("enemies") or ())
        allies_set = set(picture.get("allies") or ())
        if home is not None:
            new_tracked = {}
            for u in living_for_mind:
                nr = u.get("nr")
                own = u.get("owner")
                utype = u.get("type")
                if (
                    nr is None
                    or own is None
                    or utype is None
                    or own == self.slot
                    or own in allies_set
                ):
                    continue
                if enemies_set and own not in enemies_set:
                    continue
                if int(utype) not in COMBAT_UNIT_TYPES:
                    continue
                ux, uy = u.get("x"), u.get("y")
                if (
                    ux is not None
                    and uy is not None
                    and army.distance((ux, uy), home) <= army.HOME_RADIUS
                ):
                    new_tracked[int(nr)] = {
                        "owner": int(own),
                        "type": int(utype),
                        "pos": (int(ux), int(uy)),
                        "tick": obs_tick,
                        "fogged": False,
                    }
            self._mind_home_threat_units = new_tracked
        else:
            self._mind_home_threat_units = {}
        picture["mind_decision"] = bundle
        if self.engine_config is not None and getattr(self.engine_config, "decision_trace", False):
            self.note("mind", tick, **bundle.decision_actions_signature())
        return bundle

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

    def _sync_assassin_epoch(self, tick=None):
        """Clear seen-assassin tracking on match epoch change or observed tick rewind."""
        epoch = int(getattr(self, "_load_epoch", 0))
        prev_epoch = getattr(self, "_assassin_obs_epoch", epoch)
        prev_tick = getattr(self, "_assassin_obs_tick", None)
        rewound = tick is not None and prev_tick is not None and int(tick) < int(prev_tick)
        if prev_epoch != epoch or rewound:
            self.his_known.clear()
            self.his_shown.clear()
            self.his_met.clear()
            self.his_fell.clear()
            self.his_home.clear()
            self._enemy_assassins_seen.clear()
        self._assassin_obs_epoch = epoch
        if tick is not None:
            self._assassin_obs_tick = int(tick)

    def see_fall(self, picture, units):
        """Track seen enemy assassins by `(owner, unit_nr)` from visibility-filtered `units` (F14).

        An enemy assassin disappearing from the visibility-filtered unit list (walking back into
        fog/stealth or during a blind observation) is NEVER treated as dead. Seen assassins are
        retained through fog/blind observations and retired ONLY on:
        - observable death/capture (`dying`, death state 111..116, `health <= 0`, explicit
          `dead_units`, or owning enemy defeated when keeps are known),
        - confirmed slot reuse (`nr` now holds a different unit type, a different owner, or a
          different non-None `uid`),
        - match epoch reset (`_load_epoch` change / `new_match`), or
        - tick rewind (`tick < _assassin_obs_tick`).
        """
        tick = picture.get("tick") if isinstance(picture, dict) else None
        self._sync_assassin_epoch(tick)
        if isinstance(picture, dict) and picture.get("blind"):
            return
        explicit_dead = set(picture.get("dead_units") or ()) if isinstance(picture, dict) else set()
        keeps = (picture.get("keeps") or {}) if isinstance(picture, dict) else {}
        if not units and not explicit_dead and not keeps:
            return
        death_states = frozenset({111, 112, 113, 114, 115, 116})
        enemies = set(picture.get("enemies") or ()) if isinstance(picture, dict) else set()
        allies = set(picture.get("allies") or ()) if isinstance(picture, dict) else set()

        def _is_dead_unit(u):
            return bool(
                u.get("dying")
                or (u.get("state") in death_states)
                or (u.get("health") is not None and u["health"] <= 0)
            )

        by_nr = {}
        for u in units:
            nr = u.get("nr")
            if nr is not None:
                by_nr[nr] = u

        # 1. Retire ONLY on observable death/capture, confirmed slot reuse (type/owner/UID), or defeat.
        for key, meta in list(self.his_known.items()):
            tracked_owner, nr = key
            if nr in explicit_dead:
                self.his_known.pop(key, None)
                self.his_fell[tracked_owner] = self.his_fell.get(tracked_owner, 0) + 1
                continue
            if keeps and tracked_owner not in keeps and tracked_owner not in enemies:
                self.his_known.pop(key, None)
                self.his_fell[tracked_owner] = self.his_fell.get(tracked_owner, 0) + 1
                continue
            u = by_nr.get(nr)
            if u is None:
                # Absent from visibility-filtered list -> may have walked into fog; RETAIN!
                continue
            u_owner = u.get("owner")
            u_type = u.get("type")
            u_uid = u.get("uid")
            if _is_dead_unit(u) or u_owner != tracked_owner or u_type != army.ASSASSIN:
                self.his_known.pop(key, None)
                self.his_fell[tracked_owner] = self.his_fell.get(tracked_owner, 0) + 1
                continue
            prev_uid = meta.get("uid") if isinstance(meta, dict) else None
            if prev_uid is not None and u_uid is not None and u_uid != prev_uid:
                # Confirmed slot reuse by a brand-new assassin of the same owner
                pos = (
                    (u["x"], u["y"])
                    if (u.get("x") is not None and u.get("y") is not None)
                    else None
                )
                self.his_fell[tracked_owner] = self.his_fell.get(tracked_owner, 0) + 1
                self.his_known[key] = {"uid": u_uid, "last_pos": pos, "last_tick": tick}
                self.his_met[tracked_owner] = self.his_met.get(tracked_owner, 0) + 1

        # 2. Record currently visible living enemy assassins (without double-counting reappearances).
        shown_now = {}
        for u in units:
            if u.get("type") != army.ASSASSIN or _is_dead_unit(u):
                continue
            nr = u.get("nr")
            owner = u.get("owner")
            if nr is None or owner is None or owner == self.slot or owner in allies:
                continue
            if enemies and owner not in enemies:
                continue
            shown_now[nr] = owner
            key = (owner, nr)
            u_uid = u.get("uid")
            pos = (u["x"], u["y"]) if (u.get("x") is not None and u.get("y") is not None) else None
            if key not in self.his_known:
                self.his_known[key] = {"uid": u_uid, "last_pos": pos, "last_tick": tick}
                self.his_met[owner] = self.his_met.get(owner, 0) + 1
                self._enemy_assassins_seen.add(owner)
            else:
                rec = self.his_known[key]
                if isinstance(rec, dict):
                    if rec.get("uid") is None and u_uid is not None:
                        rec["uid"] = u_uid
                    if pos is not None:
                        rec["last_pos"] = pos
                    if tick is not None:
                        rec["last_tick"] = tick
        self.his_shown = shown_now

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
            seen = any(
                army.distance(at, house.corner) <= army.CLASH for at in picture["hostile"].values()
            )
            if struck > 0 and rest <= HEAT and not (now or house).burns and not seen:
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

    def his_assassins(self, view, picture=None):
        """enemy -> how many assassins he has as far as she has seen (aims.Unseen, F14).

        Strict human == computer equality under BOTH `fair_human_strict` AND `fair_vs_shc_ai`:
        NEITHER reads computer-lord assassin limits from AI files (`fight.json["assassins"]`) nor
        guesses enemy assassin counts from her own `self.had`. Every opponent is judged purely by
        seen assassins tracked in `self.his_known` plus observable unit counts. Keeps the 3-tuple
        `aims.Unseen(all, home, most=math.inf)` shape so `aims.py` / `guard.py` stay compatible."""
        if picture is None:
            view, picture = None, view
        aims, kind = army.strike.aims, army.ASSASSIN
        self._sync_assassin_epoch(picture.get("tick") if isinstance(picture, dict) else None)
        enemies = list(picture.get("enemies") or ())
        if isinstance(view, dict) and isinstance(view.get("buildings"), dict):
            self.posts |= {
                enemy
                for enemy in enemies
                if view["buildings"].get("%d:%d" % (enemy, army.POST_TYPE))
            }
        seen_slots = getattr(self, "_enemy_assassins_seen", None)
        if seen_slots is None:
            seen_slots = self._enemy_assassins_seen = set()

        # Count tracked seen assassins per owner from `self.his_known` (supporting canonical
        # `(owner, nr)` keys as well as legacy `{nr: owner}` test fixtures cleanly).
        known_counts = {}
        for k, v in self.his_known.items():
            if isinstance(k, tuple) and len(k) == 2:
                own = k[0]
            else:
                own = v
            known_counts[own] = known_counts.get(own, 0) + 1

        found = {}
        positions = picture.get("positions") or {}
        lord_tiles = picture.get("lord_tiles") or {}
        defence_kinds = picture.get("defence_kinds") or {}
        field_kinds = picture.get("field_kinds") or {}
        approaching_kinds = picture.get("approaching_kinds") or {}
        for enemy in enemies:
            tracked_n = known_counts.get(enemy, 0)
            visible_n = defence_kinds.get(enemy, {}).get(kind, 0) + field_kinds.get(enemy, {}).get(
                kind, 0
            )
            number = max(tracked_n, visible_n)
            if (
                number > 0
                or self.his_fell.get(enemy, 0) > 0
                or approaching_kinds.get(enemy, {}).get(kind, 0) > 0
            ):
                seen_slots.add(enemy)
            met = max(self.his_met.get(enemy, 0), number)
            lord = lord_tiles.get(enemy)
            if lord and any(aims.apart(at, lord) <= aims.SEES for at in positions.values()):
                there = defence_kinds.get(enemy, {}).get(kind, 0)
                self.his_home[enemy] = (met, there)
            then, there = self.his_home.get(enemy, (0, number))
            found[enemy] = aims.Unseen(number, min(number, there + max(0, met - then)), math.inf)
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
                gold - army.GOLD_RESERVE - self.price_of_men("defence", "lord_guard"),
            ),
            "income": income,
            "fire": s["peasants"],
            "open": s["open_jobs"],
            "jobs": self.would_bring(picture, growth.waiting(view, self.slot, self.types)),
            "idle": army.at_hand(picture, s["peasants"], s["open_jobs"]),
            "arrivals": army.ticks_per_peasant(picture["popularity"], rules=self.rules),
            "back": self.back,
        }

    def goods_worth(self, goods):
        """What the market pays for all that lies in her stores."""
        return sum(pieces * (self.prices or {}).get(ware, 0) for ware, pieces in goods.items())

    def _ledger_priority_order(self):
        """Pack field-driven reservation priority order for `self.ledger.allocate_in_order()`."""
        return ledger.priority_order_for_pack(getattr(self, "mind_pack", None))

    def _next_ledger_cmd_id(self, prefix):
        self._ledger_cmd_seq = getattr(self, "_ledger_cmd_seq", 0) + 1
        return f"{prefix}:{self.slot}:{self._ledger_cmd_seq}"

    def _sync_ledger_observed_deduction(self, *, gold=0.0, wood=0.0, stone=0.0, peasants=0):
        """Reflect an already-deducted & committed spend immediately in `self.ledger._observed`
        so same-look callers see updated `available()` without waiting for another `begin_look()`."""
        led = getattr(self, "ledger", None)
        if led is None or not hasattr(led, "_observed"):
            return
        synced = getattr(self, "_ledger_synced_obs", None)
        if synced is None:
            synced = self._ledger_synced_obs = {}
        for key, spent in (
            ("gold", gold),
            ("wood", wood),
            ("stone", stone),
            ("peasants", peasants),
        ):
            amt = float(spent or 0.0)
            if amt > 0.0:
                old_val = float(led._observed.get(key, 0.0))
                new_val = max(0.0, old_val - amt)
                led._observed[key] = new_val
                prev_entry = synced.get(key)
                pre_hi = max(old_val, prev_entry[0]) if prev_entry is not None else old_val
                synced[key] = (pre_hi, new_val)

    def _refresh_resource_ledger(self, picture, tick, *, men=True, chest=True, stone_claims=None):
        """Build a clean per-look `ResourceLedger` snapshot covering gold/stone/wood/peasants.

        - Hard liquid reserve (`army.GOLD_RESERVE`).
        - Shared defense claim (`shared_claim_id="defense_coverage"`) + `defense_chest_floor`:
          defense chest + open defense recruitment + Mind defence chest overlap via `max()`
          (never double-counted).
        - First-class `lord_guard` claim included consistently across `gold_to_spare()`, `means()`,
          `supply()`, `bastion()`, `manage_siege_production()`, and `buy_stone()`.
        - Independent claims (`keep_guard`, `raid`, `escort`, `strike`, stone claims) SUMMED.
        - Same-tick refreshes preserve active transactional/subsystem reservations so an active
          stone/gold/wood hold (e.g., barracks or building batch) is NEVER wiped mid-look.
        """
        led = getattr(self, "ledger", None)
        epoch = int(getattr(self, "_load_epoch", 0))
        if led is None or getattr(self, "_ledger_epoch", epoch) != epoch:
            led = self.ledger = ledger.ResourceLedger(pack=getattr(self, "mind_pack", None))
            self._ledger_epoch = epoch
            self._refresh_res_ids = set()
        else:
            led.set_priority_order_for_pack(getattr(self, "mind_pack", None))
        now_tick = int(
            tick if tick is not None else picture.get("tick", getattr(self, "_tick", 0)) or 0
        )
        if not picture.get("blind", True):
            try:
                holds = self.mason.holds + self.warning(picture)
                earned = int((picture.get("means") or {}).get("income", 0) * holds)
                wc_pic = dict(picture, coming=self.coming)
                if "army" not in wc_pic:
                    wc_pic["army"] = {"melee": [], "ranged": [], "raiders": []}
                ready = self._watch_chest(wc_pic)
                self.chest_seen = max(0, ready - earned)
            except KeyError:
                pass
        chest_floor = 0.0
        mind_chest = 0
        if chest and self.chest_seen > 0:
            chest_floor = max(chest_floor, float(self.chest_seen))
        if chest and self.mind_decision is not None and self.mind_pack is not None:
            directives = self._mind_directives()
            mil_action = self.mind_decision.military_intent.action
            eco_intent = getattr(self.mind_decision, "economy_intent", None)
            eco_approved = bool(
                directives.get("payback_approved", eco_intent.params.get("payback_approved", False))
            )
            req_chest = float(directives.get("required_chest", 0.0) or 0.0)
            if mil_action in ("defend_home", "emergency_home_defense") or not eco_approved:
                mind_chest = int(
                    round(
                        max(
                            req_chest,
                            self.mind_pack.military.defence_chest_coverage
                            * max(150.0, float(self.chest_seen)),
                        )
                    )
                )
                if mind_chest > 0:
                    chest_floor = max(chest_floor, float(mind_chest))
        raw_peasants = (picture.get("means") or {}).get("idle")
        if raw_peasants is None:
            raw_peasants = picture.get("idle_peasants", 0)
        pic_obs = {
            "gold": float(picture.get("gold", 0) or 0),
            "stone": float(picture.get("stone", 0) or 0),
            "wood": float(picture.get("wood", 0) or 0),
            "peasants": float(max(0, int(raw_peasants or 0))),
        }
        same_tick = led.tick == now_tick
        is_hypothetical = bool(picture.get("_hypothetical"))
        if not same_tick:
            self._ledger_synced_obs = {}
        refresh_ids = getattr(self, "_refresh_res_ids", None)
        if refresh_ids is None:
            refresh_ids = self._refresh_res_ids = set()
        saved_obs = dict(led._observed) if (same_tick and is_hypothetical) else None
        preserved_res = []
        preserved_tokens = {}
        if same_tick:
            preserved_res = [
                r
                for r in led._reservations
                if r.status == "active" and r.reservation_id not in refresh_ids
            ]
            preserved_tokens = dict(led._active_tokens)
            synced_obs = getattr(self, "_ledger_synced_obs", None) or {}
            for key in ("gold", "stone", "wood", "peasants"):
                prev_obs = float(led._observed.get(key, 0.0))
                if key in synced_obs:
                    pre_hi, post_lo = synced_obs[key]
                    if pic_obs[key] > pre_hi:
                        # Fresh delivery arrived during slow bridge answers on the same tick!
                        synced_obs.pop(key, None)
                    else:
                        pic_obs[key] = min(pic_obs[key], float(post_lo))
                unshared_res = sum(
                    float(r.amount(key)) for r in preserved_res if r.shared_claim_id is None
                )
                shared_groups: dict[str, float] = {}
                for r in preserved_res:
                    if r.shared_claim_id is not None:
                        amt_r = float(r.amount(key))
                        if amt_r > shared_groups.get(r.shared_claim_id, 0.0):
                            shared_groups[r.shared_claim_id] = amt_r
                held_k = float(led.unsettled(key)) + unshared_res + sum(shared_groups.values())
                if held_k > 0.0 and prev_obs > 0.0:
                    # Preserve active reservation & unsettled spend headroom for `key` WITHOUT
                    # inflating unrelated resources (e.g. `gold` during wood-reserved builds or
                    # hypothetical `shopping()` iterations — Opus Blocker #1!).
                    pic_obs[key] = min(prev_obs, pic_obs[key] + held_k)
        led.begin_look(
            now_tick,
            gold=pic_obs["gold"],
            stone=pic_obs["stone"],
            wood=pic_obs["wood"],
            peasants=max(0, int(pic_obs["peasants"])),
            clear_ephemeral=True,
            defense_chest_floor=chest_floor,
        )
        if preserved_res or preserved_tokens:
            existing_ids = {r.reservation_id for r in led._reservations}
            for r in preserved_res:
                if r.reservation_id not in existing_ids:
                    led._reservations.append(r)
                    existing_ids.add(r.reservation_id)
            led._active_tokens.update(preserved_tokens)
        new_refresh_ids = set()

        def _add_refresh_res(*args, **kwargs):
            r = led.reserve(*args, **kwargs)
            if r is not None and hasattr(r, "reservation_id"):
                new_refresh_ids.add(r.reservation_id)
            return r

        if army.GOLD_RESERVE > 0:
            _add_refresh_res(purpose="reserve", priority=100, gold=float(army.GOLD_RESERVE))
        # Shared defense coverage group: chest_seen, open defence need, and Mind defense chest overlap via max().
        if chest and self.chest_seen > 0:
            _add_refresh_res(
                purpose="defense",
                priority=90,
                gold=float(self.chest_seen),
                shared_claim_id="defense_coverage",
            )
        def_men_gold = self.price_of_men("defence")
        if def_men_gold > 0:
            _add_refresh_res(
                purpose="defense",
                priority=90,
                gold=float(def_men_gold),
                shared_claim_id="defense_coverage",
            )
        if chest and self.mind_decision is not None and self.mind_pack is not None:
            mil_action = self.mind_decision.military_intent.action
            eco_intent = getattr(self.mind_decision, "economy_intent", None)
            if mind_chest > 0:
                _add_refresh_res(
                    purpose="defense",
                    priority=90,
                    gold=float(mind_chest),
                    shared_claim_id="defense_coverage",
                )
            if eco_intent.action == "consolidate_treasury" and mil_action not in (
                "defend_home",
                "emergency_home_defense",
            ):
                _add_refresh_res(
                    purpose="economy",
                    priority=60,
                    gold=float(max(100, int(round(0.25 * max(0, float(picture.get("gold", 0))))))),
                )
        # First-class `lord_guard` claim (consistent across gold_to_spare, means, buy_stone!)
        lg_gold = self.price_of_men("lord_guard")
        if lg_gold > 0:
            _add_refresh_res(purpose="lord_guard", priority=85, gold=float(lg_gold))
        # Independent recruitment claims: SUMMED
        for purpose_name, prio in (("keep_guard", 80), ("raid", 50), ("escort", 55)):
            amt = self.price_of_men(purpose_name)
            if amt > 0:
                _add_refresh_res(purpose=purpose_name, priority=prio, gold=float(amt))
        if men:
            strike_gold = self.price_of_men("strike")
            if strike_gold > 0:
                _add_refresh_res(purpose="offense", priority=45, gold=float(strike_gold))
        # Independent stone claims: SUMMED (ring + siege_reload + barracks + bastion + blacksmith + granary)
        if stone_claims:
            for purpose_name, qty in stone_claims:
                if qty > 0:
                    _add_refresh_res(purpose=purpose_name, priority=70, stone=float(qty))
        self._refresh_res_ids = new_refresh_ids
        snap = led.snapshot()
        if saved_obs is not None:
            led._observed.update(saved_obs)
        return snap

    def pays(
        self,
        tick,
        gold,
        *,
        deducted=False,
        command_id=None,
        purpose="spend",
        stone=0.0,
        wood=0.0,
        peasants=0,
        expires_at=None,
    ):
        """She has ordered something for so much gold: men, wood, stone, a building. What her people eat and drink is not paid from
        what she earns: it lowers it. Pass `deducted=True` when the caller already deducted the same gold from `picture["gold"]`
        so same-tick tribute/spend checks and `self.ledger` never double-debit treasury."""
        self.paid.append((tick, gold))
        if not deducted:
            self._tick_spent = getattr(self, "_tick_spent", 0) + gold
        led = getattr(self, "ledger", None)
        if led is not None and (gold > 0 or stone > 0 or wood > 0 or peasants > 0):
            cmd_id = command_id or self._next_ledger_cmd_id(purpose)
            eff_exp = int(tick) + 1 if expires_at is None else int(expires_at)
            led.record_spend(
                cmd_id,
                purpose=purpose,
                gold=max(0.0, float(gold)),
                stone=max(0.0, float(stone)),
                wood=max(0.0, float(wood)),
                peasants=max(0, int(peasants)),
                expires_at=eff_exp,
                balance_already_deducted=bool(deducted),
            )
            return cmd_id
        return command_id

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
        chains = self.active_chains()
        worths = {ware: self.value(ware) or 0.0 for ware in chains}
        worths.update(self.dear(picture, worths))
        best = {}
        for ware, chain in chains.items():
            for code in chain:
                best[code] = max(best.get(code, 0.0), worths[ware])
        month = sum(best.get(code, 0.0) * number for code, number in waiting.items())
        return month / economy.MONTH_TICKS

    def stake(self, picture, seen):
        """The gold all she has is worth: what lies in her chest, her houses and her fighters (aims.prize)."""
        houses = raid.houses(seen["buildings"], [self.slot]) if seen else {}
        men = sum(self._soldier_worth(kind) for kind in picture["kinds"].values())
        return picture["gold"] + sum(house.worth for house in houses.values()) + men

    def price_of_men(self, *purposes):
        """The gold for those who are missing for these purposes (army.needs) using live unit prices."""
        total = 0
        for need in self.open_needs:
            if need["purpose"] in purposes:
                kind = need["unit_type"]
                live_p = self._unit_gold_price(kind)
                unit_p = army.PRICE[kind] if live_p is None else live_p
                total += need["missing"] * unit_p
        return total

    def work(self, view, picture, seen):
        """What this view brings for her castle: her books, her stockpile, whom she recruits, what she builds, her market."""
        if self.stopped:
            return None
        # her trees and the places the game has named are asked for once a view (preserving stock_up's
        # verified places into the next view's build when standing buildings did not change)
        tick = view["tick"]
        self._tick = tick
        self._tick_spent = 0
        if "_observed_goods" not in picture and isinstance(picture.get("goods"), dict):
            picture["_observed_goods"] = dict(picture["goods"])
        prev_built = self.built if self.doors is not None else None
        prev_known = self.known_places if self._keep_known else {}
        self.trees_read = self._trees_tick == tick
        self.known_places = {}
        self.doors, self.other_doors, self.built = None, None, []
        self.stores, self.huts, self.farms = [], [], None
        self.wells, self.own_tiles, self.corners = [], None, None
        self.piles, self.quarries, self.slots = [], [], None
        self.fletchers, self.stone_piles, self.tethers, self.blocks = [], [], [], []
        self._quarry_boxes, self._mine_boxes = [], []
        self.hut_numbers, self.shop_sites, self.far_doors, self.wood_at = {}, set(), set(), []
        self.to_clear = None
        if seen:
            seen = self.enforce_fairness_seen(seen)
            self.castle_seen(seen["buildings"], prev_built=prev_built, prev_known=prev_known)
            self.losses(tick, seen["buildings"])
        else:
            self._keep_known = False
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
        if self.stopped:
            return None
        with self.part("workshops"):
            self.lay_out(view, picture)
        if self.stopped:
            return None
        with self.part("building"):
            built = self.build_and_move(view, picture)
            if not self.stopped:
                self.clear_ground(view, picture, seen)
            if not self.stopped:
                self.relocate_hut(view, picture, seen)
            if not self.stopped:
                self.tools(view, picture)
        if self.stopped:
            return built
        with self.part("defences"):
            self.fortify(view, picture, built)
            self.settled = self.settled or not self.opening
            if not self.stopped:
                self.granary_moat(view, picture)
            if not self.stopped:
                self.rampart(view, picture, seen)
            if not self.stopped:
                self.bastion(view, picture)
            if not self.stopped:
                self.manage_siege_production(tick, view, picture, self.mind_decision, seen=seen)
        if self.stopped:
            return built
        with self.part("market"):
            self.provide(view, picture)
            self.supply(view, picture)
            self.trade(view, picture)
            self._maybe_send_tribute(view["tick"], picture)
        return built

    @staticmethod
    def _fortification_score(val):
        """Scalar fortification weight from either a numeric score or a list of fortification dicts."""
        if isinstance(val, (int, float)):
            return float(val)
        if isinstance(val, (list, tuple)):
            total = 0.0
            for item in val:
                if isinstance(item, dict):
                    btype = int(item.get("type", 0))
                    total += float(situation.FORTIFICATION_WEIGHTS.get(btype, 6.0))
                elif isinstance(item, (int, float)):
                    total += float(item)
            return total
        return 0.0

    @staticmethod
    def _iter_unit_rows(units_table):
        """Yield normalized living unit dicts from bridge `{columns, rows}` or list-of-dicts tables."""
        death_states = (111, 112, 113, 114, 115, 116)
        if isinstance(units_table, dict) and "columns" in units_table and "rows" in units_table:
            cols = units_table.get("columns") or ()

            def _col(*names):
                for name in names:
                    if name in cols:
                        return cols.index(name)
                return None

            i_nr = _col("number", "nr")
            i_own = _col("owner", "besitzer", "herr")
            i_typ = _col("type", "typ", "art")
            i_x = _col("x")
            i_y = _col("y")
            if None in (i_own, i_typ, i_x, i_y):
                return
            i_hp = _col("health", "leben", "hp")
            i_st = _col("state", "zustand")
            i_dead = _col("dying", "tot")
            i_uid = _col("uid", "kennung")
            i_tk = _col("target_kind", "zielart")
            i_tu = _col("target_unit", "zieleinheit")
            i_tb = _col("target_building", "zielgebaeude")
            for idx, row in enumerate(units_table.get("rows") or ()):
                if i_dead is not None and row[i_dead]:
                    continue
                st = row[i_st] if i_st is not None else None
                if st in death_states:
                    continue
                hp = row[i_hp] if i_hp is not None else None
                if hp is not None and hp <= 0:
                    continue
                if None in (row[i_own], row[i_typ], row[i_x], row[i_y]):
                    continue
                raw_uid = row[i_uid] if i_uid is not None else None
                uid_val = int(raw_uid) if (raw_uid is not None and int(raw_uid) > 0) else None
                yield {
                    "nr": int(row[i_nr]) if i_nr is not None else idx,
                    "owner": int(row[i_own]),
                    "type": int(row[i_typ]),
                    "x": int(row[i_x]),
                    "y": int(row[i_y]),
                    "hp": int(hp) if hp is not None else None,
                    "state": int(st) if st is not None else None,
                    "uid": uid_val,
                    "target_kind": int(row[i_tk]) if i_tk is not None else None,
                    "target_unit": int(row[i_tu]) if i_tu is not None else None,
                    "target_building": int(row[i_tb]) if i_tb is not None else None,
                }
            return
        if isinstance(units_table, list):
            for idx, row in enumerate(units_table):
                if not isinstance(row, dict):
                    continue
                if row.get("dying") or row.get("tot"):
                    continue
                st = row.get("state", row.get("zustand"))
                if st in death_states:
                    continue
                hp = row.get("health", row.get("leben", row.get("hp")))
                if hp is not None and hp <= 0:
                    continue
                owner = row.get("owner", row.get("besitzer"))
                utype = row.get("type", row.get("typ"))
                ux = row.get("x")
                uy = row.get("y")
                if None in (owner, utype, ux, uy):
                    continue
                raw_uid = row.get("uid", row.get("kennung"))
                uid_val = int(raw_uid) if (raw_uid is not None and int(raw_uid) > 0) else None
                yield {
                    "nr": int(row.get("nr", row.get("number", idx))),
                    "owner": int(owner),
                    "type": int(utype),
                    "x": int(ux),
                    "y": int(uy),
                    "hp": int(hp) if hp is not None else None,
                    "state": int(st) if st is not None else None,
                    "uid": uid_val,
                    "target_kind": (
                        int(row["target_kind"])
                        if row.get("target_kind") is not None
                        else (int(row["zielart"]) if row.get("zielart") is not None else None)
                    ),
                    "target_unit": (
                        int(row["target_unit"])
                        if row.get("target_unit") is not None
                        else (
                            int(row["zieleinheit"]) if row.get("zieleinheit") is not None else None
                        )
                    ),
                    "target_building": (
                        int(row["target_building"])
                        if row.get("target_building") is not None
                        else (
                            int(row["zielgebaeude"])
                            if row.get("zielgebaeude") is not None
                            else None
                        )
                    ),
                }

    @staticmethod
    def _iter_building_rows(buildings_table):
        """Yield normalized active building dicts from bridge `{columns, rows}` or list-of-dicts tables."""
        if (
            isinstance(buildings_table, dict)
            and "columns" in buildings_table
            and "rows" in buildings_table
        ):
            cols = buildings_table.get("columns") or ()

            def _col(*names):
                for name in names:
                    if name in cols:
                        return cols.index(name)
                return None

            i_nr = _col("number", "nr")
            i_own = _col("owner", "besitzer")
            i_typ = _col("type", "typ")
            i_x = _col("x")
            i_y = _col("y")
            if None in (i_nr, i_own, i_typ, i_x, i_y):
                return
            i_hp = _col("health", "leben", "hp")
            i_st = _col("state", "zustand")
            i_uid = _col("uid")
            for row in buildings_table.get("rows") or ():
                if i_st is not None and row[i_st] == 3:
                    continue
                hp = row[i_hp] if i_hp is not None else None
                if hp is not None and hp < 0:
                    continue
                yield {
                    "nr": int(row[i_nr]),
                    "owner": int(row[i_own]),
                    "type": int(row[i_typ]),
                    "x": int(row[i_x]),
                    "y": int(row[i_y]),
                    "hp": int(hp) if hp is not None else 0,
                    "uid": int(row[i_uid]) if i_uid is not None else 0,
                    "state": int(row[i_st]) if i_st is not None else None,
                }
            return
        if isinstance(buildings_table, list):
            for row in buildings_table:
                if not isinstance(row, dict):
                    continue
                if row.get("state", row.get("zustand")) == 3:
                    continue
                hp = row.get("health", row.get("leben", row.get("hp")))
                if hp is not None and hp < 0:
                    continue
                nr = row.get("nr", row.get("number"))
                owner = row.get("owner", row.get("besitzer"))
                btype = row.get("type", row.get("typ"))
                bx = row.get("x")
                by = row.get("y")
                if None in (nr, owner, btype, bx, by):
                    continue
                yield {
                    "nr": int(nr),
                    "owner": int(owner),
                    "type": int(btype),
                    "x": int(bx),
                    "y": int(by),
                    "hp": int(hp) if hp is not None else 0,
                    "uid": int(row.get("uid", 0)),
                    "state": row.get("state", row.get("zustand")),
                }

    def _extract_own_siege(self, picture, units_table):
        """Populate `picture['own_mobile_siege']`, `mobile_siege_kinds`, `own_tower_engines`,
        and `unmanned_field_siege` (unmanned Catapult/Trebuchet/Battering Ram with `state == 6`)."""
        mobile_types = (
            siege.facts.CATAPULT,
            siege.facts.TREBUCHET,
            siege.facts.BATTERING_RAM,
        )
        tower_engine_types = (siege.facts.BALLISTA, siege.facts.MANGONEL)
        mobile_ids = []
        mobile_kinds = {}
        tower_engines = []
        unmanned_field_siege = []
        own_uids = {}
        positions = picture.get("positions")
        if positions is None:
            positions = {}
            picture["positions"] = positions
        for unit in self._iter_unit_rows(units_table):
            if unit["owner"] != self.slot:
                continue
            if unit.get("uid") is not None and int(unit["uid"]) > 0:
                own_uids[unit["nr"]] = int(unit["uid"])
            utype = unit["type"]
            if utype in mobile_types:
                # OpenSHC UpdateCatapult/UpdateTrebuchet/UpdateBallista: state 6 == unmanned
                if unit["state"] == 6:
                    entry = {
                        "nr": unit["nr"],
                        "type": utype,
                        "x": unit["x"],
                        "y": unit["y"],
                        "state": unit["state"],
                    }
                    if unit.get("uid") is not None:
                        entry["uid"] = int(unit["uid"])
                    unmanned_field_siege.append(entry)
                    continue
                nr = unit["nr"]
                mobile_ids.append(nr)
                mobile_kinds[nr] = utype
                positions[nr] = (unit["x"], unit["y"])
            elif utype in tower_engine_types:
                entry = {
                    "nr": unit["nr"],
                    "type": utype,
                    "x": unit["x"],
                    "y": unit["y"],
                    "state": unit["state"],
                }
                if unit.get("uid") is not None:
                    entry["uid"] = int(unit["uid"])
                tower_engines.append(entry)
        picture["own_mobile_siege"] = sorted(mobile_ids)
        picture["mobile_siege_kinds"] = mobile_kinds
        picture["own_tower_engines"] = tower_engines
        picture["unmanned_field_siege"] = unmanned_field_siege
        if own_uids:
            pic_uids = dict(picture.get("unit_uids") or {})
            pic_uids.update(own_uids)
            picture["unit_uids"] = pic_uids
        pic_uids_lookup = picture.get("unit_uids") or {}
        if picture.get("siege_engines"):
            for eng in picture["siege_engines"]:
                nr = int(eng["nr"])
                uid_val = own_uids.get(nr)
                if uid_val is None:
                    uid_val = pic_uids_lookup.get(nr)
                if uid_val is not None:
                    eng["uid"] = int(uid_val)

    def _extract_enemy_walls(self, picture, listed=None):
        """Extract L0-fair observed enemy walls (`enemy_walls` & `enemy_wall_tiles`) from
        visible enemy wall buildings and/or the terrain wall layer around enemy keeps (never traps 67/68)."""
        enemy_slots = set(picture.get("enemies") or ())
        if not enemy_slots:
            picture["enemy_walls"] = {}
            picture["enemy_wall_tiles"] = {}
            return
        enemy_walls = {slot: [] for slot in enemy_slots}
        enemy_wall_tiles = {slot: [] for slot in enemy_slots}
        seen_tiles = {slot: set() for slot in enemy_slots}
        # 1. Visible wall rows from buildings table (wood/stone wall types 72/73; never traps 67/68)
        if isinstance(listed, dict):
            cols = listed.get("columns") or ()
            if all(name in cols for name in ("number", "owner", "type", "x", "y")):
                i_nr, i_own, i_typ, i_x, i_y = (
                    cols.index("number"),
                    cols.index("owner"),
                    cols.index("type"),
                    cols.index("x"),
                    cols.index("y"),
                )
                i_hp = cols.index("health") if "health" in cols else None
                i_st = cols.index("state") if "state" in cols else None
                wall_btypes = frozenset({72, 73})
                for row in listed.get("rows") or ():
                    if i_st is not None and row[i_st] == 3:
                        continue
                    hp = int(row[i_hp]) if i_hp is not None else 1
                    if i_hp is not None and hp <= 0:
                        continue
                    owner = row[i_own]
                    btype = row[i_typ]
                    if owner in enemy_slots and btype in wall_btypes:
                        wx, wy = int(row[i_x]), int(row[i_y])
                        enemy_walls[owner].append(
                            {
                                "nr": int(row[i_nr]),
                                "type": int(btype),
                                "x": wx,
                                "y": wy,
                                "hp": hp,
                            }
                        )
                        if (wx, wy) not in seen_tiles[owner]:
                            seen_tiles[owner].add((wx, wy))
                            enemy_wall_tiles[owner].append((wx, wy))
        elif isinstance(listed, (list, tuple)):
            wall_btypes = frozenset({72, 73})
            for row in listed:
                if not isinstance(row, dict):
                    continue
                if row.get("state") == 3:
                    continue
                hp = int(row.get("health", row.get("hp", 1)) or 0)
                if "health" in row and hp <= 0:
                    continue
                owner = row.get("owner")
                btype = int(row.get("type", 0) or 0)
                rx, ry = row.get("x"), row.get("y")
                if (
                    owner in enemy_slots
                    and btype in wall_btypes
                    and rx is not None
                    and ry is not None
                ):
                    wx, wy = int(rx), int(ry)
                    enemy_walls[owner].append(
                        {
                            "nr": int(row.get("nr", row.get("id", 0)) or 0),
                            "type": btype,
                            "x": wx,
                            "y": wy,
                            "hp": hp,
                        }
                    )
                    if (wx, wy) not in seen_tiles[owner]:
                        seen_tiles[owner].add((wx, wy))
                        enemy_wall_tiles[owner].append((wx, wy))
        # 2. Visible terrain wall layer (`roads.ways.WALL`) around each standing enemy keep (cached)
        road_map = getattr(self.roads, "map", None)
        keeps = picture.get("keeps") or {}
        enemy_keeps = {
            int(s): tuple(keeps[s]) for s in enemy_slots if s in keeps and keeps[s] is not None
        }
        if road_map is not None and enemy_keeps:
            map_rev = getattr(road_map, "_rev", None)
            all_keeps = {int(s): tuple(pt) for s, pt in keeps.items() if pt is not None}
            cache_key = (id(road_map), map_rev, tuple(sorted(all_keeps.items())))
            cached = getattr(self, "_enemy_walls_cache", None)
            if cached is not None and map_rev is not None and cached[0] == cache_key:
                terrain_tiles = cached[1]
            else:
                terrain_tiles = {s: [] for s in enemy_keeps}
                logic = road_map.logic
                wall_bit = roads.ways.WALL
                cell_fn = roads.ways.cell
                on_map_fn = fortress.on_map
                span = 30
                for e_slot, (ekx, eky) in enemy_keeps.items():
                    x0, x1 = max(0, ekx - span), min(hands.MAP_TILES - 1, ekx + span)
                    y0, y1 = max(0, eky - span), min(hands.MAP_TILES - 1, eky + span)
                    found_e = []
                    for y in range(y0, y1 + 1):
                        for x in range(x0, x1 + 1):
                            if not on_map_fn((x, y)):
                                continue
                            if not (logic[cell_fn((x, y))] & wall_bit):
                                continue
                            d_own = max(abs(x - ekx), abs(y - eky))
                            if any(
                                other_s != e_slot and max(abs(x - okx), abs(y - oky)) < d_own
                                for other_s, (okx, oky) in all_keeps.items()
                            ):
                                continue
                            found_e.append((x, y))
                    terrain_tiles[e_slot] = found_e
                if map_rev is not None:
                    self._enemy_walls_cache = (cache_key, terrain_tiles)
            for e_slot, tiles in terrain_tiles.items():
                if e_slot not in seen_tiles:
                    continue
                for wx, wy in tiles:
                    if (wx, wy) not in seen_tiles[e_slot]:
                        seen_tiles[e_slot].add((wx, wy))
                        enemy_wall_tiles[e_slot].append((wx, wy))
                        enemy_walls[e_slot].append(
                            {"nr": None, "type": 73, "x": wx, "y": wy, "hp": 1}
                        )
        picture["enemy_walls"] = enemy_walls
        picture["enemy_wall_tiles"] = enemy_wall_tiles

    def _extract_fortifications(self, picture, listed):
        """Derive own gatehouses/towers AND visible enemy gatehouses/towers/walls from live tables."""
        self._extract_enemy_walls(picture, listed)
        cols = listed.get("columns") or ()
        if not all(name in cols for name in ("number", "owner", "type", "x", "y")):
            return
        i_nr, i_own, i_typ, i_x, i_y = (
            cols.index("number"),
            cols.index("owner"),
            cols.index("type"),
            cols.index("x"),
            cols.index("y"),
        )
        i_uid = cols.index("uid") if "uid" in cols else None
        i_hp = cols.index("health") if "health" in cols else None
        i_st = cols.index("state") if "state" in cols else None
        # OpenSHC visible stone/wood gatehouses (45, 46, 47, 48) and towers (74..78); never traps 67/68!
        enemy_fort_types = frozenset((*fortress.facts.GATES, 47, 48, *fortress.facts.TOWERS))
        enemy_slots = set(picture.get("enemies") or ())
        enemy_forts = {slot: [] for slot in enemy_slots}
        gates = []
        raw_towers = []
        for row in listed.get("rows") or ():
            if i_st is not None and row[i_st] == 3:
                continue
            hp = int(row[i_hp]) if i_hp is not None else 0
            if i_hp is not None and hp <= 0:
                continue
            owner = row[i_own]
            btype = row[i_typ]
            if owner in enemy_slots and btype in enemy_fort_types:
                enemy_forts[owner].append(
                    {
                        "nr": int(row[i_nr]),
                        "type": int(btype),
                        "x": int(row[i_x]),
                        "y": int(row[i_y]),
                        "hp": hp if i_hp is not None else 1,
                    }
                )
                continue
            if owner != self.slot:
                continue
            entry = {
                "id": row[i_nr],
                "tile": (row[i_x], row[i_y]),
                "type": btype,
                "uid": row[i_uid] if i_uid is not None else 0,
            }
            if btype in fortress.facts.GATES:
                entry["garrison_tile"] = fortress.walkable_roof_tile(entry["tile"], btype)
                gates.append(entry)
            elif btype in fortress.GARRISONABLE_TOWERS:
                entry["garrison_tile"] = fortress.walkable_roof_tile(entry["tile"], btype)
                raw_towers.append(entry)
        prev_forts = picture.get("enemy_fortifications")
        if isinstance(prev_forts, dict):
            picture["enemy_fortification_scores"] = {
                slot: self._fortification_score(val) for slot, val in prev_forts.items()
            }
        picture["enemy_fortifications"] = enemy_forts
        gate_tiles = set()
        for gate in gates:
            gate_tiles.update(fortress.building_footprint(gate["tile"], gate["type"]))
        wall_tiles = set()
        stair_anchors = set()
        crenellated = set()
        road_map = getattr(self.roads, "map", None)
        home = picture.get("home")
        if road_map is not None and home is not None:
            map_rev = getattr(road_map, "_rev", None)
            cache = getattr(self, "_fortress_terrain_cache", None)
            cache_key = (id(road_map), map_rev, home)
            if cache is not None and map_rev is not None and cache[0] == cache_key:
                wall_tiles, stair_anchors, crenellated, walls_sorted = cache[1]
            else:
                hx, hy = home
                span = army.HOME_RADIUS + 20
                x0, x1 = max(0, hx - span), min(hands.MAP_TILES - 1, hx + span)
                y0, y1 = max(0, hy - span), min(hands.MAP_TILES - 1, hy + span)
                stair_tiles = []
                logic = road_map.logic
                wall_bit = roads.ways.WALL
                merlon_bit = roads.ways.MERLON
                stairs_bit = roads.ways.STAIRS
                cell_fn = roads.ways.cell
                on_map_fn = fortress.on_map
                for y in range(y0, y1 + 1):
                    for x in range(x0, x1 + 1):
                        if not on_map_fn((x, y)):
                            continue
                        flags = logic[cell_fn((x, y))]
                        if flags & wall_bit:
                            wall_tiles.add((x, y))
                            if flags & merlon_bit:
                                crenellated.add((x, y))
                        if flags & stairs_bit:
                            stair_tiles.append((x, y))
                for st in stair_tiles:
                    for nb in fortress.orthogonal_neighbors(st):
                        if nb in wall_tiles:
                            stair_anchors.add(nb)
                walls_sorted = sorted(wall_tiles)
                if map_rev is not None:
                    self._fortress_terrain_cache = (
                        cache_key,
                        (wall_tiles, stair_anchors, crenellated, walls_sorted),
                    )
        else:
            walls_sorted = []
        towers = []
        for tower in raw_towers:
            val = fortress.validate_attached_tower(
                tower["tile"],
                tower["type"],
                wall_tiles,
                gate_tiles,
                stair_anchors,
                crenellated=crenellated,
            )
            towers.append(dict(tower, attached=bool(val.attached)))
        picture["fortress_gates"] = gates
        picture["fortress_towers"] = towers
        picture["fortress_walls"] = list(walls_sorted)

    def _maybe_send_tribute(self, tick, picture):
        """Send F3 allied-only tribute for explicit requests or visibly distressed teammates."""
        explicit = picture.get("tribute_requests")
        if explicit:
            self.send_allied_tribute(tick, picture, explicit)
            return
        allies = picture.get("allies") or ()
        if not allies or picture.get("blind") or self.hands is None or self.slot is None:
            return
        # Strictly respect `tribute_surplus_share <= 0` — NEVER gift gold when policy forbids it!
        if (
            self.mind_pack is not None
            and getattr(self.mind_pack, "team", None) is not None
            and float(self.mind_pack.team.tribute_surplus_share) <= 0.0
        ):
            return
        pic_with_prices = dict(picture, unit_prices=self._live_unit_prices())
        ally_prio = (
            float(self.mind_pack.team.ally_defense_priority)
            if self.mind_pack is not None and getattr(self.mind_pack, "team", None) is not None
            else 1.0
        )
        tribute_share = (
            float(self.mind_pack.team.tribute_surplus_share)
            if self.mind_pack is not None and getattr(self.mind_pack, "team", None) is not None
            else 0.35
        )
        directives = self._mind_directives()
        mind_tribute_val = int(directives.get("tribute_gold", 0) or 0)
        if ally_prio >= 1.2:
            reserve = max(300, self._watch_chest(pic_with_prices) + 150)
        else:
            reserve = max(600, self._watch_chest(pic_with_prices) + 400)
        remaining_gold = max(0, int(picture.get("gold", 0)) - getattr(self, "_tick_spent", 0))
        surplus = remaining_gold - reserve
        if surplus < 100:
            return
        full_lord = int(self._live_fight()["health"].get(army.LORD, LORD_HEALTH))
        lords_hp = picture.get("lords_health") or {}
        threats = picture.get("threats") or {}
        guards = picture.get("guards") or {}
        requests = []
        remaining_surplus = surplus
        for ally in allies:
            if remaining_surplus < 100:
                break
            if tick - self.last_tribute_tick.get(ally, -economy.WEEK_TICKS) < economy.WEEK_TICKS:
                continue
            foes = len(threats.get(ally, ()))
            defenders = int(guards.get(ally, 0))
            wounded = lords_hp.get(ally, full_lord) < full_lord * 0.70
            mind_tribute = mind_tribute_val
            if self.mind_decision is not None and mind_tribute <= 0:
                t_intent = self.mind_decision.team_intent
                if t_intent.action == "send_tribute":
                    mind_tribute = int(t_intent.params.get("tribute_gold", 0) or 0)
            if (foes > 0 and foes > defenders) or wounded or mind_tribute >= 100:
                share_cap = (
                    int(round(remaining_surplus * tribute_share))
                    if self.mind_pack is not None
                    else remaining_surplus
                )
                base_amt = (
                    max(250, mind_tribute) if mind_tribute > 0 else min(250, max(100, share_cap))
                )
                amount = min(max(base_amt, mind_tribute), remaining_surplus)
                if amount < 100:
                    continue
                remaining_surplus -= amount
                requests.append(
                    {
                        "to": ally,
                        "ware": siege.facts.WARE_RT["GOLD"],
                        "amount": amount,
                        "urgency": 3.0 if wounded else 2.0,
                    }
                )
        if not requests:
            return
        try:
            _, sent = self.send_allied_tribute(
                tick,
                picture,
                requests,
                reserves={siege.facts.WARE_RT["GOLD"]: reserve},
            )
        except hands.NoAnswer:
            return
        for dec in sent:
            self.last_tribute_tick[dec.receiver_slot] = tick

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
            look_extra = {}
            if _accepts_kwarg(self.roads.look, "seed"):
                look_extra["seed"] = view.get("seed")
            if _accepts_kwarg(self.roads.look, "map_name"):
                look_extra["map_name"] = view.get("map")
            if _accepts_kwarg(self.roads.look, "load_epoch"):
                look_extra["load_epoch"] = (
                    self.match_cache.load_epoch
                    if self.match_cache is not None
                    else self._load_epoch
                )
            self.roads.look(
                tick,
                self.enforce_fairness_buildings(seen["buildings"]),
                self.foes,
                ask,
                seen.get("flames"),
                gone,
                **look_extra,
            )
            if self.roads.map is not None:
                again_tick = _accepts_kwarg(self.roads.again, "tick")
                for (
                    sides
                ) in self.council.strikes.ground:  # where her slaves fill in a moat at this moment
                    if again_tick:
                        self.roads.again(sides, ask, tick=tick)
                    else:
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
                live_fight = picture.get("fight") or self._live_fight()
                scene_args = (
                    picture["hostile"],
                    picture["hostile_kinds"],
                    lords,
                    [*men, *keeps],
                    self.slot,
                    {self.slot, *picture["allies"]},
                )
                built_scene = None
                if _accepts_kwarg(self.roads.scene, "fight"):
                    try:
                        built_scene = self.roads.scene(*scene_args, fight=live_fight)
                    except TypeError:
                        built_scene = None
                elif (
                    isinstance(self.roads, roads.Roads)
                    and "scene" not in self.roads.__dict__
                    and type(self.roads).scene is roads.Roads.scene
                    and self.roads.map is not None
                    and _accepts_kwarg(roads.cover.Scene.__init__, "fight")
                ):
                    try:
                        self.roads._lay()
                        if self.roads.lines is None:
                            self.roads.lines = roads.cover.Lines(self.roads.map)
                        scene_kw = {"fight": live_fight}
                        if _accepts_kwarg(roads.cover.Scene.__init__, "rules"):
                            scene_kw["rules"] = self.rules
                        built_scene = roads.cover.Scene(self.roads.lines, *scene_args, **scene_kw)
                    except TypeError:
                        built_scene = None
                if built_scene is None:
                    built_scene = self.roads.scene(*scene_args)
                reckoned.append(built_scene)
            return reckoned[0]

        picture["scene"] = scene
        picture["road"] = getattr(self.roads, "lay", self.roads.map)

        def ground(tiles):
            """For each tile the one where a shooter of hers can stand who walks there from her keep, None when he cannot."""
            road, team = self.roads.map, {self.slot, *picture["allies"]}
            on_map = roads.ways.on_map
            stand = [
                road.footing(t, self.home, army.ARAB_ARCHER) if on_map(t) else None for t in tiles
            ]
            start = road.footing(army.beside(self.home), self.home, army.ARAB_ARCHER)
            goals = {t for t in stand if t is not None}
            if hasattr(road, "reachable"):
                found = road.reachable(start, goals, team=team) if goals else set()
                if isinstance(found, dict):
                    return [t if t is not None and found.get(t) else None for t in stand]
                return [t if t is not None and t in found else None for t in stand]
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
        worker = max((v for v in map(self.value, self.active_chains()) if v is not None), default=0)
        prices = {works.NAMES[w]: self.prices.get(w, 0) for w in GROUND_WARES}
        prices["wood"] = self.buying.get(works.WOOD, self.prices.get(works.WOOD, 0))
        trees = layout.hers_to_fell(self.trees, self.home, self.reach)
        worth = ground.Worth(trees, stone, ore, prices, worker, rules=self._eco_rules())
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

    def castle_seen(self, listed, prev_built=None, prev_known=None):
        """Everything she draws from a list of buildings: where hers stand, and which ground is taken. Each look into the
        list renews all of it, the second look of a view too (look_again): with her stockpile alone renewed there she
        ordered onto the ground of what had just come to stand (rehearsals of 26.12.2026). The places the game has named
        are older than the list and forgotten unless nothing changed since stock_up() checked them."""
        listed = self.enforce_fairness_buildings(listed)
        new_built = layout.footprints(listed, self.sizes, me=self.slot, allies=self._allies)
        if prev_built is not None and prev_known and new_built == prev_built:
            self.known_places = prev_known
        else:
            self.known_places = {}
            self._keep_known = False
        self.doors = layout.doors(listed, me=self.slot, allies=self._allies)
        self.built = new_built
        q_type, m_type = self.types[works.QUARRY], self.types[works.IRON_MINE]
        q_side, m_side = self.sizes.get(q_type, 1), self.sizes.get(m_type, 1)
        cols = listed["columns"]
        k_idx, x_idx, y_idx = cols.index("type"), cols.index("x"), cols.index("y")
        q_boxes, m_boxes = [], []
        for row in listed["rows"]:
            rk = row[k_idx]
            if rk == q_type:
                q_boxes.append((row[x_idx], row[y_idx], q_side))
            elif rk == m_type:
                m_boxes.append((row[x_idx], row[y_idx], m_side))
        self._quarry_boxes, self._mine_boxes = q_boxes, m_boxes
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
        # Track recorded woodcutter doors (ex/ey or fallback (1,3)), build ticks, and confirmed demolition
        hut_doors_list = layout.hut_doors(self.huts, recorded=listed)
        self.hut_doors_map = dict(zip(self.huts, hut_doors_list, strict=True))
        cur_doors = set(self.hut_doors_map.values())
        cur_tick = getattr(self, "_tick", 0)
        self.hut_since = {d: self.hut_since.get(d, cur_tick) for d in cur_doors}
        if self._relocating_hut is not None:
            rel_corner, _rel_nr, rel_tick = self._relocating_hut
            if rel_corner not in self.hut_numbers:
                self.huts_gone = getattr(self, "huts_gone", 0) + 1
                self._relocating_hut = None
            elif cur_tick < rel_tick or (cur_tick - rel_tick) >= economy.MONTH_TICKS:
                self._relocating_hut = None
        in_blocks = [self.types[code] for code in IN_BLOCKS]
        self.shop_sites = {at for kind in in_blocks for at in layout.owned(listed, self.slot, kind)}
        self.other_doors = layout.doors(listed, set(in_blocks), me=self.slot, allies=self._allies)
        self.far_doors = (
            layout.doors(
                listed,
                {self.types[growth.HUT], self.pile_type, *in_blocks},
                me=self.slot,
                allies=self._allies,
            )
            or set()
        )
        self.wood_at = layout.fetched_at(listed, self.slot, self.pile_type, works.WOOD)
        if layout.burning(listed, self.slot):
            self.burned = True
        if economy.WELL in self.types:
            self.wells = layout.owned(listed, self.slot, self.types[economy.WELL])
        pit = self.table.get(castle.PIT)
        self.pit_tiles = layout.owned(listed, self.slot, pit["laufzeit"]) if pit else None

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
        if not self.stopped:
            collapsed, info = self._is_woodcutter_collapsed(picture)
            if collapsed and info["needs_wood_buy"]:
                self._recover_woodcutter_collapse(view, picture, allow_sell=False, allow_buy=True)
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
                if self.match_cache is not None:
                    self.match_cache.lists_cache = None
                seen = self.enforce_fairness_seen(self.lists(view["tick"]))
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
        if getattr(self, "_ledger_synced_obs", None):
            self._ledger_synced_obs.pop("wood", None)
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
            told = self._read_situation(view, units, self.standing(view), None)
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

    def _market_settle_ticks(self, direction="sell", issued_tick=0, ware=None):
        """Expiry window (ticks) for pending market sales/purchases before retrying on unchanged stock."""
        if self.order_ticks is not None:
            return max(1, int(self.order_ticks))
        if direction == "buy":
            if ware == works.WOOD:
                # Without an explicit order timeout, wood purchases wait until the end of the current month.
                next_month = ((int(issued_tick) // economy.MONTH_TICKS) + 1) * economy.MONTH_TICKS
                return max(1, next_month - int(issued_tick))
            return None
        return 120

    def _record_pending_market(self, ware, direction, lot_size, baseline_stock, tick):
        """Record a queued market operation to be settled against observed goods deltas on later looks."""
        pending = getattr(self, "market_pending", None)
        if pending is None:
            pending = self.market_pending = {}
        issued = int(tick)
        ttl = self._market_settle_ticks(direction=direction, issued_tick=issued, ware=int(ware))
        entry = {
            "ware": int(ware),
            "direction": str(direction),
            "lot_size": int(lot_size),
            "baseline_stock": int(baseline_stock),
            "issued_tick": issued,
            "expiry_tick": None if ttl is None else (issued + ttl),
        }
        pending[(int(ware), str(direction))] = entry
        if direction == "sell":
            self.sold[int(ware)] = int(baseline_stock)
        return entry

    def _settle_pending_market(self, tick, goods, *, wood_stock=None, expire_buys=True):
        """Settle queued market sales/purchases against observed goods deltas; expire unchanged
        entries cleanly past `expiry_tick` without phantom sales/purchases so the AI retries."""
        pending = getattr(self, "market_pending", None)
        if not pending:
            return
        cur_tick = int(tick)
        expired_log = getattr(self, "_market_expired_ops", None)
        if expired_log is None:
            expired_log = self._market_expired_ops = []
        for key in list(pending.keys()):
            entry = pending.get(key)
            if entry is None:
                continue
            ware = entry["ware"]
            direction = entry["direction"]
            lot_size = entry["lot_size"]
            baseline = entry["baseline_stock"]
            issued = entry["issued_tick"]
            expiry = entry["expiry_tick"]
            if direction == "sell":
                cur_stock = (
                    int(wood_stock)
                    if (ware == works.WOOD and wood_stock is not None)
                    else int(corpus.schema.goods_get(goods, ware, 0))
                )
                if cur_stock < baseline:
                    # Observed stock actually dropped -> sale settled!
                    self.sales[ware] = self.sales.get(ware, 0) + lot_size
                    if ware in works.FOOD:
                        self.sold_food += lot_size
                    pending.pop(key, None)
                    self.sold.pop(ware, None)
                elif cur_tick < issued or (expiry is not None and cur_tick > expiry):
                    # Expired unchanged (or rewound) -> drop without crediting phantom sale, allow retry!
                    pending.pop(key, None)
                    self.sold.pop(ware, None)
                    expired_log.append(dict(entry, settled_tick=cur_tick, status="expired"))
                    if len(expired_log) > 64:
                        del expired_log[:-64]
                elif cur_stock > baseline:
                    # Stock increased (new delivery) before expiry -> unlock without phantom sale
                    pending.pop(key, None)
                    self.sold.pop(ware, None)
            elif direction == "buy":
                cur_stock = (
                    int(self.stock(goods, ware))
                    if ware == works.WOOD
                    else int(corpus.schema.goods_get(goods, ware, 0))
                )
                if cur_stock > baseline:
                    pending.pop(key, None)
                    self.awaited.pop(ware, None)
                    self.missed.pop(ware, None)
                    if ware == works.WOOD and self.bought_at is not None:
                        self.bought_at = None
                elif expire_buys and (
                    cur_tick < issued or (expiry is not None and cur_tick > expiry)
                ):
                    pending.pop(key, None)
                    expired_log.append(dict(entry, settled_tick=cur_tick, status="expired"))
                    if len(expired_log) > 64:
                        del expired_log[:-64]
                    if ware in self.awaited:
                        self.awaited.pop(ware, None)
                    if ware == works.WOOD and self.bought_at is not None:
                        self.bought_at = None
                    if ware not in works.FOOD:
                        self.bought[ware] = max(0, self.bought.get(ware, 0) - lot_size)
                        self.note(
                            "outcome", cur_tick, order_tick=issued, ware=ware, result="not_arrived"
                        )
                        if ware == works.ALE:
                            self.missed[ware] = self.missed.get(ware, 0) + 1
                            if self.missed[ware] >= PURCHASE_TRIES:
                                self.missed[ware] = 0
                                self.shut[ware] = cur_tick // economy.MONTH_TICKS
                                self.say(
                                    "Takt %d: Zum %d. Mal in Folge ist gekauftes Bier nicht in ihrem Lager angekommen. Sie "
                                    "fragt im nächsten Monat wieder danach."
                                    % (cur_tick, PURCHASE_TRIES)
                                )

    def books(self, view, picture):
        """Her books by the game's month, closed at her first view of a new month and before anything else is done
        in it: whether her castle grew, what she sold, the wood she built with, what a worker of each chain brought
        (close_month), and - from a month she saw begin - the ration level for the month that begins. `self.ended`
        holds the month that has just ended for this view (month_ended), None at every other view and for the month
        she came into the match in: the start goods that trickle in then are no harvest.
        Between two views she counts what came into her store: every piece by which her stock of a ware is higher
        than at her view before. A sale and what her people eat make a stock smaller and take nothing from that count."""
        goods = picture["goods"]
        self._settle_pending_market(
            view["tick"],
            goods,
            wood_stock=self.stock(goods, works.WOOD),
            expire_buys=False,
        )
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
        # come in, the food she bought, and the barrels that came beyond the ones she bought - what she has bought
        # and not seen come in yet is not in her store, and belongs to the month in which it comes
        food_in = sum(self.made.get(ware, 0) for ware in works.FOOD)
        came = self.bought_and_come(goods, view["tick"])
        food_bought = sum(came.get(ware, 0) for ware in works.FOOD)
        brewed = self.made.get(works.ALE, 0) - came.get(works.ALE, 0)
        low = picture["food"] if self.food_low is None else min(self.food_low, picture["food"])
        month_low = low  # the least food in her store at her views of the month that ends
        if ended or self.staff is None:
            # the view that closes the month counts for it too (the fifth checker's S9: a store empty at the close
            # still read as "never empty")
            self.food_low = low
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
            self.dry = set()
            # her own ale: a barrel that came beyond the ones she bought was brewed; RECENT months in a row
            # of brewing without one end the try (ale_source) - until 25.12.2026 a brewery that could not
            # run kept her from buying ale for good, and her inns stood dry (the sixth checker's T6)
            if brewed > 0:
                self.ale_seen, self.ale_dry = True, 0
            elif self.own_ale:
                self.ale_dry += 1
            # the wood of an order that is still open leaves her store in the month that begins
            still = self.committed()
            built_this_month = max(0, self.wood_built - still)
            shop_this_month = self.shop_wood(economy.MONTH_TICKS) if self.corners else 0
            wood_used_hist = getattr(self, "wood_used", None)
            if wood_used_hist is None:
                wood_used_hist = self.wood_used = []
            wood_used_hist.append(built_this_month + shop_this_month)
            if len(wood_used_hist) > DELIVERED_RECENT:
                del wood_used_hist[:-DELIVERED_RECENT]
            most = max(self.wood_most or 0, built_this_month)
            self.wood_built, self.wood_most = still, most
            if self.tree_logs and self.hut_since:
                stores = self._forest_stores()
                if stores:
                    self.season_wood_expected += self.forest_season.until(
                        view["tick"],
                        dict(self.tree_logs),
                        stores,
                        dict(self.hut_since),
                        rules=self.rules,
                        fear_level=int(picture.get("fear_level", 0) or 0),
                    )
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
                eaten = economy.eaten_a_month(people, picture["rations"], rules=self.rules)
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
                rules=self.rules,
            )
            # only a level she reckoned from a month of her own names its gold
            self.gold_left = None if made is None else gold
            fill = economy.eaten_a_month(picture["population"], self.rations, rules=self.rules)
            self.food_short = 0 if made is None else max(0, fill - made)
        # Wire `opening_plan()` high-gold `target_rations` & `target_popularity` into live opening
        # ration execution on BOTH Vanilla and Ascension while popularity climbs to target_popularity!
        self._ensure_opening_strategy(picture)
        if (
            getattr(self, "opening_strategy", None) is not None
            and self.growing
            and not getattr(self, "settled", False)
            and picture.get("gold", 0) >= 1500
            and self.count(view, growth.GRANARY)
        ):
            op_rations = int(self.opening_strategy.get("target_rations", economy.NORMAL))
            op_pop = float(
                self.opening_strategy.get("target_popularity", self.rules.top_arrivals_popularity())
            )
            max_open_pop = max(growth.OPENING_PEOPLE, int(self.opening_strategy.get("housing", 42)))
            if (
                op_rations > economy.NORMAL
                and picture["population"] <= max_open_pop
                and picture.get("popularity", 0) < op_pop
            ):
                weeks = economy.MONTH_TICKS // economy.WEEK_TICKS
                week_eat = (
                    economy.eaten_a_month(picture["population"], op_rations, rules=self.rules)
                    / weeks
                )
                has_market = bool(picture["buildings"].get(economy.MARKET_TYPE))
                if picture["food"] >= max(5, week_eat) or (has_market and picture["gold"] >= 1500):
                    self.rations = max(self.rations or economy.NORMAL, op_rations)
                    if self.food_brought is None and picture["food"] < week_eat:
                        self.food_short = max(self.food_short, int(math.ceil(week_eat)))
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
                    hist = self.shop_months.setdefault(ware, [])
                    hist.append((sum(came), reckoned))
                    if len(hist) > DELIVERED_RECENT:
                        del hist[:-DELIVERED_RECENT]
            food = self.food_made(picture, ended, workers)
            for ware in chains:
                # what she bought came into her store too: it is no harvest
                pieces = max(0, self.made.get(ware, 0) - self.bought.get(ware, 0))
                if ware == works.WOOD:
                    pieces = max(pieces, self.wood_made(picture))
                pieces = max(pieces, food.get(ware, 0))
                if not self.staff.get(ware) or ware not in self.prices:
                    continue
                if not pieces and not works.complete(ware, workers, rules=eco_rules):
                    # a workplace of the chain is missing or empty: it cannot bring, and such a month says nothing
                    # about the chain - also after it has brought before (the fifth checker's S3, 25.12.2026: one
                    # good month, and every month without a brewery went into her books and her file of experience
                    # as 0 - "Bier 1 Gold", and she built neither bread nor ale in team probes 32 and 33)
                    continue
                if not pieces and ware not in self.sums:
                    # after RECENT whole months with people in it and nothing brought, those months are her last
                    # months (the third checker's P14: a number she was told - 9.9 for iron - stood for six
                    # staffed mines that brought nothing in 12 months, and she went on building them)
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
                    # the other ware a workshop of this chain makes: her fletchers' crossbows count for their chain
                    more = max(0, self.made.get(other, 0) - self.bought.get(other, 0))
                    income += more * self.prices.get(other, 0)
                    wood += works.wood_in(other, more, rules=eco_rules)
                    pieces += more
                gold = works.worth(1, income, crew, wood * wood_price + iron_used * iron_price)
                sums_hist = self.sums.setdefault(ware, [])
                sums_hist.append(gold)
                sums_cap = max(RECENT, DELIVERED_RECENT)
                if len(sums_hist) > sums_cap:
                    del sums_hist[:-sums_cap]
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
        eco_rules = self._eco_rules()
        chains = self.active_chains()
        kinds = [
            w
            for w in works.FOOD
            if w in chains
            and (self.staff or {}).get(w)
            and works.complete(w, workers, rules=eco_rules)
        ]
        if not ended or not kinds or not self.food_low:
            return {}
        people = picture["population"] - ended["people"] / 2  # the mean of that month
        eaten = economy.eaten_a_month(people, picture["rations"], percent=100, rules=self.rules)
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

    def _wall_tiles_from_roads(self, low, high):
        """Wall tiles inside [low..high] read from the already-loaded roads.map, or None if unavailable."""
        m = self.roads.lay()
        if m is None or not hasattr(m, "logic"):
            return None
        cell, on_map, wall_bit, logic = (
            roads.ways.cell,
            roads.ways.on_map,
            roads.ways.WALL,
            m.logic,
        )
        return {
            (x, y)
            for y in range(low[1], high[1] + 1)
            for x in range(low[0], high[0] + 1)
            if on_map((x, y)) and (logic[cell((x, y))] & wall_bit)
        }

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
        if self.stopped:
            return
        castle_cfg = getattr(self.mind_pack, "castle", None) if self.mind_pack is not None else None
        castle_action = (
            self.mind_decision.castle_intent.action
            if self.mind_decision is not None and self.mind_decision.castle_intent is not None
            else None
        )
        if (
            castle_cfg is not None
            and float(castle_cfg.granary_ring_priority) <= 0.05
            and castle_action != "build_granary_ring"
        ):
            self.keep.pop(works.STONE, None)
            return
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
                self.ring_open = None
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
        # When every remaining open side failed and is deferred in ring_waits for this month
        # (and no drag is currently in flight), skip the synchronous wegkarte query completely!
        if not whole and not self.ring_asked and self.ring_open is not None:
            if not any(self.ring_waits.get(side) != month for side in self.ring_open):
                self.keep[works.STONE] = side_stone * len(self.ring_open)
                return
        low, high = (granary[0] - 1, granary[1] - 1), (granary[0] + size, granary[1] + size)
        ring = castle.sides(granary, size)
        walls = None
        if not whole and not self.ring_asked and self.ring_open is None:
            walls = self._wall_tiles_from_roads(low, high)
        if walls is None:
            walls = self.hands.walls(self.read_file, low, high)
        still_open = castle.open_sides(granary, size, walls)
        self.ring_looked = month
        self.ring_open = still_open
        if whole:
            if not still_open:
                self.ring_open = None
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
            self.ring_open = None
            self.keep.pop(works.STONE, None)
            self.pits(tick, picture, granary, size, built)

    def threat(self, picture):
        """What her castle has to fear, in gold (mason.Threat), using live balance prices & combat stats."""
        live_fight = self._live_fight()
        live_prices = self._live_unit_prices()
        pic_live = dict(picture, coming=self.coming, fight=live_fight, rules=self.rules)
        short, _enemy, _his = self._watch_need(pic_live)
        _who, assassins = army.guard.can_come(picture)
        enemies = [enemy for enemy in picture["enemies"] if enemy in picture["keeps"]]
        aims = self.council.strikes.aims
        # what raids have cost her of late goes on like that; her ring does not go around her huts and quarries (ring_sites)
        outside, lately = (
            {self.types[growth.HUT], self.types[works.QUARRY]},
            picture["tick"] - RAIDS_COUNT,
        )
        cost = {True: 0.0, False: 0.0}
        for tick, kind, burned in self.raided:
            if tick > lately and kind not in outside:
                cost[burned] += raid.WORTH[kind] / RAIDS_COUNT
        sw_price = self._unit_gold_price(army.ARAB_SWORDSMAN)
        if sw_price is None:
            sw_price = army.PRICE[army.ARAB_SWORDSMAN]
        assn_price = self._unit_gold_price(army.ASSASSIN)
        if assn_price is None:
            assn_price = army.PRICE[army.ASSASSIN]
        lord_stake = army.spared_by_ring(
            pic_live,
            mason.HOLDS["wall"],
            mason.HOLDS["moat"],
            fight=live_fight,
            rules=self.rules,
            prices=live_prices,
        )
        return mason.Threat(
            walkers=short * sw_price,
            climbers=assassins * assn_price + self.price_of_men("lord_guard"),
            lasts=mason.lasts([*aims.looked_at, *aims.under_way], enemies),
            income=picture["means"]["income"],
            burnt=cost[True],
            torn=cost[False],
            lord=lord_stake,
        )

    def moat(self):
        """What her slaves find to dig (army.Moat), None when there is nothing: at her granary first, then at her ring."""
        water, work = self.water, self.ring_work
        if water is not None and water.men and self.roads.map is not None:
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
            self.raid_size,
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
        castle_cfg = getattr(self.mind_pack, "castle", None) if self.mind_pack is not None else None
        castle_action = (
            self.mind_decision.castle_intent.action
            if self.mind_decision is not None and self.mind_decision.castle_intent is not None
            else None
        )
        if (
            castle_cfg is not None
            and float(castle_cfg.moat_roi_multiplier) <= 0.25
            and castle_action != "dig_moat"
        ):
            return
        if self.roads.map is None or self.ring_asked:
            return
        water = self.water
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

    def _ring_bootstrap_ready(self, picture):
        """True once >= 2 food producers AND a Mercenary Post stand (Ascension 0k bootstrap gate)."""
        b_map = picture.get("buildings") or {}
        food_producers = sum(
            int(b_map.get(self.types[c], 0))
            for c in (
                growth.APPLE_FARM,
                works.DAIRY_FARM,
                works.HUNTER,
                works.WHEAT_FARM,
                works.BAKERY,
            )
            if c in self.types
        )
        has_post = bool(b_map.get(army.POST_TYPE))
        return food_producers >= 2 and has_post

    def _small_ring_policy(self, picture, castle_action=None):
        """Return `(plan_small, allow_dig)` for early small keep+lord+campfire ring (`mason.planned_close`).

        Purely pack field-driven (ZERO hardcoded pack IDs — renaming any pack produces 100%
        identical behavior):
        - Ally-first support (`ally_defense_priority >= 1.2`): defer while ally is attacked, else
          granary/small ring once bootstrap/settled.
        - Fortification/turtle (`tower_investment_bias >= 1.0`, `moat_roi_multiplier >= 1.0`,
          `granary_ring_priority >= 0.8`, or `mil.turtle_then_strike`): ring first.
        - Economy-first (`eco.growth_first`): reserve ground early, dig only once bootstrap ready.
        - Raid/strike-first (`mil.raid_race`): raiders/strikes first, small ring only on seen threat.
        - Packless Vanilla (`mind_pack is None` and `castle_action != "build_front_wall"`): `(False, True)`.
        """
        pack = getattr(self, "mind_pack", None)
        if pack is None and castle_action != "build_front_wall":
            return False, True
        bootstrap_ok = self._ring_bootstrap_ready(picture)
        seen_threat = bool(
            (picture.get("threats") or {}).get(self.slot)
            or any((picture.get("approaching") or {}).values())
            or picture.get("hostile")
            or any((picture.get("defence_kinds") or {}).values())
            or any((picture.get("field_kinds") or {}).values())
        )
        if castle_action == "build_front_wall":
            return True, (bootstrap_ok or self.settled)
        if pack is None:
            return False, True

        portfolio = getattr(pack, "portfolio", None)
        castle_cfg = getattr(pack, "castle", None)
        team_cfg = getattr(pack, "team", None)
        primary_strat = str(getattr(portfolio, "primary_strategy", "") or "")
        tower_bias = (
            float(getattr(castle_cfg, "tower_investment_bias", 0.5))
            if castle_cfg is not None
            else 0.5
        )
        moat_mult = (
            float(getattr(castle_cfg, "moat_roi_multiplier", 0.5))
            if castle_cfg is not None
            else 0.5
        )
        ring_prio = (
            float(getattr(castle_cfg, "granary_ring_priority", 0.5))
            if castle_cfg is not None
            else 0.5
        )
        ally_prio = (
            float(getattr(team_cfg, "ally_defense_priority", 0.5)) if team_cfg is not None else 0.5
        )

        if ally_prio >= 1.2:
            allies = picture.get("allies") or ()
            threats = picture.get("threats") or {}
            ally_attacked = any(bool(threats.get(a)) for a in allies)
            if ally_attacked:
                return False, False
            if ring_prio >= 0.8 or primary_strat == "mil.turtle_then_strike":
                return (self.settled or bootstrap_ok), bootstrap_ok

        if (
            tower_bias >= 1.0
            or moat_mult >= 1.0
            or ring_prio >= 0.8
            or primary_strat == "mil.turtle_then_strike"
        ):
            return True, (bootstrap_ok or self.settled)

        if primary_strat == "eco.growth_first":
            return True, bootstrap_ok

        if primary_strat == "mil.raid_race":
            # Start planning the small protective ring early before an enemy enters the
            # 15-tile moat-lock radius (`mason.NEAR`), while keeping opening raiders/strikes first!
            early_ring_due = (
                seen_threat
                or castle_action in ("build_granary_ring", "dig_moat", "enclose_castle")
                or (
                    (bootstrap_ok or self.settled)
                    and (
                        int(picture.get("tick", 0) or 0) >= 2400
                        or len(picture.get("enemies") or ()) >= 2
                        or bool(picture.get("posts"))
                    )
                )
            )
            return early_ring_due, (early_ring_due and (bootstrap_ok or self.settled))

        return seen_threat, (seen_threat and (bootstrap_ok or self.settled))

    def rampart(self, view, picture, seen):
        """The ring around her castle: a low wall, a moat behind it and a gate with a drawbridge (ai/brain/ring.py, mason.py). At
        most every mason.EVERY ticks she reckons what of it is worth it now, and orders that: the walls and the gate her stone
        pays for, and the strokes that mark where her slaves are to dig (army.py, _dig). She keeps the stone for it, and buys what
        is missing when that is worth it, too. Supports early small keep ring (`mason.planned_close`, `small=True`) per
        personality & Ascension 0k bootstrap gate while preserving classic settled full-ring planning when packless."""
        tick, builder = view["tick"], self.mason
        castle_cfg = getattr(self.mind_pack, "castle", None) if self.mind_pack is not None else None
        directives = self._mind_directives()
        castle_intent = (
            self.mind_decision.castle_intent
            if self.mind_decision is not None and self.mind_decision.castle_intent is not None
            else None
        )
        castle_action = castle_intent.action if castle_intent is not None else None
        enclose_allowed = bool(
            directives.get(
                "enclose_allowed",
                castle_intent.params.get("enclose_allowed", True)
                if castle_intent is not None
                else True,
            )
        )
        norm_castle_phase = directives.get("normalized_castle_phase")
        phase_advance_wanted = directives.get("phase_advance_wanted")
        builder_small = bool(getattr(builder, "small", False))
        want_small, allow_small_dig = self._small_ring_policy(picture, castle_action=castle_action)
        can_plan_early = want_small and not builder.begun and not builder.ring
        idle = (
            self.stopped
            or (not self.settled and not can_plan_early and not builder_small)
            or builder.none
            or builder.planning()
        )
        if idle or picture["blind"] or not seen or not self.prices or self.roads.map is None:
            return
        if castle_action == "hold_fortifications" and not builder.begun:
            return
        busy = self.ring_work and self.ring_work.men or builder.asked and not builder.ring
        every = mason.EVERY if busy or self.ring_work and self.ring_work.lay else mason.MONTH
        if self.ring_tick is not None and 0 <= tick - self.ring_tick < every:
            return
        self.ring_tick, self.ring_work = tick, None
        threat, sells = self.threat(picture), self.ring_prices(self.prices)
        gate_stone, bridge_wood = mason.ring.building_costs_for_rules(self.rules)
        fresh = builder.ring is None
        if not builder.ready():
            if builder.none:
                self.no_ring(tick)
                return
            target_phase = directives.get("target_phase") or (
                getattr(castle_cfg, "target_phase", None) if castle_cfg is not None else None
            )
            use_small = want_small and (
                castle_action == "build_front_wall"
                or not self.settled
                or not enclose_allowed
                or target_phase == "PROTECT_VITALS"
                or (norm_castle_phase == "PROTECT_VITALS" and phase_advance_wanted is False)
            )
            if (
                not builder.begun
                and not use_small
                and (
                    not enclose_allowed
                    or (target_phase == "PROTECT_VITALS" and castle_action != "enclose_castle")
                )
            ):
                return
            gate = gate_stone * sells[mason.STONE] + bridge_wood * sells[mason.WOOD]
            # a ring without a gate there is not: when not even that is worth it, nothing is planned.
            # Note: `build_front_wall` with `enclose_allowed=False` plans the small keep ring ONLY
            # when there is actual threat worth protecting against (`mason.saves(threat) > gate`).
            plan_allowed_by_intent = (
                builder.begun
                or castle_action == "enclose_castle"
                or (
                    use_small
                    and (
                        not self.settled
                        or castle_action != "build_front_wall"
                        or mason.saves(threat) > gate
                    )
                )
                or (castle_action == "dig_moat" and enclose_allowed)
                or (bool(phase_advance_wanted) and enclose_allowed)
                or mason.saves(threat) > gate
            )
            if plan_allowed_by_intent:
                if _accepts_kwarg(self.plan_ring, "small"):
                    self.plan_ring(picture, seen, small=use_small)
                else:
                    self.plan_ring(picture, seen)
            return
        if not fresh and builder.outgrown(self.ring_sites(seen)):
            if _accepts_kwarg(self.plan_ring, "small"):
                self.plan_ring(picture, seen, small=builder_small)
            else:
                self.plan_ring(picture, seen)
            return
        m = self.ring_ground(tick)
        if m is None:
            return
        self.ring_stands(tick, builder.shut, builder.holds, builder.look(tick, m))
        stone = max(0, picture["stone"] - self.keep.get(works.STONE, 0))
        has = {mason.STONE: stone, mason.WOOD: picture["wood"]}
        # Never assign pending raiders or garrisoned defenders as free moat diggers!
        garrisoned_ids = frozenset(
            nr for g_order in (self.garrison_orders or ()) for nr in g_order.unit_ids
        ) | frozenset(self._garrison_targets.keys())
        free_diggers = [nr for nr in self.council.diggers if nr not in garrisoned_ids]
        waiting_raiders = self.council.raids.waits(self.council.without_diggers(picture))
        pending_raid_reserve = max(self.raid_size, len(getattr(self.council.strikes, "spades", ())))
        crew = len(free_diggers) + max(0, waiting_raiders - pending_raid_reserve)
        over = int(picture["means"]["idle"]) - army.SPARE
        more = over + COMERS if over >= 0 else 0
        slave_price = self._unit_gold_price(army.SLAVE)
        if slave_price is None:
            slave_price = army.PRICE[army.SLAVE]
        work = builder.choose(
            m,
            threat,
            has,
            sells,
            self.ring_prices(self.buying or {}),
            crew,
            more,
            slave_price,
        )
        moat_mult = float(castle_cfg.moat_roi_multiplier) if castle_cfg is not None else 1.0
        if (
            (moat_mult <= 0.25 and castle_action != "dig_moat")
            or (builder_small and not allow_small_dig)
        ) and work.men:
            work = work._replace(men=0)
        if builder_small and not allow_small_dig and not self.settled and not builder.begun:
            # Ground reserved early (mason.takes() active), wait for bootstrap before building/digging
            self.ring_work = work._replace(lay=[], men=0)
            return
        self.ring_work = work
        if work.lay or work.men:
            self.lay_ring(tick, picture, m, work, has, threat)

    def _bastion_stone_costs(self):
        """Live balance-agnostic stone costs for Small Stone Gatehouse (46) + Square Tower (77)."""
        gate_cost = self.rules.building_cost(fortress.facts.GATEHOUSE_SMALL_TYPE)
        tower_cost = self.rules.building_cost(fortress.facts.TOWER_SQUARE_TYPE)
        gate_stone = int(gate_cost[1]) if gate_cost and gate_cost[1] > 0 else 10
        tower_stone = int(tower_cost[1]) if tower_cost and tower_cost[1] > 0 else 35
        return gate_stone, tower_stone

    def _bastion_tower_target(self, picture):
        """Target number of high attached bastion towers (1..3) by doctrine, threat, and surplus."""
        directives = self._mind_directives()
        castle_intent = (
            self.mind_decision.castle_intent.action
            if self.mind_decision is not None and self.mind_decision.castle_intent is not None
            else None
        )
        tower_bias = (
            float(self.mind_pack.castle.tower_investment_bias)
            if self.mind_pack is not None and getattr(self.mind_pack, "castle", None) is not None
            else 0.8
        )
        primary_strat = (
            str(
                directives.get("active_strategy")
                or getattr(getattr(self.mind_pack, "portfolio", None), "primary_strategy", "")
                or ""
            )
            if self.mind_pack is not None or directives
            else ""
        )
        if castle_intent == "hold_fortifications" or (
            tower_bias < 0.25 and castle_intent != "build_and_man_tower"
        ):
            return 0
        gate_stone, tower_stone = self._bastion_stone_costs()
        stone_now = int(picture.get("stone", 0) or 0)
        gold_now = int(picture.get("gold", 0) or 0)
        n_enemies = len(picture.get("enemies") or ())
        threatened = bool(
            (picture.get("threats") or {}).get(self.slot)
            or any((picture.get("approaching") or {}).values())
            or n_enemies >= 2
        )
        surplus = (
            stone_now >= tower_stone
            or (len(self.quarries) >= 1 and gold_now >= 400)
            or gold_now >= 1200
        )
        is_turtle = primary_strat == "mil.turtle_then_strike" or tower_bias >= 1.15
        target = 1
        if is_turtle and (surplus or threatened):
            target = 2
            if (
                stone_now >= 2 * tower_stone
                or gold_now >= 2500
                or (n_enemies >= 2 and surplus)
                or (
                    tower_bias >= 1.5 and stone_now >= gate_stone + tower_stone and gold_now >= 1200
                )
            ):
                target = 3
        elif (
            (threatened or castle_intent == "build_and_man_tower")
            and tower_bias >= 0.8
            and (stone_now >= 2 * tower_stone or gold_now >= 2000)
        ):
            target = 2
        return target

    def _wants_bastion(self, picture, *, require_settled=True):
        """True when this seat should invest stone in Gatehouse(s) + attached Height-192 Square Towers.

        Allows rich/threatened castles and turtle doctrines (`siege_fortress`) to scale to 2-3
        high attached towers (unlocking multiple tower ballistae) instead of capping at 1!
        """
        if (
            self.stopped
            or picture.get("blind")
            or (require_settled and not self.settled)
            or not picture.get("enemies")
            or picture.get("home") is None
        ):
            return False
        fort_towers = picture.get("fortress_towers") or ()
        high_types = (fortress.facts.TOWER_SQUARE_TYPE, fortress.facts.TOWER_ROUND_TYPE)
        attached_high = sum(
            1 for t in fort_towers if t.get("attached") is True and t.get("type") in high_types
        )
        target_towers = self._bastion_tower_target(picture)
        if target_towers <= 0 or attached_high >= target_towers:
            return False
        if attached_high >= 1:
            return True
        castle_intent = (
            self.mind_decision.castle_intent.action
            if self.mind_decision is not None and self.mind_decision.castle_intent is not None
            else None
        )
        tower_bias = (
            float(self.mind_pack.castle.tower_investment_bias)
            if self.mind_pack is not None and getattr(self.mind_pack, "castle", None) is not None
            else 0.8
        )
        if castle_intent == "hold_fortifications":
            return False
        if castle_intent == "build_and_man_tower" or tower_bias >= 1.0:
            return True
        if tower_bias < 0.25:
            return False
        if len(picture["enemies"]) >= 2:
            return True
        gate_stone, tower_stone = self._bastion_stone_costs()
        return picture.get("tick", 0) >= 4800 and (
            len(self.quarries) >= 1 or picture.get("stone", 0) >= gate_stone + tower_stone
        )

    def _bastion_can_place(self, road_map, corner, size, blocked_tiles, enemy_keeps):
        """Pure in-memory OpenSHC terrain & obstacle check for a bastion building (`NO_HOUSE`, `UNEVEN`)."""
        gx, gy = corner
        refused = mason.ring.NO_HOUSE | mason.ring.ways.TREE | mason.ring.STONE | mason.ring.IRON
        heights = []
        logic = road_map.logic
        number = road_map.number
        height = road_map.height
        cell_fn = roads.ways.cell
        for dy in range(size):
            for dx in range(size):
                tile = (gx + dx, gy + dy)
                if not fortress.on_map(tile) or tile in blocked_tiles:
                    return False
                c = cell_fn(tile)
                if number[c] or (logic[c] & refused):
                    return False
                heights.append(height[c])
        if max(heights) - min(heights) > mason.ring.UNEVEN:
            return False
        center = (gx + size // 2, gy + size // 2)
        if any(fortress.chessboard(center, ek) <= mason.ring.OPPONENT + size for ek in enemy_keeps):
            return False
        return True

    def bastion(self, view, picture):
        """Place a Compact Citadel Bastion (`BT_GATEHOUSESMALL` + orthogonally-attached Height-192
        `BT_TOWER4`) facing the nearest enemy keep, honoring live stone costs and Mind tower bias.

        Once placed, `_extract_fortifications()` + `Player.lead()` automatically garrison the
        Gatehouse with stand-ground guards and the attached Square Tower with elevated Crossbowmen/Archers!
        """
        if self.stopped:
            return
        tick = view["tick"]
        if not self._wants_bastion(picture) or self.hands is None or self.roads.map is None:
            return
        fort_gates = picture.get("fortress_gates") or ()
        fort_towers = picture.get("fortress_towers") or ()
        # Resolve any in-flight bastion placement order first
        if self._bastion_asked is not None:
            asked_kind, asked_corner, asked_tick = self._bastion_asked
            arrived = (
                any(tuple(g["tile"]) == asked_corner for g in fort_gates)
                if asked_kind == "gatehouse"
                else any(tuple(t["tile"]) == asked_corner for t in fort_towers)
            )
            if arrived:
                self._bastion_asked = None
                self._bastion_tick = None
            elif self.order_ticks is None or tick - asked_tick <= self.order_ticks:
                return
            else:
                self._bastion_bad.add(asked_corner)
                self._bastion_asked = None
        if self._bastion_tick is not None and 0 <= tick - self._bastion_tick < mason.EVERY:
            return
        gate_stone, tower_stone = self._bastion_stone_costs()
        # Reserve Barracks stone first so bastion never delays BT_BARRACKS!
        min_needed = tower_stone if fort_gates else gate_stone
        barracks_reserve = 0
        if not picture["buildings"].get(siege.facts.BARRACKS_TYPE):
            barracks_cost = self.rules.building_cost(siege.facts.BARRACKS_TYPE)
            barracks_reserve = (
                int(barracks_cost[1]) if barracks_cost and barracks_cost[1] > 0 else 15
            )
        total_needed = barracks_reserve + min_needed
        if picture["stone"] < total_needed:
            # High-fortification personalities (high `tower_investment_bias`) with ample gold buy
            # the missing stone lots at the Market via `self.ledger` respecting defense chest.
            tower_bias = (
                float(self.mind_pack.castle.tower_investment_bias)
                if self.mind_pack is not None
                and getattr(self.mind_pack, "castle", None) is not None
                else 0.8
            )
            stone_price = (self.buying or {}).get(works.STONE)
            market = picture["buildings"].get(economy.MARKET_TYPE)
            if (
                tower_bias >= 1.0
                and stone_price
                and market
                and works.STONE not in self.awaited
                and self.shut.get(works.STONE) != tick // economy.MONTH_TICKS
            ):
                snap = self._refresh_resource_ledger(picture, tick, men=False, chest=True)
                spare = snap.available["gold"]
                lacks = total_needed - picture["stone"]
                lots = (
                    min(
                        math.ceil(lacks / economy.LOT),
                        int((spare - 400) // (stone_price * economy.LOT)),
                    )
                    if spare >= 800
                    else 0
                )
                room = layout.room(self.slots, works.STONE, STONE_IN_A_PART)
                if room is not None:
                    lots = min(lots, room // economy.LOT)
                if lots > 0:
                    tok = self.ledger.reserve(
                        "fortification",
                        gold=float(lots * economy.LOT * stone_price),
                        allow_below_defense_chest=False,
                        label="bastion_stone",
                    )
                    if tok is None:
                        return
                    because = {
                        "stock": picture["stone"],
                        "gold": picture["gold"],
                        "short": math.ceil(lacks),
                    }
                    buy_order = {
                        "verb": "buy",
                        "ware": works.STONE,
                        "because": because,
                        "purpose": "castle",
                    }
                    try:
                        bought = self.hands.buy(works.STONE, lots)
                    except hands.NotStamped:
                        self.ledger.release(tok)
                        self.halt(tick, "Ein Kauf am Markt für ihre Bastion")
                        self.note("order", tick, answer="not_stamped", number=0, **buy_order)
                        return
                    except hands.NoAnswer:
                        self.ledger.release(tok)
                        return
                    pieces = bought * economy.LOT
                    self.note(
                        "order",
                        tick,
                        answer="queued" if bought else "refused",
                        number=pieces,
                        **buy_order,
                    )
                    if bought:
                        spent_buy = pieces * stone_price
                        self.ledger.commit(
                            tok,
                            actual_gold=float(spent_buy),
                            balance_already_deducted=True,
                        )
                        self._sync_ledger_observed_deduction(gold=spent_buy)
                        self.pays(tick, spent_buy, deducted=True, purpose="fortification")
                        obs_goods_b = picture.get("_observed_goods") or picture.get("goods") or {}
                        base_st_b = obs_goods_b.get(works.STONE, 0)
                        self.awaited[works.STONE] = (base_st_b, tick, pieces)
                        self._record_pending_market(works.STONE, "buy", pieces, base_st_b, tick)
                        self.bought[works.STONE] = self.bought.get(works.STONE, 0) + pieces
                        self._deduct_materials(picture, gold=spent_buy)
                        self.say(
                            "Takt %d: kauft %d Stein am Markt (%g Gold das Stück) für ihre Bastion."
                            % (tick, pieces, stone_price)
                        )
                    else:
                        self.ledger.release(tok)
                        self.shut[works.STONE] = tick // economy.MONTH_TICKS
            return
        self._bastion_tick = tick
        home = tuple(picture["home"])
        keeps = picture.get("keeps") or {}
        enemy_keeps = [tuple(keeps[e]) for e in picture.get("enemies", ()) if e in keeps]
        threat_origin = (
            min(enemy_keeps, key=lambda t: army.distance(home, t)) if enemy_keeps else home
        )
        # Keep the keep yard (7x7 + 2-tile doorway margin) and all currently built/reserved tiles clear
        blocked_tiles = set()
        for dx in range(-2, 9):
            for dy in range(-2, 9):
                blocked_tiles.add((home[0] + dx, home[1] + dy))
        for bx, by, bside in self.built or ():
            for dx in range(bside):
                for dy in range(bside):
                    blocked_tiles.add((bx + dx, by + dy))
        wall_tiles = set(picture.get("fortress_walls") or ())
        road_map = self.roads.map
        stair_anchors = set()
        crenellated = set()
        if wall_tiles:
            logic = road_map.logic
            merlon_bit = roads.ways.MERLON
            stairs_bit = roads.ways.STAIRS
            cell_fn = roads.ways.cell
            for wt in wall_tiles:
                if logic[cell_fn(wt)] & merlon_bit:
                    crenellated.add(wt)
                for nb in fortress.orthogonal_neighbors(wt):
                    if fortress.on_map(nb) and (logic[cell_fn(nb)] & stairs_bit):
                        stair_anchors.add(wt)
        tower_target = max(1, self._bastion_tower_target(picture))
        step = fortress.plan_bastion_site(
            home=home,
            threat_origin=threat_origin,
            existing_gates=fort_gates,
            existing_towers=fort_towers,
            wall_tiles=wall_tiles,
            stair_anchors=stair_anchors,
            crenellated=crenellated,
            blocked=blocked_tiles,
            bad_corners=self._bastion_bad,
            can_place=lambda corner, size: self._bastion_can_place(
                road_map, corner, size, blocked_tiles, enemy_keeps
            ),
            max_towers=tower_target,
        )
        if step is None:
            return
        needed_stone = tower_stone if step.kind == "tower" else gate_stone
        self._refresh_resource_ledger(picture, tick, men=False, chest=True)
        tok = self.ledger.reserve(
            "fortification",
            stone=float(needed_stone),
            allow_below_defense_chest=False,
            label=f"bastion:{step.kind}",
        )
        if tok is None:
            return
        spec = {"mapper": step.mapper, "b": step.size, "richtung": step.variation}
        wanted_code = "BT_SMALL_GATEHOUSE" if step.kind == "gatehouse" else "BT_SQUARE_TOWER"
        decision = {
            "wanted": wanted_code,
            "purpose": "castle",
            "around": list(home),
            "place": list(step.corner),
            "because": {"stone": picture["stone"], "short": needed_stone},
        }
        try:
            taken = self.hands.build(spec, step.corner)
        except hands.NotStamped:
            self.ledger.release(tok)
            self.halt(tick, "Der Befehl für ihre Bastion")
            self.note("decision", tick, answer="not_stamped", **decision)
            return
        except hands.NoAnswer:
            self.ledger.release(tok)
            self.note("decision", tick, answer="no_answer", **decision)
            return
        self.note("decision", tick, answer="queued" if taken else "refused", **decision)
        if taken:
            self.ledger.commit(tok, actual_stone=float(needed_stone), balance_already_deducted=True)
            self._bastion_asked = (step.kind, step.corner, self.given(tick))
            self._deduct_materials(picture, stone=needed_stone)
            self._sync_ledger_observed_deduction(stone=needed_stone)
            if step.kind == "gatehouse":
                self.say(
                    "Takt %d: baut ein kleines Torhaus bei (%d,%d) (%d Stein) als Aufgang für ihren "
                    "eckigen Turm bei (%d,%d)."
                    % (
                        tick,
                        step.corner[0],
                        step.corner[1],
                        needed_stone,
                        step.paired_tower_corner[0] if step.paired_tower_corner else step.corner[0],
                        step.paired_tower_corner[1] if step.paired_tower_corner else step.corner[1],
                    )
                )
            else:
                self.say(
                    "Takt %d: baut einen eckigen Turm (Höhe 192, angeschlossen an %s) bei (%d,%d) "
                    "(%d Stein). Zweck: erhöhte Schussposition mit dreifachem Höhenvorteil."
                    % (
                        tick,
                        "Torhaus" if step.support_kind == "gatehouse" else "Mauer",
                        step.corner[0],
                        step.corner[1],
                        needed_stone,
                    )
                )
        else:
            self.ledger.release(tok)
            self._bastion_bad.add(step.corner)

    def _siege_building_cost(self, building_type):
        """Balance-agnostic resource dict `{wood, stone, iron, pitch, gold}` for a siege building/engine."""
        code = corpus.schema.BUILDING_CODE_BY_ID.get(building_type)
        if code and code in self.price:
            return dict(self.price[code])
        cached = self._siege_costs_cache.get(building_type)
        if cached is not None:
            return dict(cached)
        cache = self.match_cache
        if cache is not None and building_type in cache.costs:
            self._siege_costs_cache[building_type] = dict(cache.costs[building_type])
            return dict(cache.costs[building_type])
        if self.hands is not None and hasattr(self.hands, "costs"):
            try:
                fetched = self.hands.costs([building_type])
            except (hands.NoAnswer, AttributeError, TypeError):
                fetched = {}
            if isinstance(fetched, dict) and building_type in fetched and fetched[building_type]:
                cost_d = dict(fetched[building_type])
                self._siege_costs_cache[building_type] = cost_d
                if cache is not None:
                    cache.costs[building_type] = dict(cost_d)
                return dict(cost_d)
        if building_type in self.rules.building_costs:
            raw = self.rules.building_cost(building_type)
            cost_d = {
                "wood": int(raw[0]),
                "stone": int(raw[1]),
                "iron": int(raw[2]),
                "pitch": int(raw[3]),
                "gold": int(raw[4]),
            }
            self._siege_costs_cache[building_type] = cost_d
            return dict(cost_d)
        fallback_gold = {
            siege.facts.ENGINEERS_GUILD_TYPE: 100,
            corpus.schema.BT_CATAPULT: 150,
            siege.facts.BALLISTA_BUILDING_TYPE: 50,
            siege.facts.MANGONEL_BUILDING_TYPE: 50,
        }.get(building_type, 100)
        fallback_wood = 10 if building_type == siege.facts.ENGINEERS_GUILD_TYPE else 0
        return {"wood": fallback_wood, "stone": 0, "iron": 0, "pitch": 0, "gold": fallback_gold}

    def _siege_affinity(self):
        """Pack `siege_breach` affinity weight (0.0 when no Mind pack is bound)."""
        if self.mind_pack is None:
            return 0.0
        mil_spec = getattr(self.mind_pack, "military", None)
        ra = getattr(mil_spec, "role_affinity", None)
        if ra is None or not hasattr(ra, "as_mapping"):
            return 0.0
        return float(ra.as_mapping().get("siege_breach", 0.0))

    def _wants_siege_production(self, picture, mind_bundle):
        """True when this seat should build Engineers' Guild, Engineers, Tower Ballistae, and Field Catapults."""
        if getattr(self, "mind_pack", None) is not None and mind_bundle is None:
            return False
        if (
            self.stopped
            or self.hands is None
            or picture.get("home") is None
            or not picture.get("enemies")
        ):
            return False
        buildings = picture.get("buildings") or {}
        if not buildings.get(army.POST_TYPE):
            return False
        if mind_bundle is not None:
            mil = getattr(mind_bundle, "military_intent", None)
            if mil is not None and mil.action in ("defend_home", "emergency_home_defense"):
                return False
            primary_role = str(
                (mil.params if mil is not None else {}).get("primary_role", "") or ""
            )
        else:
            primary_role = ""
        if self._siege_affinity() >= 0.45 or primary_role == "siege_breach":
            return True
        if buildings.get(siege.facts.ENGINEERS_GUILD_TYPE, 0) >= 1:
            return True
        units = picture.get("units") or {}
        if int(units.get(siege.facts.ENGINEER, 0)) >= 2 and (
            any(
                int(buildings.get(bt, 0)) >= 1
                for bt in (
                    corpus.schema.BT_CATAPULT,
                    corpus.schema.BT_TREBUCHET,
                    corpus.schema.BT_BATTERINGRAM,
                )
            )
            or any(
                int(units.get(ut, 0)) >= 1
                for ut in (
                    siege.facts.BALLISTA,
                    siege.facts.MANGONEL,
                    siege.facts.CATAPULT,
                    siege.facts.TREBUCHET,
                    siege.facts.BATTERING_RAM,
                )
            )
            or bool(picture.get("unmanned_field_siege"))
        ):
            return True
        fort_towers = picture.get("fortress_towers") or ()
        mountable = (siege.facts.TOWER_SQUARE_TYPE, siege.facts.TOWER_ROUND_TYPE)
        if (
            any(
                t.get("attached") is True
                and t.get("type") in mountable
                and int(t.get("engine_type", 0)) == 0
                for t in fort_towers
            )
            and int(picture.get("gold", 0)) >= 300
        ):
            return True
        enemy_forts = picture.get("enemy_fortifications") or {}
        if (
            any(self._fortification_score(v) >= 6.0 for v in enemy_forts.values())
            and int(picture.get("gold", 0)) >= 500
            and int(picture.get("wood", 0)) >= 20
        ):
            return True
        breach_req = (
            self.council.siege_breach_request(picture)
            if hasattr(getattr(self, "council", None), "siege_breach_request")
            else None
        )
        if breach_req and breach_req.get("needed"):
            return True
        enemy_walls = picture.get("enemy_walls") or {}
        has_enemy_walls = any(
            (len(v) if isinstance(v, (list, tuple, set)) else int(v or 0)) > 0
            for v in enemy_walls.values()
        )
        if (
            has_enemy_walls
            and int(picture.get("gold", 0)) >= 400
            and int(picture.get("wood", 0)) >= 20
        ):
            return True
        return False

    def _tower_has_mounted_engine(self, tower, seen, picture=None):
        """True when `tower` already reports a mounted engine or has an own Ballista/Mangonel nearby."""
        if int(tower.get("engine_type", 0)) != 0:
            return True
        tx, ty = int(tower["tile"][0]), int(tower["tile"][1])
        ttype = int(tower.get("type", siege.facts.TOWER_SQUARE_TYPE))
        size = fortress.facts.BUILDING_SIDE.get(ttype, 6)
        fp = fortress.building_footprint((tx, ty), ttype)
        center = (tx + size // 2, ty + size // 2)

        def _occupies(ux, uy):
            pt = (int(ux), int(uy))
            return pt in fp or army.distance(pt, (tx, ty)) <= 4 or army.distance(pt, center) <= 4

        engine_types = (siege.facts.BALLISTA, siege.facts.MANGONEL)
        if seen and seen.get("units") is not None:
            for unit in self._iter_unit_rows(seen["units"]):
                if (
                    unit["owner"] == self.slot
                    and unit["type"] in engine_types
                    and _occupies(unit["x"], unit["y"])
                ):
                    return True
        if picture:
            for eng in picture.get("own_tower_engines") or ():
                if eng.get("type") in engine_types and _occupies(eng["x"], eng["y"]):
                    return True
            positions = picture.get("positions") or {}
            kinds = picture.get("kinds") or {}
            for nr, pos in positions.items():
                if kinds.get(nr) in engine_types and _occupies(pos[0], pos[1]):
                    return True
        return False

    def _dispatch_construct_siege(self, eng_ids, tent_nr):
        """Order own engineers to construct a siege tent (`art=15`, `zelt`)."""
        if hasattr(self.hands, "construct_siege"):
            return bool(self.hands.construct_siege(list(eng_ids), int(tent_nr)))
        if hasattr(self.hands, "send"):
            cmd = {
                "player": self.slot,
                "angriff": {"einheiten": [int(e) for e in eng_ids], "zelt": int(tent_nr)},
            }
            lines = self.hands.send([cmd])
            text = self.hands.stamped(lines) if hasattr(self.hands, "stamped") else " ".join(lines)
            if not hands.QUEUED.search(text):
                raise hands.NoAnswer("ANGRIFF")
            return True
        return False

    def _dispatch_man_siege(self, eng_ids, engine_nr):
        """Order own engineers to man an unmanned siege engine (`art=16`, `besetzen`)."""
        if hasattr(self.hands, "man_siege"):
            return bool(self.hands.man_siege(list(eng_ids), int(engine_nr)))
        if hasattr(self.hands, "send"):
            cmd = {
                "player": self.slot,
                "angriff": {"einheiten": [int(e) for e in eng_ids], "besetzen": int(engine_nr)},
            }
            lines = self.hands.send([cmd])
            text = self.hands.stamped(lines) if hasattr(self.hands, "stamped") else " ".join(lines)
            if not hands.QUEUED.search(text):
                raise hands.NoAnswer("ANGRIFF")
            return True
        return False

    @staticmethod
    def _is_tower_engine_unmanned(eng_u, live_engineers, busy_eng_states=(5, 109, 110)):
        """OpenSHC `UpdateBallista.cpp:47-54,108-255` & `UpdateMangonel.cpp:47-54,128-265`:
        An unmanned Tower Ballista (`UT=61`) or Mangonel (`UT=41`) sits in `state == 6`
        (`US_FIRE_WEAPONUnk` = waiting for 2 engineers with `UIT_MAN_SIEGE_EQUIPMENT=16`).
        Any other living non-disappearing state (`0, 1, 2, 4, 7, 8, ...`) is already manned;
        `state == 110` (`US_DISAPPEAR`) is despawning and must not be manned."""
        st = eng_u.get("state")
        if st is not None:
            return int(st) == 6
        crew_req = int(siege.ENGINE_CREW_REQUIRED.get(eng_u["type"], 2))
        busy_nearby = sum(
            1
            for e in live_engineers
            if (
                e.get("state") in busy_eng_states
                or (e.get("target_kind") == 16 and e.get("state") == 101)
            )
            and army.distance((e["x"], e["y"]), (eng_u["x"], eng_u["y"])) <= 2
        )
        return busy_nearby < crew_req

    @staticmethod
    def _engineer_is_busy_siege(eng, busy_eng_states=(5, 109, 110)):
        """OpenSHC `UpdateEngineer.cpp` & `UnitState.hpp`:
        An engineer is genuinely occupied on siege work only while actively building/manning
        (`state in (5, 109, 110)`) OR actively walking (`state == 101`, `US_MOVE_TO_DESTINATION`)
        with `target_kind in (15, 16)`. Engineers that aborted back to `state == 105` (`US_RALLYING`)
        or idle (`0`/`1`) keep stale `target_kind == 15/16` in RAM and MUST NOT be treated as busy."""
        st = eng.get("state")
        if st in busy_eng_states:
            return True
        return st == 101 and eng.get("target_kind") in (15, 16)

    @staticmethod
    def _engineer_active_on_siege(eng, kind_code, target_id, busy_eng_states=(5, 109, 110)):
        """Whether `eng` is actively walking (`state == 101`) or actively building/manning
        (`state in busy_eng_states`) the given siege tent (`kind_code=15`) or siege engine
        (`kind_code=16`). Never treats stale `target_kind` on idle/rallying (`105`/`0`/`1`)
        engineers as already on the way."""
        if eng.get("target_kind") != kind_code:
            return False
        st = eng.get("state")
        if st != 101 and st not in busy_eng_states:
            return False
        if kind_code == 15:
            return eng.get("target_building") == target_id
        if kind_code == 16:
            return eng.get("target_unit") == target_id
        return False

    def _observed_tower_height(self, tower, tile=None):
        """Observed height for `hands.siege_tent()` matching `logik.lua:beobachteteTurmHoehe`, or None to auto-read."""
        for key in ("observed_height", "height", "terrain_height"):
            if tower.get(key) is not None:
                return int(tower[key])
        road_map = getattr(self.roads, "map", None)
        if road_map is not None and hasattr(road_map, "height"):
            candidates = []
            if tile is not None:
                candidates.append(tuple(tile))
            if tower.get("tile") is not None:
                candidates.append(tuple(tower["tile"]))
            for cand in candidates:
                if fortress.on_map(cand):
                    h_val = int(road_map.height[roads.ways.cell(cand)])
                    if h_val > 0:
                        return h_val
        return None

    def _find_siege_site(
        self, spec, anchor, size, blocked_tiles, enemy_keeps, *, hostile=None, bad=()
    ):
        """Find a verified open site for Engineers' Guild (5x5) or Field Catapult Tent (3x3)."""
        bad_set = set(bad) | set(self.bad)
        hostile_pts = list((hostile or {}).values())

        def _fits(corner):
            if not fortress.on_map(corner) or corner in bad_set:
                return False
            if hostile_pts and any(army.distance(corner, hp) <= 15 for hp in hostile_pts):
                return False
            for dx in range(size):
                for dy in range(size):
                    if (corner[0] + dx, corner[1] + dy) in blocked_tiles:
                        return False
            return True

        if self.hands is not None and hasattr(self.hands, "place"):
            try:
                place = self.hands.place(
                    spec,
                    anchor,
                    bad_set,
                    min(self.reach, 35),
                    fits=_fits,
                    known=self.known_places,
                )
            except hands.NoAnswer:
                place = None
            if place is not None:
                return tuple(place)

        road_map = getattr(self.roads, "map", None)
        if road_map is not None and hasattr(road_map, "logic"):
            for cand in hands.rings(anchor, 12):
                if _fits(cand) and self._bastion_can_place(
                    road_map, cand, size, blocked_tiles, enemy_keeps
                ):
                    return cand
        return None

    def _active_siege_target(self, picture, *, target_slot=None, campaign_target=None):
        """Resolve active siege target slot from explicit target, breach demand, campaign, or joint strike."""
        keeps = picture.get("keeps") or {}
        enemies = [e for e in (picture.get("enemies") or ()) if e in keeps]
        if target_slot is not None and target_slot in keeps:
            return int(target_slot)
        if campaign_target is not None and campaign_target in keeps:
            return int(campaign_target)
        breach_req = (
            self.council.siege_breach_request(picture)
            if hasattr(getattr(self, "council", None), "siege_breach_request")
            else None
        )
        if breach_req and breach_req.get("needed") and breach_req.get("target") in keeps:
            return int(breach_req["target"])
        camp_t = getattr(getattr(self, "council", None), "_campaign_target", None)
        if camp_t is not None and camp_t in keeps:
            return int(camp_t)
        for key in ("campaign_target", "joint_target"):
            val = picture.get(key)
            if val is not None and val in keeps:
                return int(val)
        directives = self._mind_directives()
        jt = directives.get("joint_target")
        if jt is not None and jt in keeps:
            return int(jt)
        home = picture.get("home") or self.home
        if enemies and home is not None:
            return int(min(enemies, key=lambda e: (army.distance(home, keeps[e]), e)))
        return int(enemies[0]) if enemies else None

    def _pick_siege_emplacement(
        self,
        picture,
        engine_type,
        home,
        threat_origin,
        blocked_tiles,
        enemy_keeps,
        *,
        target_slot=None,
        campaign_target=None,
    ):
        """Select a target-aware, live-rules siege firing tile via `emplacement.select_emplacement`
        (scoping strictly to the active campaign / ally joint target so Enemy 3 vs Enemy 4 get
        distinct valid in-range emplacements on both Vanilla 1.41 and Ascension 1.2.0)."""
        keeps = picture.get("keeps") or {}
        enemies = [e for e in (picture.get("enemies") or ()) if e in keeps]
        enemy_keeps_map = {int(e): tuple(keeps[e]) for e in enemies}
        active_target = self._active_siege_target(
            picture, target_slot=target_slot, campaign_target=campaign_target
        )
        target_keep = enemy_keeps_map.get(active_target) if active_target is not None else None
        if target_keep is None and enemy_keeps:
            target_keep = tuple(enemy_keeps[0])
        choice = emplacement.select_emplacement(
            int(engine_type),
            tuple(home),
            target_slot=active_target,
            campaign_target=campaign_target,
            target_keep=target_keep,
            enemy_keeps=enemy_keeps_map or None,
            enemy_fortifications=picture.get("enemy_fortifications"),
            enemy_walls=picture.get("enemy_walls"),
            hostile=picture.get("hostile"),
            hostile_kinds=picture.get("hostile_kinds"),
            blocked=blocked_tiles,
            rules=self.rules,
            fight=self._live_fight(),
            map_size=hands.MAP_TILES,
        )
        self._last_emplacement_choice = choice
        if choice is not None:
            return tuple(choice.place)
        dx = threat_origin[0] - home[0]
        dy = threat_origin[1] - home[1]
        dist = math.hypot(dx, dy) or 1.0
        step_d = min(18.0, max(10.0, dist * 0.25))
        return (
            max(4, min(hands.MAP_TILES - 5, round(home[0] + dx / dist * step_d))),
            max(4, min(hands.MAP_TILES - 5, round(home[1] + dy / dist * step_d))),
        )

    def manage_siege_production(self, tick, view, picture, mind_bundle=None, *, seen=None):
        """Fail-closed live siege production pipeline (OpenSHC verified IDs & commands):

        Step A: Place Engineers' Guild (`BT_ENGINEERSGUILD = 24`, mapper `88`, 5x5) via command 28.
        Step B: Recruit Engineers (`UT_E_ENGINEER = 30`) via command 31 (`hands.recruit`).
        Step C: Mount Tower Ballista (`UT_S_BALLISTA = 61`, crew 2) on active unoccupied attached
                Square/Round Tower (`BT_TOWER4=77`/`BT_TOWER5=78`) via command 42 (`hands.siege_tent`).
        Step D: Place Field Catapult Siege Tent (`M_MAPPER_CATAPULT = 190`, `BT_CATAPULT = 80`,
                size 3x3, crew 2) at a firing/standoff site scored via `emplacement.stands`.
        """
        actions = []
        if getattr(self, "mind_pack", None) is not None and mind_bundle is None:
            return actions
        if not self._wants_siege_production(picture, mind_bundle):
            return actions
        self._refresh_resource_ledger(picture, tick, men=False, chest=True)
        buildings = picture.get("buildings") or {}
        units = picture.get("units") or {}
        home = tuple(picture["home"])
        keeps = picture.get("keeps") or {}
        enemy_keeps = [tuple(keeps[e]) for e in picture.get("enemies", ()) if e in keeps]
        threat_origin = (
            min(enemy_keeps, key=lambda t: army.distance(home, t)) if enemy_keeps else home
        )

        # Shared blocked tiles around keep & existing footprints
        blocked_tiles = set()
        for dx in range(-1, 8):
            for dy in range(-1, 8):
                blocked_tiles.add((home[0] + dx, home[1] + dy))
        for bx, by, bside in self.built or ():
            for dx in range(bside):
                for dy in range(bside):
                    blocked_tiles.add((bx + dx, by + dy))

        # --- Step A: Engineers' Guild (`BT_ENGINEERSGUILD = 24`, mapper 88, 5x5) ---
        has_guild = int(buildings.get(siege.facts.ENGINEERS_GUILD_TYPE, 0)) >= 1
        if has_guild:
            self._guild_asked = None
        elif self._guild_asked is not None:
            asked_place, asked_tick = self._guild_asked
            if self.order_ticks is not None and tick - asked_tick > self.order_ticks:
                self._guild_bad.add(asked_place)
                self._guild_asked = None
        if not has_guild:
            if self._guild_asked is not None:
                return actions
            try:
                guild_cost = self._siege_building_cost(siege.facts.ENGINEERS_GUILD_TYPE)
            except hands.NotStamped:
                self.halt(tick, "Die Kostenabfrage für die Ingenieursgilde")
                return actions
            have_wood = int(picture.get("wood", 0))
            have_stone = int(picture.get("stone", 0))
            have_gold = int(picture.get("gold", 0))
            if not self.ledger.can_afford(
                gold=float(guild_cost["gold"]),
                wood=float(guild_cost["wood"]),
                stone=float(guild_cost["stone"]),
                allow_below_defense_chest=False,
            ):
                return actions
            guild_spec = self.table.get(ENGINEERS_GUILD) or {
                "mapper": 88,
                "b": 5,
                "laufzeit": siege.facts.ENGINEERS_GUILD_TYPE,
            }
            around = self.quarter_at or home
            place = self._find_siege_site(
                guild_spec,
                around,
                int(guild_spec.get("b", 5)),
                blocked_tiles,
                enemy_keeps,
                hostile=picture.get("hostile"),
                bad=self._guild_bad,
            )
            if place is None:
                return actions
            tok = self.ledger.reserve(
                "siege",
                gold=float(guild_cost["gold"]),
                wood=float(guild_cost["wood"]),
                stone=float(guild_cost["stone"]),
                allow_below_defense_chest=False,
                label="engineers_guild",
            )
            if tok is None:
                return actions
            decision = {
                "wanted": ENGINEERS_GUILD,
                "purpose": "siege",
                "around": list(around),
                "place": list(place),
                "because": {"wood": have_wood, "gold": have_gold},
            }
            try:
                taken = self.hands.build(guild_spec, place)
            except hands.NotStamped:
                self.ledger.release(tok)
                self.halt(tick, "Der Bauauftrag für die Ingenieursgilde")
                self.note("decision", tick, answer="not_stamped", **decision)
                return actions
            except hands.NoAnswer:
                self.ledger.release(tok)
                self.note("decision", tick, answer="no_answer", **decision)
                return actions
            self.note("decision", tick, answer="queued" if taken else "refused", **decision)
            if taken:
                self.ledger.commit(
                    tok,
                    actual_gold=float(guild_cost["gold"]),
                    actual_wood=float(guild_cost["wood"]),
                    actual_stone=float(guild_cost["stone"]),
                    balance_already_deducted=True,
                )
                self._guild_asked = (place, self.given(tick))
                self._deduct_materials(
                    picture,
                    wood=guild_cost["wood"],
                    stone=guild_cost["stone"],
                    gold=guild_cost["gold"],
                )
                self._sync_ledger_observed_deduction(
                    gold=guild_cost["gold"],
                    wood=guild_cost["wood"],
                    stone=guild_cost["stone"],
                )
                self.wood_built += guild_cost["wood"]
                self.pays(tick, guild_cost["gold"], deducted=True, purpose="siege")
                self.say(
                    "Takt %d: baut eine Ingenieursgilde bei (%d,%d) (%d Holz, %d Gold). "
                    "Zweck: Ingenieure und Belagerungsgeräte."
                    % (tick, place[0], place[1], guild_cost["wood"], guild_cost["gold"])
                )
                actions.append("engineers_guild")
            else:
                self.ledger.release(tok)
                self._guild_bad.add(place)
            return actions

        # --- Step B: Recruit Engineers (`UT_E_ENGINEER = 30`) ---
        own_engineers = int(units.get(siege.facts.ENGINEER, 0))
        # Confirm pending engineer recruitment from snapshots; clear phantom reservations & back off on silent failure
        if self._engineer_pending is not None:
            ord_tick, base_eng, req_eng = self._engineer_pending
            if own_engineers > base_eng:
                self._engineer_pending = None
                self._engineer_fail_streak = 0
                self._engineer_backoff_until = None
                arrived = own_engineers - base_eng
                rem_coming = max(0, int(self.coming.get(siege.facts.ENGINEER, 0)) - arrived)
                if rem_coming:
                    self.coming[siege.facts.ENGINEER] = rem_coming
                else:
                    self.coming.pop(siege.facts.ENGINEER, None)
            elif tick < ord_tick:
                self._engineer_pending = None
                self._engineer_backoff_until = None
            elif tick - ord_tick >= 80:
                self._engineer_pending = None
                rem_coming = max(0, int(self.coming.get(siege.facts.ENGINEER, 0)) - req_eng)
                if rem_coming:
                    self.coming[siege.facts.ENGINEER] = rem_coming
                else:
                    self.coming.pop(siege.facts.ENGINEER, None)
                self.mustered = max(0, getattr(self, "mustered", 0) - req_eng)
                self._engineer_fail_streak += 1
                backoff = min(1200, 80 * (2 ** min(4, self._engineer_fail_streak)))
                self._engineer_backoff_until = (tick, tick + backoff)
        if self._engineer_backoff_until is not None:
            bo_set, bo_until = self._engineer_backoff_until
            if tick < bo_set or tick >= bo_until:
                self._engineer_backoff_until = None

        coming_engineers = int(self.coming.get(siege.facts.ENGINEER, 0))
        total_engineers = own_engineers + coming_engineers
        siege_aff = self._siege_affinity()
        primary_role = (
            str(mind_bundle.military_intent.params.get("primary_role", "") or "")
            if (mind_bundle is not None and getattr(mind_bundle, "military_intent", None))
            else ""
        )
        mountable_types = (siege.facts.TOWER_SQUARE_TYPE, siege.facts.TOWER_ROUND_TYPE)
        all_mountable_towers = [
            t
            for t in (picture.get("fortress_towers") or ())
            if t.get("attached") is True
            and int(t.get("type", 0)) in mountable_types
            and (t.get("state") is None or int(t["state"]) == 2)
        ]
        total_tower_engines = int(units.get(siege.facts.BALLISTA, 0)) + int(
            units.get(siege.facts.MANGONEL, 0)
        )
        has_seen_units = bool(seen and seen.get("units") is not None)
        tower_occupied_map = {
            int(t.get("id", 0)): self._tower_has_mounted_engine(t, seen, picture)
            for t in all_mountable_towers
        }
        # Reconcile per-tower Ballista mount confirmations, silent failures (>=120 ticks), and repeated losses (>=2)
        for tid, occupied in tower_occupied_map.items():
            if occupied:
                self._tower_mount_pending.pop(tid, None)
                self._tower_was_occupied.add(tid)
                continue
            if tid in self._tower_was_occupied:
                self._tower_was_occupied.discard(tid)
                losses = self._tower_mount_losses.get(tid, 0) + 1
                self._tower_mount_losses[tid] = losses
                if losses >= 2:
                    fails = self._tower_mount_failures.get(tid, 0) + 1
                    self._tower_mount_failures[tid] = fails
                    backoff = min(3000, 600 * (2 ** (fails - 1)))
                    self._tower_mount_cooldown_until[tid] = (tick, tick + backoff)
        for tid, (ord_tick, base_cnt) in list(self._tower_mount_pending.items()):
            if tick < ord_tick:
                del self._tower_mount_pending[tid]
                continue
            if tower_occupied_map.get(tid, False):
                del self._tower_mount_pending[tid]
                self._tower_was_occupied.add(tid)
                continue
            if not has_seen_units and total_tower_engines > base_cnt:
                del self._tower_mount_pending[tid]
                self._tower_was_occupied.add(tid)
                continue
            if tick - ord_tick >= 120:
                del self._tower_mount_pending[tid]
                fails = self._tower_mount_failures.get(tid, 0) + 1
                self._tower_mount_failures[tid] = fails
                backoff = min(3000, 600 * (2 ** (fails - 1)))
                self._tower_mount_cooldown_until[tid] = (tick, tick + backoff)
        for tid, (bo_set, bo_until) in list(self._tower_mount_cooldown_until.items()):
            if tick < bo_set or tick >= bo_until:
                del self._tower_mount_cooldown_until[tid]

        fort_towers = [
            t
            for t in all_mountable_towers
            if not tower_occupied_map.get(int(t.get("id", 0)), False)
        ]
        # Expire pending tower-engine mount orders after >= 400 ticks while spawning
        tower_cooldown = max(400, self.order_ticks or 400)
        for tid, asked_t in list(self._tower_engines_asked.items()):
            if tick < asked_t or tick - asked_t >= tower_cooldown:
                del self._tower_engines_asked[tid]
        free_towers = [
            t
            for t in fort_towers
            if int(t.get("id", 0)) not in self._tower_engines_asked
            and int(t.get("id", 0)) not in self._tower_mount_pending
            and int(t.get("id", 0)) not in self._tower_mount_cooldown_until
        ]
        # Inspect live siege tents, tower ballistas/mangonels, field siege engines, and engineers from `seen`
        tent_types = (
            corpus.schema.BT_CATAPULT,
            corpus.schema.BT_TREBUCHET,
            corpus.schema.BT_BATTERINGRAM,
            corpus.schema.BT_SHIELD,
        )
        tower_engine_types = (siege.facts.BALLISTA, siege.facts.MANGONEL)
        field_engine_types = (
            siege.facts.CATAPULT,
            siege.facts.TREBUCHET,
            siege.facts.BATTERING_RAM,
            siege.facts.PORTABLE_SHIELD,
        )
        live_engineers = []
        live_tower_engines = []
        live_field_engines = []
        live_tents = []
        if seen:
            if seen.get("units") is not None:
                for unit in self._iter_unit_rows(seen["units"]):
                    if unit["owner"] != self.slot:
                        continue
                    if unit["type"] == siege.facts.ENGINEER:
                        live_engineers.append(unit)
                    elif unit["type"] in tower_engine_types:
                        live_tower_engines.append(unit)
                    elif unit["type"] in field_engine_types:
                        live_field_engines.append(unit)
            if seen.get("buildings") is not None:
                for bldg in self._iter_building_rows(seen["buildings"]):
                    if bldg["owner"] == self.slot and bldg["type"] in tent_types:
                        live_tents.append(bldg)
        # Merge any unmanned field siege already extracted in `picture["unmanned_field_siege"]`
        seen_field_nrs = {u["nr"] for u in live_field_engines}
        for ufs in picture.get("unmanned_field_siege") or ():
            if isinstance(ufs, dict) and ufs.get("nr") is not None:
                ufs_nr = int(ufs["nr"])
                if ufs_nr not in seen_field_nrs:
                    live_field_engines.append(
                        {
                            "nr": ufs_nr,
                            "type": int(ufs["type"]),
                            "x": int(ufs["x"]),
                            "y": int(ufs["y"]),
                            "state": ufs.get("state", 6),
                        }
                    )
                    seen_field_nrs.add(ufs_nr)
        live_all_engines = [*live_tower_engines, *live_field_engines]

        busy_eng_states = (5, 109, 110)
        busy_engineers = sum(
            1 for e in live_engineers if self._engineer_is_busy_siege(e, busy_eng_states)
        )
        if seen and seen.get("buildings") is not None:
            tent_crew_needed = sum(
                int(siege.ENGINE_CREW_REQUIRED.get(_TENT_TO_ENGINE_UNIT.get(t["type"]), 2))
                for t in live_tents
            )
        else:
            tent_crew_needed = (
                int(buildings.get(corpus.schema.BT_CATAPULT, 0))
                * int(siege.ENGINE_CREW_REQUIRED[siege.facts.CATAPULT])
                + int(buildings.get(corpus.schema.BT_TREBUCHET, 0))
                * int(siege.ENGINE_CREW_REQUIRED[siege.facts.TREBUCHET])
                + int(buildings.get(corpus.schema.BT_BATTERINGRAM, 0))
                * int(siege.ENGINE_CREW_REQUIRED[siege.facts.BATTERING_RAM])
                + int(buildings.get(corpus.schema.BT_SHIELD, 0))
                * int(siege.ENGINE_CREW_REQUIRED[siege.facts.PORTABLE_SHIELD])
            )
        unmanned_ballista_crew = sum(
            int(siege.ENGINE_CREW_REQUIRED.get(eng_u["type"], 2))
            for eng_u in live_all_engines
            if self._is_tower_engine_unmanned(eng_u, live_engineers, busy_eng_states)
        )

        # Target-aware multi-engine siege production plan via live `rules` (trebuchets, rams,
        # portable shields, and catapults — not catapult-only!).
        active_siege_target = self._active_siege_target(picture)
        existing_by_engine = {
            siege.facts.TREBUCHET: int(units.get(siege.facts.TREBUCHET, 0))
            + int(buildings.get(corpus.schema.BT_TREBUCHET, 0)),
            siege.facts.CATAPULT: int(units.get(siege.facts.CATAPULT, 0))
            + int(buildings.get(corpus.schema.BT_CATAPULT, 0)),
            siege.facts.BATTERING_RAM: int(units.get(siege.facts.BATTERING_RAM, 0))
            + int(buildings.get(corpus.schema.BT_BATTERINGRAM, 0)),
            siege.facts.PORTABLE_SHIELD: int(units.get(siege.facts.PORTABLE_SHIELD, 0))
            + int(buildings.get(corpus.schema.BT_SHIELD, 0)),
        }
        live_siege_plan = siege.plan_live_siege_production(
            picture,
            rules=self.rules,
            fight=self._live_fight(),
            target_slot=active_siege_target,
            existing_engines=existing_by_engine,
            blocked=blocked_tiles,
        )
        self._last_siege_plan = live_siege_plan
        fp_siege = live_siege_plan.force_plan
        planned_force_total = sum(
            max(existing_by_engine.get(eng_u, 0), int(want_n))
            for eng_u, want_n in (
                (siege.facts.TREBUCHET, fp_siege.trebuchets),
                (siege.facts.CATAPULT, fp_siege.catapults),
                (siege.facts.BATTERING_RAM, fp_siege.battering_rams),
                (siege.facts.PORTABLE_SHIELD, fp_siege.portable_shields),
            )
        )
        target_field_engines = max(3 if siege_aff >= 1.0 else 2, planned_force_total)
        ballista_crew_req = int(siege.ENGINE_CREW_REQUIRED[siege.facts.BALLISTA])
        cat_crew_req = int(siege.ENGINE_CREW_REQUIRED[siege.facts.CATAPULT])
        needed_now = 2 + tent_crew_needed + unmanned_ballista_crew
        planned_crew = max(
            ballista_crew_req * len(free_towers) + cat_crew_req * min(2, target_field_engines),
            ballista_crew_req * len(free_towers) + int(fp_siege.engineers_needed),
        )
        max_eng_cap = 14 if (tent_crew_needed >= 4 or fp_siege.engineers_needed >= 8) else 10
        target_engineers = min(max_eng_cap, max(4, busy_engineers + max(needed_now, planned_crew)))

        free_peasants = max(0, int(picture.get("idle_peasants", 0)) - getattr(self, "mustered", 0))
        if (
            view is not None
            and isinstance(view.get("players"), list)
            and any(p.get("slot") == self.slot for p in view["players"])
        ):
            try:
                s_cnt = economy.counted(picture, view, self.slot, self.types)
                free_peasants = max(
                    0,
                    army.at_hand(picture, s_cnt["peasants"], s_cnt["open_jobs"])
                    - getattr(self, "mustered", 0),
                )
            except (KeyError, TypeError, ValueError):
                pass
        eng_cost = self._unit_gold_price(siege.facts.ENGINEER)
        eng_cooldown_ok = (
            self._engineer_pending is None
            and self._engineer_backoff_until is None
            and (
                self._engineer_recruit_tick is None
                or tick < self._engineer_recruit_tick
                or tick - self._engineer_recruit_tick >= 40
            )
        )
        if (
            total_engineers < target_engineers
            and free_peasants >= 1
            and eng_cost is not None
            and eng_cooldown_ok
        ):
            avail_gold = int(self.ledger.available("gold"))
            affordable = free_peasants if eng_cost <= 0 else avail_gold // eng_cost
            want_eng = min(target_engineers - total_engineers, free_peasants, affordable, 2)
            if want_eng >= 1:
                tok_eng = self.ledger.reserve(
                    "siege",
                    gold=float(want_eng * eng_cost),
                    allow_below_defense_chest=False,
                    label="recruit_engineers",
                )
                if tok_eng is not None:
                    order = {
                        "verb": "recruit",
                        "purpose": "siege",
                        "unit_type": siege.facts.ENGINEER,
                        "number": want_eng,
                        "because": {
                            "gold": int(picture.get("gold", 0)),
                            "idle_peasants": int(free_peasants),
                            "have": own_engineers,
                        },
                    }
                    try:
                        taken = self.hands.recruit(siege.facts.ENGINEER, want_eng)
                    except hands.NotStamped:
                        self.ledger.release(tok_eng)
                        self.halt(tick, "Der Befehl zum Anwerben von Ingenieuren")
                        self.note("order", tick, answer="not_stamped", **order)
                        return actions
                    except hands.NoAnswer:
                        self.ledger.release(tok_eng)
                        taken = 0
                    else:
                        self.note(
                            "order",
                            tick,
                            answer="queued" if taken else "refused",
                            **{**order, "number": taken if taken else want_eng},
                        )
                    if taken > 0:
                        spent = taken * eng_cost
                        self.ledger.commit(
                            tok_eng,
                            actual_gold=float(spent),
                            balance_already_deducted=True,
                        )
                        self._deduct_materials(picture, gold=spent)
                        self._sync_ledger_observed_deduction(gold=spent)
                        self.pays(tick, spent, deducted=True, purpose="siege")
                        self.coming[siege.facts.ENGINEER] = (
                            self.coming.get(siege.facts.ENGINEER, 0) + taken
                        )
                        self.mustered = getattr(self, "mustered", 0) + taken
                        self._engineer_recruit_tick = tick
                        self._engineer_pending = (tick, own_engineers, taken)
                        self.say(
                            "Takt %d: wirbt %d Ingenieure in der Ingenieursgilde an (%d Gold)."
                            % (tick, taken, spent)
                        )
                        actions.append("recruit_engineers")
                    else:
                        self.ledger.release(tok_eng)

        if self.stopped:
            return actions

        # --- Step C: Tower Ballista (`UT_S_BALLISTA = 61`, Command 42 via `hands.siege_tent`) ---
        ballista_crew = int(siege.ENGINE_CREW_REQUIRED[siege.facts.BALLISTA])
        if free_towers and own_engineers >= ballista_crew and hasattr(self.hands, "siege_tent"):
            try:
                ballista_cost = self._siege_building_cost(siege.facts.BALLISTA_BUILDING_TYPE)
            except hands.NotStamped:
                self.halt(tick, "Die Kostenabfrage für die Turmballiste")
                return actions
            have_gold = int(picture.get("gold", 0))
            if self.ledger.can_afford(
                gold=float(ballista_cost["gold"]),
                wood=float(ballista_cost["wood"]),
                stone=float(ballista_cost["stone"]),
                allow_below_defense_chest=False,
            ):
                planned = siege.plan_tower_ballistas(
                    free_towers,
                    gold=int(self.ledger.available("gold")),
                    threat_origin=threat_origin,
                    ballista_cost=ballista_cost["gold"],
                    max_new=1,
                )
                if planned:
                    order = planned[0]
                    src_tower = next(
                        (t for t in free_towers if int(t["id"]) == order.tower_id),
                        free_towers[0],
                    )
                    obs_h = self._observed_tower_height(src_tower, tile=order.tile)
                    tok_bal = self.ledger.reserve(
                        "siege",
                        gold=float(ballista_cost["gold"]),
                        wood=float(ballista_cost["wood"]),
                        stone=float(ballista_cost["stone"]),
                        allow_below_defense_chest=False,
                        label=f"tower_ballista:{order.tower_id}",
                    )
                    if tok_bal is not None:
                        decision = {
                            "wanted": "BT_BALLISTA",
                            "purpose": "siege",
                            "around": list(order.tile),
                            "place": list(order.tile),
                            "because": {"gold": have_gold},
                        }
                        try:
                            taken = self.hands.siege_tent(
                                siege.facts.BALLISTA,
                                order.tile,
                                height=obs_h,
                                tower=order.tower_id,
                            )
                        except hands.NotStamped:
                            self.ledger.release(tok_bal)
                            self.halt(tick, "Der Befehl für eine Turmballiste")
                            self.note("decision", tick, answer="not_stamped", **decision)
                            return actions
                        except hands.NoAnswer:
                            self.ledger.release(tok_bal)
                            self.note("decision", tick, answer="no_answer", **decision)
                            taken = None
                        else:
                            self.note(
                                "decision",
                                tick,
                                answer="queued" if taken else "refused",
                                **decision,
                            )
                        if taken:
                            self.ledger.commit(
                                tok_bal,
                                actual_gold=float(ballista_cost["gold"]),
                                actual_wood=float(ballista_cost["wood"]),
                                actual_stone=float(ballista_cost["stone"]),
                                balance_already_deducted=True,
                            )
                            self._tower_engines_asked[order.tower_id] = self.given(tick)
                            self._tower_mount_pending[order.tower_id] = (tick, total_tower_engines)
                            self._deduct_materials(
                                picture,
                                wood=ballista_cost["wood"],
                                stone=ballista_cost["stone"],
                                gold=ballista_cost["gold"],
                            )
                            self._sync_ledger_observed_deduction(
                                gold=ballista_cost["gold"],
                                wood=ballista_cost["wood"],
                                stone=ballista_cost["stone"],
                            )
                            self.pays(tick, ballista_cost["gold"], deducted=True, purpose="siege")
                            own_engineers = max(0, own_engineers - ballista_crew)
                            self.say(
                                "Takt %d: montiert eine Turmballiste auf Turm %d bei (%d,%d) (%d Gold)."
                                % (
                                    tick,
                                    order.tower_id,
                                    order.tile[0],
                                    order.tile[1],
                                    ballista_cost["gold"],
                                )
                            )
                            actions.append("tower_ballista")
                        elif taken is False:
                            self.ledger.release(tok_bal)
                            fails = self._tower_mount_failures.get(order.tower_id, 0) + 1
                            self._tower_mount_failures[order.tower_id] = fails
                            backoff = min(3000, 600 * (2 ** (fails - 1)))
                            self._tower_mount_cooldown_until[order.tower_id] = (
                                tick,
                                tick + backoff,
                            )

        if self.stopped:
            return actions

        # --- Step D: Target-Aware Multi-Engine Field Siege Tents (Trebuchet/Catapult/Ram/Shield) ---
        breach_req = (
            self.council.siege_breach_request(picture)
            if hasattr(getattr(self, "council", None), "siege_breach_request")
            else None
        )
        want_field = (
            siege_aff >= 0.45
            or primary_role == "siege_breach"
            or bool(breach_req and breach_req.get("needed"))
            or live_siege_plan.next_engine is not None
            or any(
                self._fortification_score(v) >= 6.0
                for v in (picture.get("enemy_fortifications") or {}).values()
            )
            or any(
                (len(v) if isinstance(v, (list, tuple, set)) else int(v or 0)) > 0
                for v in (picture.get("enemy_walls") or {}).values()
            )
        )
        # Prune finished/expired in-flight field siege tent placements (~320-600 ticks to finish)
        tent_ttl = max(600, self.order_ticks or 600)
        self._siege_tents_asked = [
            (pt, t_asked)
            for pt, t_asked in self._siege_tents_asked
            if tick >= t_asked and tick - t_asked <= tent_ttl
        ]
        existing_field = (
            int(units.get(siege.facts.CATAPULT, 0))
            + int(units.get(siege.facts.TREBUCHET, 0))
            + int(units.get(siege.facts.BATTERING_RAM, 0))
            + int(units.get(siege.facts.PORTABLE_SHIELD, 0))
        )
        standing_tents = (
            int(buildings.get(corpus.schema.BT_CATAPULT, 0))
            + int(buildings.get(corpus.schema.BT_TREBUCHET, 0))
            + int(buildings.get(corpus.schema.BT_BATTERINGRAM, 0))
            + int(buildings.get(corpus.schema.BT_SHIELD, 0))
        )
        inflight_field = max(standing_tents, len(self._siege_tents_asked))

        # Select the next engine to build from `live_siege_plan` respecting live engineer crew & resources
        ordered_candidates = []
        if live_siege_plan.next_engine is not None:
            ordered_candidates.append(live_siege_plan.next_engine)
        for eng_u, wanted_n in (
            (siege.facts.TREBUCHET, fp_siege.trebuchets),
            (siege.facts.CATAPULT, fp_siege.catapults),
            (siege.facts.BATTERING_RAM, fp_siege.battering_rams),
            (siege.facts.PORTABLE_SHIELD, fp_siege.portable_shields),
        ):
            if existing_by_engine.get(eng_u, 0) < wanted_n and eng_u not in ordered_candidates:
                ordered_candidates.append(eng_u)
        if not ordered_candidates and want_field:
            ordered_candidates.append(siege.facts.CATAPULT)

        chosen_engine = None
        for cand_eng in ordered_candidates:
            if cand_eng in _SIEGE_TENT_SPECS and own_engineers >= int(
                siege.ENGINE_CREW_REQUIRED.get(cand_eng, 2)
            ):
                chosen_engine = cand_eng
                break

        if (
            want_field
            and chosen_engine is not None
            and (existing_field + inflight_field) < target_field_engines
        ):
            eng_bt, eng_mapper, eng_wanted_code, eng_action_tag, eng_size = _SIEGE_TENT_SPECS[
                chosen_engine
            ]
            try:
                eng_cost = self._siege_building_cost(eng_bt)
            except hands.NotStamped:
                self.halt(tick, "Die Kostenabfrage für das Belagerungsgerät")
                return actions
            have_gold = int(picture.get("gold", 0))
            have_stone = int(picture.get("stone", 0))
            have_wood = int(picture.get("wood", 0))
            have_iron = int(
                (picture.get("goods") or {}).get(works.IRON, picture.get("iron", 0)) or 0
            )
            stone_price = (self.buying or {}).get(works.STONE)
            if (
                eng_cost["stone"] > have_stone
                and have_wood >= eng_cost["wood"]
                and have_iron >= eng_cost.get("iron", 0)
                and stone_price
                and stone_price > 0
                and buildings.get(economy.MARKET_TYPE)
                and self.shut.get(works.STONE) != tick // economy.MONTH_TICKS
                and works.STONE not in self.awaited
                and hasattr(self.hands, "buy")
            ):
                lacks_stone = eng_cost["stone"] - have_stone
                lots = math.ceil(lacks_stone / economy.LOT)
                buy_gold = lots * economy.LOT * stone_price
                room = layout.room(self.slots, works.STONE, STONE_IN_A_PART)
                if room is not None:
                    lots = min(lots, room // economy.LOT)
                if lots > 0 and self.ledger.available("gold") >= (eng_cost["gold"] + buy_gold):
                    tok_st = self.ledger.reserve(
                        "siege",
                        gold=float(buy_gold),
                        allow_below_defense_chest=False,
                        label="siege_engine_stone",
                    )
                    if tok_st is not None:
                        buy_order = {
                            "verb": "buy",
                            "ware": works.STONE,
                            "because": {
                                "stock": have_stone,
                                "gold": have_gold,
                                "short": lacks_stone,
                            },
                            "purpose": "siege",
                        }
                        try:
                            bought = self.hands.buy(works.STONE, lots)
                        except hands.NotStamped:
                            self.ledger.release(tok_st)
                            self.halt(tick, "Ein Steinkauf am Markt für ein Belagerungsgerät")
                            self.note("order", tick, answer="not_stamped", number=0, **buy_order)
                            return actions
                        except hands.NoAnswer:
                            self.ledger.release(tok_st)
                            bought = 0
                        else:
                            pieces = bought * economy.LOT
                            self.note(
                                "order",
                                tick,
                                answer="queued" if bought else "refused",
                                number=pieces,
                                **buy_order,
                            )
                            if bought:
                                spent_buy = pieces * stone_price
                                self.ledger.commit(
                                    tok_st,
                                    actual_gold=float(spent_buy),
                                    balance_already_deducted=True,
                                )
                                self._sync_ledger_observed_deduction(gold=spent_buy)
                                self.pays(tick, spent_buy, deducted=True, purpose="siege")
                                obs_goods_c = (
                                    picture.get("_observed_goods") or picture.get("goods") or {}
                                )
                                base_st_c = obs_goods_c.get(works.STONE, have_stone)
                                self.awaited[works.STONE] = (base_st_c, tick, pieces)
                                self._record_pending_market(
                                    works.STONE, "buy", pieces, base_st_c, tick
                                )
                                self.bought[works.STONE] = self.bought.get(works.STONE, 0) + pieces
                                self._deduct_materials(picture, gold=spent_buy)
                                self.say(
                                    "Takt %d: kauft %d Stein am Markt (%g Gold das Stück) für ein Belagerungsgerät."
                                    % (tick, pieces, stone_price)
                                )
                                actions.append("buy_catapult_stone")
                                have_gold = int(picture.get("gold", 0))
                            else:
                                self.ledger.release(tok_st)
                                self.shut[works.STONE] = tick // economy.MONTH_TICKS
            if have_iron >= eng_cost.get("iron", 0) and self.ledger.can_afford(
                gold=float(eng_cost["gold"]),
                stone=float(eng_cost["stone"]),
                wood=float(eng_cost["wood"]),
                allow_below_defense_chest=False,
            ):
                for tx, ty in (pt for pt, _ in self._siege_tents_asked):
                    for ox in range(3):
                        for oy in range(3):
                            blocked_tiles.add((tx + ox, ty + oy))
                if (
                    live_siege_plan.emplacement_choice is not None
                    and live_siege_plan.next_engine == chosen_engine
                ):
                    rally_tile = tuple(live_siege_plan.emplacement_choice.place)
                    self._last_emplacement_choice = live_siege_plan.emplacement_choice
                else:
                    rally_tile = self._pick_siege_emplacement(
                        picture,
                        chosen_engine,
                        home,
                        threat_origin,
                        blocked_tiles,
                        enemy_keeps,
                        target_slot=active_siege_target,
                    )
                tent_spec = {"mapper": eng_mapper, "b": eng_size, "richtung": 0}
                place = self._find_siege_site(
                    tent_spec,
                    rally_tile,
                    eng_size,
                    blocked_tiles,
                    enemy_keeps,
                    hostile=picture.get("hostile"),
                    bad=self._siege_bad,
                )
                if place is None:
                    dx = threat_origin[0] - home[0]
                    dy = threat_origin[1] - home[1]
                    dist = math.hypot(dx, dy) or 1.0
                    step_d = min(18.0, max(10.0, dist * 0.25))
                    fallback_tile = (
                        max(4, min(hands.MAP_TILES - 5, round(home[0] + dx / dist * step_d))),
                        max(4, min(hands.MAP_TILES - 5, round(home[1] + dy / dist * step_d))),
                    )
                    if fallback_tile != rally_tile:
                        rally_tile = fallback_tile
                        place = self._find_siege_site(
                            tent_spec,
                            rally_tile,
                            eng_size,
                            blocked_tiles,
                            enemy_keeps,
                            hostile=picture.get("hostile"),
                            bad=self._siege_bad,
                        )
                if place is not None:
                    tok_cat = self.ledger.reserve(
                        "siege",
                        gold=float(eng_cost["gold"]),
                        wood=float(eng_cost["wood"]),
                        stone=float(eng_cost["stone"]),
                        allow_below_defense_chest=False,
                        label=eng_action_tag,
                    )
                    if tok_cat is not None:
                        decision = {
                            "wanted": eng_wanted_code,
                            "purpose": "siege",
                            "around": list(rally_tile),
                            "place": list(place),
                            "because": {
                                "gold": have_gold,
                                "stone": have_stone,
                                "target": active_siege_target,
                            },
                        }
                        try:
                            taken = self.hands.build(tent_spec, place)
                        except hands.NotStamped:
                            self.ledger.release(tok_cat)
                            self.halt(tick, "Der Bauauftrag für ein Belagerungszelt")
                            self.note("decision", tick, answer="not_stamped", **decision)
                            return actions
                        except hands.NoAnswer:
                            self.ledger.release(tok_cat)
                            self.note("decision", tick, answer="no_answer", **decision)
                            return actions
                        self.note(
                            "decision", tick, answer="queued" if taken else "refused", **decision
                        )
                        if taken:
                            self.ledger.commit(
                                tok_cat,
                                actual_gold=float(eng_cost["gold"]),
                                actual_wood=float(eng_cost["wood"]),
                                actual_stone=float(eng_cost["stone"]),
                                balance_already_deducted=True,
                            )
                            self._siege_tents_asked.append((place, self.given(tick)))
                            self._deduct_materials(
                                picture,
                                wood=eng_cost["wood"],
                                stone=eng_cost["stone"],
                                iron=eng_cost.get("iron", 0),
                                gold=eng_cost["gold"],
                            )
                            self._sync_ledger_observed_deduction(
                                gold=eng_cost["gold"],
                                wood=eng_cost["wood"],
                                stone=eng_cost["stone"],
                            )
                            self.pays(tick, eng_cost["gold"], deducted=True, purpose="siege")
                            self.say(
                                "Takt %d: stellt ein Belagerungszelt (%s) bei (%d,%d) auf "
                                "(%d Gold, %d Stein)."
                                % (
                                    tick,
                                    eng_wanted_code,
                                    place[0],
                                    place[1],
                                    eng_cost["gold"],
                                    eng_cost["stone"],
                                )
                            )
                            actions.append(eng_action_tag)
                        else:
                            self.ledger.release(tok_cat)
                            self._siege_bad.add(place)

        if self.stopped or not seen:
            return actions

        # --- Step E: Assign Idle Engineers to Build Siege Tents (`art=15`) & Man Unmanned Engines (`art=16`) ---
        eng_by_id = {e["nr"]: e for e in live_engineers}
        tents_by_id = {t["nr"]: t for t in live_tents}
        engines_by_id = {u["nr"]: u for u in live_all_engines}
        # Per-observation lookup dicts avoid repeated O(N) scans over live_engineers & _engineer_assigned.
        unmanned_by_engine = {
            u["nr"]: self._is_tower_engine_unmanned(u, live_engineers, busy_eng_states)
            for u in live_all_engines
        }
        active_by_tent: dict[int, set[int]] = {}
        active_by_engine: dict[int, set[int]] = {}
        for e in live_engineers:
            st_e = e.get("state")
            if st_e != 101 and st_e not in busy_eng_states:
                continue
            tk_e = e.get("target_kind")
            if tk_e == 15:
                tb_e = e.get("target_building")
                if tb_e is not None:
                    active_by_tent.setdefault(tb_e, set()).add(e["nr"])
            elif tk_e == 16:
                tu_e = e.get("target_unit")
                if tu_e is not None:
                    active_by_engine.setdefault(tu_e, set()).add(e["nr"])

        # Prune stale engineer & ballista-manning assignments (dead engineer, finished tent, already manned,
        # aborted back to US_RALLYING=105 past start grace, or TTL)
        stalled_eng_ids = set()
        for eid, (kind, target_id, assigned_tick) in list(self._engineer_assigned.items()):
            if eid not in eng_by_id or tick < assigned_tick:
                del self._engineer_assigned[eid]
                continue
            if eng_by_id[eid].get("state") == 105 and tick - assigned_tick >= 60:
                del self._engineer_assigned[eid]
                stalled_eng_ids.add(eid)
                continue
            if kind == "tent":
                if target_id not in tents_by_id or tick - assigned_tick >= 350:
                    del self._engineer_assigned[eid]
            elif kind == "engine":
                if (
                    target_id not in engines_by_id
                    or tick - assigned_tick >= 600
                    or not unmanned_by_engine.get(target_id, False)
                ):
                    del self._engineer_assigned[eid]
        for engine_id, (crew_ids, assigned_tick) in list(self._engine_manned_assigned.items()):
            if (
                engine_id not in engines_by_id
                or tick < assigned_tick
                or tick - assigned_tick >= 600
                or not unmanned_by_engine.get(engine_id, False)
            ):
                del self._engine_manned_assigned[engine_id]
                continue
            active_on_this_engine = active_by_engine.get(engine_id, ())
            active_crew = [
                cid
                for cid in crew_ids
                if cid in eng_by_id
                and cid not in stalled_eng_ids
                and not (eng_by_id[cid].get("state") == 105 and tick - assigned_tick >= 60)
                and (
                    (
                        cid in self._engineer_assigned
                        and self._engineer_assigned[cid][0] == "engine"
                        and self._engineer_assigned[cid][1] == engine_id
                    )
                    or cid in active_on_this_engine
                    or eng_by_id[cid].get("state") in busy_eng_states
                )
            ]
            if not active_crew:
                del self._engine_manned_assigned[engine_id]
            elif len(active_crew) != len(crew_ids):
                self._engine_manned_assigned[engine_id] = (active_crew, assigned_tick)

        assigned_by_tent: dict[int, set[int]] = {}
        assigned_by_engine: dict[int, set[int]] = {}
        for eid, (kind, tid, _t) in self._engineer_assigned.items():
            if kind == "tent":
                assigned_by_tent.setdefault(tid, set()).add(eid)
            elif kind == "engine":
                assigned_by_engine.setdefault(tid, set()).add(eid)

        # Exclude only genuinely busy/manning (`state in (5, 109, 110)`), actively walking (`state == 101`
        # with `target_kind in (15, 16)`), or active non-stalled assignments — NEVER idle/rallying (`state == 105`)
        # engineers carrying stale `target_kind in (15, 16)`!
        idle_engineers = [
            e
            for e in live_engineers
            if e["nr"] not in self._engineer_assigned
            and not self._engineer_is_busy_siege(e, busy_eng_states)
        ]

        # Priority E1: Build Catapult / Trebuchet / Battering Ram / Shield Siege Tents (`BT=80..84`)
        tent_labels = {
            corpus.schema.BT_CATAPULT: "Katapult-Belagerungszelt",
            corpus.schema.BT_TREBUCHET: "Tribock-Belagerungszelt",
            corpus.schema.BT_BATTERINGRAM: "Rammbock-Belagerungszelt",
            corpus.schema.BT_SHIELD: "Schild-Belagerungszelt",
        }
        for tent in sorted(live_tents, key=lambda b: b["nr"]):
            tent_nr = tent["nr"]
            crew_req = int(
                siege.ENGINE_CREW_REQUIRED.get(_TENT_TO_ENGINE_UNIT.get(tent["type"]), 2)
            )
            already = assigned_by_tent.get(tent_nr, set()) | active_by_tent.get(tent_nr, set())
            need = crew_req - len(already)
            if need <= 0 or len(idle_engineers) < need:
                continue
            idle_engineers.sort(
                key=lambda e, pt=(tent["x"], tent["y"]): (
                    army.distance((e["x"], e["y"]), pt),
                    e["nr"],
                )
            )
            chosen = idle_engineers[:need]
            eng_ids = [e["nr"] for e in chosen]
            try:
                taken = self._dispatch_construct_siege(eng_ids, tent_nr)
            except hands.NotStamped:
                self.halt(tick, "Der Befehl für Ingenieure am Belagerungszelt")
                self.note(
                    "order",
                    tick,
                    verb="move",
                    purpose="siege",
                    units=list(eng_ids),
                    building=int(tent_nr),
                    answer="not_stamped",
                )
                return actions
            except hands.NoAnswer:
                taken = False
            else:
                self.note(
                    "order",
                    tick,
                    verb="move",
                    purpose="siege",
                    units=list(eng_ids),
                    building=int(tent_nr),
                    answer="queued" if taken else "refused",
                )
            if taken:
                tent_set = assigned_by_tent.setdefault(tent_nr, set())
                for eid in eng_ids:
                    self._engineer_assigned[eid] = ("tent", tent_nr, tick)
                    tent_set.add(eid)
                chosen_set = set(eng_ids)
                idle_engineers = [e for e in idle_engineers if e["nr"] not in chosen_set]
                label = tent_labels.get(tent["type"], "Belagerungszelt")
                self.say(
                    "Takt %d: schickt %d Ingenieure zum %s %d bei (%d,%d)."
                    % (tick, len(eng_ids), label, tent_nr, tent["x"], tent["y"])
                )
                actions.append("construct_siege")

        # Priority E2: Man Unmanned Tower Engines (`UT=61, 41`) & Field Siege Engines (`UT=39, 40, 59`)
        engine_labels = {
            siege.facts.BALLISTA: "Turmballiste",
            siege.facts.MANGONEL: "Turmmange",
            siege.facts.CATAPULT: "Katapult",
            siege.facts.TREBUCHET: "Tribock",
            siege.facts.BATTERING_RAM: "Rammbock",
        }
        for eng_u in sorted(live_all_engines, key=lambda u: u["nr"]):
            engine_nr = eng_u["nr"]
            if not unmanned_by_engine.get(engine_nr, False):
                continue
            crew_req = int(siege.ENGINE_CREW_REQUIRED.get(eng_u["type"], 2))
            tracked_entry = self._engine_manned_assigned.get(engine_nr)
            already = (
                (set(tracked_entry[0]) if tracked_entry is not None else set())
                | assigned_by_engine.get(engine_nr, set())
                | active_by_engine.get(engine_nr, set())
            )
            already &= eng_by_id.keys()
            need = crew_req - len(already)
            if need <= 0 or len(idle_engineers) < need:
                continue
            idle_engineers.sort(
                key=lambda e, pt=(eng_u["x"], eng_u["y"]): (
                    army.distance((e["x"], e["y"]), pt),
                    e["nr"],
                )
            )
            chosen = idle_engineers[:need]
            eng_ids = [e["nr"] for e in chosen]
            try:
                taken = self._dispatch_man_siege(eng_ids, engine_nr)
            except hands.NotStamped:
                self.halt(tick, "Der Befehl zum Besetzen einer Belagerungsmaschine")
                self.note(
                    "order",
                    tick,
                    verb="move",
                    purpose="siege",
                    units=list(eng_ids),
                    target=int(engine_nr),
                    answer="not_stamped",
                )
                return actions
            except hands.NoAnswer:
                taken = False
            else:
                self.note(
                    "order",
                    tick,
                    verb="move",
                    purpose="siege",
                    units=list(eng_ids),
                    target=int(engine_nr),
                    answer="queued" if taken else "refused",
                )
            if taken:
                eng_set = assigned_by_engine.setdefault(engine_nr, set())
                for eid in eng_ids:
                    self._engineer_assigned[eid] = ("engine", engine_nr, tick)
                    eng_set.add(eid)
                self._engine_manned_assigned[engine_nr] = (sorted(already | set(eng_ids)), tick)
                chosen_set = set(eng_ids)
                idle_engineers = [e for e in idle_engineers if e["nr"] not in chosen_set]
                label = engine_labels.get(eng_u["type"], "Belagerungsmaschine")
                self.say(
                    "Takt %d: schickt %d Ingenieure zur %s %d bei (%d,%d)."
                    % (tick, len(eng_ids), label, engine_nr, eng_u["x"], eng_u["y"])
                )
                actions.append("man_siege")

        return actions

    @staticmethod
    def ring_prices(table):
        """What the market pays, or asks, for the stone and the wood of her ring."""
        return {mason.STONE: table.get(works.STONE, 0), mason.WOOD: table.get(works.WOOD, 0)}

    def ring_sites(self, seen):
        """What her ring has to go around: [(x, y, tiles a side)] of everything of hers that stands, is ordered or has its place kept -
        but her woodcutters' huts and her quarries. Those stand where their trees and their stone are, and the ring takes these in
        as far as that is worth it (mason.WISH)."""
        sides, off = {**mason.ways.SIDE}, {self.types[growth.HUT], self.types[works.QUARRY]}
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

    def plan_ring(self, picture, seen, *, small=False):
        """Has her ring planned, beside her looks: it takes seconds."""
        m = self.roads.lay()
        cache = self.match_cache
        raw_trees = (
            cache.tree_kinds(self.hands, self.read_file, picture["tick"])
            if cache is not None
            else self.hands.tree_kinds(self.read_file)
        )
        trees = mason.ring.real_trees(raw_trees)
        x, y = self.home
        keeps, mates = picture["keeps"], [self.slot, *picture["allies"]]
        self.mason.plan(
            m,
            (x + 3, y + 7),
            self.ring_sites(seen),
            self.slot,
            mates,
            [keeps[enemy] for enemy in picture["enemies"] if enemy in keeps],
            trees,
            [keeps[mate] for mate in mates if mate in keeps],
            small=bool(small),
            rules=self._eco_rules(),
        )

    def ring_ground(self, tick):
        """The map with the ground of her ring read anew, None when the game does not answer."""
        return self.ground_anew(tick, self.mason.sides())

    def ground_anew(self, tick, sides):
        """The map with the ground between these sides read anew (roads.again), None when the game does not answer."""

        def ask(low, high):
            return self.hands.ground(self.read_file, low, high)

        try:
            if _accepts_kwarg(self.roads.again, "tick"):
                self.roads.again(sides, ask, tick=tick)
            else:
                self.roads.again(sides, ask)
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
            "Takt %d: Um ihre Burg baut sie keinen Ring: %s."
            % (
                tick,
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
        strokes = builder.strokes(m, work.men)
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
                worth=round(threat.walkers + threat.climbers),
                gold=round(work.gain),
            )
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
        because = {"stone": picture["stone"], "wood": picture["wood"], "worth": round(work.gain)}
        if "_observed_goods" not in picture and isinstance(picture.get("goods"), dict):
            picture["_observed_goods"] = dict(picture["goods"])
        self._refresh_resource_ledger(picture, tick, men=False, chest=True)
        for verb, what, send in (
            ("lay", parts, self.hands.masonry),
            ("mark", strokes, self.hands.mark_moat),
        ):
            if not what:
                continue
            tok_ring = None
            if verb == "lay":
                req_cost = mason.takes(what)
                req_wood = float(req_cost.get(mason.WOOD, 0) or 0)
                req_stone = float(req_cost.get(mason.STONE, 0) or 0)
                if req_wood > 0.0 or req_stone > 0.0:
                    tok_ring = self.ledger.reserve(
                        "ring",
                        wood=req_wood,
                        stone=req_stone,
                        allow_below_defense_chest=False,
                        label="lay_ring",
                    )
                    if tok_ring is None:
                        continue
            order = {"verb": verb, "purpose": "castle", "number": len(what), "because": because}
            try:
                taken = send(what)
            except hands.NotStamped:
                if tok_ring is not None:
                    self.ledger.release(tok_ring)
                self.note("order", tick, answer="not_stamped", **order)
                self.halt(tick, "Ein Befehl für den Ring um ihre Burg")
                return
            except hands.NoAnswer:
                if tok_ring is not None:
                    self.ledger.release(tok_ring)
                raise
            self.note("order", tick, answer="queued" if taken else "refused", **order)
            if verb == "lay":
                accepted = len(what) if taken is True else max(0, min(len(what), int(taken or 0)))
                if accepted <= 0:
                    if tok_ring is not None:
                        self.ledger.release(tok_ring)
                else:
                    spent = mason.takes(what[:accepted])
                    act_wood = float(spent.get(mason.WOOD, 0) or 0)
                    act_stone = float(spent.get(mason.STONE, 0) or 0)
                    self._deduct_materials(picture, wood=act_wood, stone=act_stone)
                    if tok_ring is not None:
                        self.ledger.commit(
                            tok_ring,
                            actual_wood=act_wood,
                            actual_stone=act_stone,
                            balance_already_deducted=True,
                        )
                        self._sync_ledger_observed_deduction(wood=act_wood, stone=act_stone)
        self.buy_stone(tick, picture, work)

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
        snap = self._refresh_resource_ledger(picture, tick, men=False, chest=True)
        spare = snap.raw_available["gold"]
        plan = self.council.strikes.planned
        strike = plan[2].more if plan and plan[2] and plan[2].men else None
        assn_price = self._unit_gold_price(army.ASSASSIN)
        if assn_price is None:
            assn_price = army.PRICE[army.ASSASSIN]
        if strike and strike.gold / max(1, strike.men * assn_price) > work.gain / max(
            1, lacks * price
        ):
            spare -= self.price_of_men("strike")
        lots = min(math.ceil(lacks / economy.LOT), int(spare // (price * economy.LOT)))
        room = layout.room(self.slots, ware, STONE_IN_A_PART)
        if room is not None:
            lots = min(lots, room // economy.LOT)
        if lots <= 0:
            return
        tok_st = self.ledger.reserve(
            "ring",
            gold=float(lots * economy.LOT * price),
            allow_below_defense_chest=False,
            label="ring_buy_stone",
        )
        if tok_st is None:
            return
        because = {"stock": picture["stone"], "gold": picture["gold"], "short": math.ceil(lacks)}
        order = {"verb": "buy", "ware": ware, "because": because, "purpose": "castle"}
        try:
            bought = self.hands.buy(ware, lots)
        except hands.NotStamped:
            self.ledger.release(tok_st)
            self.note("order", tick, answer="not_stamped", number=0, **order)
            self.halt(tick, "Ein Kauf am Markt")
            return
        except hands.NoAnswer:
            self.ledger.release(tok_st)
            raise
        pieces = bought * economy.LOT
        self.note("order", tick, answer="queued" if bought else "refused", number=pieces, **order)
        if not bought:
            self.ledger.release(tok_st)
            self.shut[ware] = tick // economy.MONTH_TICKS
            return
        spent_gold = pieces * price
        self.ledger.commit(tok_st, actual_gold=float(spent_gold), balance_already_deducted=True)
        self._sync_ledger_observed_deduction(gold=spent_gold)
        self.pays(tick, spent_gold, deducted=True, purpose="ring")
        observed_goods = picture.get("_observed_goods") or picture.get("goods") or {}
        self.awaited[ware] = (observed_goods.get(ware, 0), tick, pieces)
        self.bought[ware] = self.bought.get(ware, 0) + pieces
        self._deduct_materials(picture, gold=spent_gold)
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
        target_tax = economy.tax_level(picture, growing, rules=self.rules)
        target_rations = self.rations
        neutral_tax = self.rules.tax.neutral_level
        # Wire opening_plan target_popularity and Mind `pop_buffer` into live tax/ration floor.
        pop_floor = 0.0
        if (
            getattr(self, "opening_strategy", None) is not None
            and growing
            and picture.get("gold", 0) >= 1500
            and self.count(view, growth.GRANARY)
        ):
            op_pop = float(self.opening_strategy.get("target_popularity", 0) or 0)
            if op_pop > self.rules.top_arrivals_popularity():
                pop_floor = max(pop_floor, op_pop)
        if self.mind_pack is not None or self.mind_decision is not None:
            from ai.mind.decision import TAX_MODE_CONTRACTS

            pop_buf = (
                float(self.mind_pack.economy.pop_buffer) if self.mind_pack is not None else 55.0
            )
            pop_floor = max(pop_floor, pop_buf)
            directives = self._mind_directives()
            eco_int = self.mind_decision.economy_intent if self.mind_decision is not None else None
            tax_mode = directives.get("tax_mode") or (
                eco_int.params.get("tax_mode") if eco_int is not None else None
            )
            tax_contract = TAX_MODE_CONTRACTS.get(tax_mode) if tax_mode else None
            eco_act = eco_int.action if eco_int is not None else None
            if (
                (self.mind_pack is not None and picture["popularity"] < pop_buf)
                or tax_mode == "cut_tax_boost_pop"
                or eco_act == "stabilize_popularity"
            ):
                target_tax = min(target_tax, neutral_tax)
                ration_boost_ok = (
                    bool(tax_contract.get("ration_boost_allowed"))
                    if tax_contract is not None
                    else True
                )
                if (
                    ration_boost_ok
                    and picture["popularity"] < pop_buf - 2.0
                    and target_rations is not None
                    and target_rations < economy.DOUBLE
                ):
                    next_r = min(economy.DOUBLE, int(target_rations) + 1)
                    weeks = economy.MONTH_TICKS // economy.WEEK_TICKS
                    week_need = (
                        economy.eaten_a_month(picture["population"], next_r, rules=self.rules)
                        / weeks
                    )
                    if picture["food"] >= max(5, week_need):
                        target_rations = next_r
            elif tax_contract is not None and tax_contract.get("harvest_allowed"):
                # Honor Mind `raise_tax_harvest`: step tax UP when popularity headroom allows
                # while protecting arrival speed during growth and staying above `pop_buffer`.
                tax_change = self.rules.tax.pop_weekly
                min_keep_pop = max(
                    pop_buf,
                    float(self.rules.top_arrivals_popularity()) if growing else pop_buf,
                    pop_floor if growing else pop_buf,
                )
                harvest_floor = max(target_tax, neutral_tax)
                harvest_cap = min(
                    len(tax_change) - 1,
                    max(int(picture.get("tax_level", neutral_tax)), harvest_floor) + 2,
                )
                best_harvest = target_tax
                for cand_lvl in range(harvest_floor + 1, harvest_cap + 1):
                    after_week = (
                        picture["popularity"]
                        + picture["weekly_change_without_tax"]
                        + tax_change[cand_lvl] / hundredths
                    )
                    if after_week >= min_keep_pop:
                        best_harvest = cand_lvl
                target_tax = best_harvest
            elif not growing and target_tax > neutral_tax:
                tax_change = self.rules.tax.pop_weekly
                after_week = (
                    picture["popularity"]
                    + picture["weekly_change_without_tax"]
                    + tax_change[target_tax] / hundredths
                )
                if after_week < pop_buf:
                    target_tax = neutral_tax
        if pop_floor > 0.0 and growing and picture["popularity"] < pop_floor:
            target_tax = min(target_tax, neutral_tax)
        rules = (
            (
                "tax",
                hands.TAX,
                picture["tax_level"],
                target_tax,
                taxed,
            ),
            ("rations", hands.RATIONS, picture["rations"], target_rations, fed),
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
        # Settle pending market sales/purchases against observed goods deltas and expire stale ops
        self._settle_pending_market(tick, goods, wood_stock=picture["wood"])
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
            and army.battle.outmatched_at_home(picture, (), self._live_fight())
            and need["missing"]
            * (self._unit_gold_price(need["unit_type"]) or army.PRICE[need["unit_type"]])
            > picture["gold"] - army.GOLD_RESERVE
        ]
        # Independent stone reservations SUM cleanly via `ResourceLedger` instead of taking `max()`,
        # eliminating multi-subsystem stone overselling (ring + siege reload + barracks + bastion + blacksmith).
        ring_stone = math.ceil(self.ring_work.keep[mason.STONE]) if self.ring_work else 0
        granary_stone = int(self.keep.get(works.STONE, 0))
        stone_claims = []
        if granary_stone > 0:
            stone_claims.append(("fortification", granary_stone))
        if ring_stone > 0:
            stone_claims.append(("ring", ring_stone))
        kept_wares = dict(self.keep)
        if not short:
            # Never sell starter food before at least one food producer stands (prevents Ascension 0k pop=4 collapse).
            food_producers = sum(
                picture["buildings"].get(self.types[c], 0)
                for c in (
                    growth.APPLE_FARM,
                    works.DAIRY_FARM,
                    works.WHEAT_FARM,
                    works.BAKERY,
                    works.HUNTER,
                )
                if c in self.types
            )
            if food_producers == 0:
                for fw in works.FOOD:
                    kept_wares[fw] = max(kept_wares.get(fw, 0), int(goods.get(fw, 0)))
        tracker = getattr(self, "siege_tracker", None)
        tracked_engines = tracker.engine_types if tracker is not None else {}
        if not short and (picture.get("enemies") or tracked_engines):
            # Keep boulder-reload stone reserve (10 stone per active Catapult/Trebuchet),
            # including engines tracked across low-stone / blind observations.
            live_siege = [
                e
                for e in (picture.get("siege_engines") or ())
                if int(e.get("type", 0)) in siege.facts.SIEGE_RELOADABLE
            ]
            active_reloadable = max(len(live_siege), len(tracked_engines))
            if active_reloadable > 0 or self._siege_reload_stone_deficit(picture) > 0:
                reload_stone = max(1, active_reloadable) * siege.facts.SIEGE_RELOAD_STONE
                stone_claims.append(("siege", reload_stone))
        if not short and picture.get("enemies"):
            # Reserve stone for BT_BARRACKS once past 0k food bootstrap (gold>=150 or a workshop stands)
            # so she never dumps stone right before placing Barracks, without starving 0k Ascension starts.
            standing_shops = sum(
                picture["buildings"].get(self.types[c], 0) for c in WORKSHOPS if c in self.types
            )
            barracks_stone = 0
            if not picture["buildings"].get(siege.facts.BARRACKS_TYPE) and (
                standing_shops >= 1 or picture["gold"] >= 150
            ):
                barracks_stone = int((self.price.get(economy.BARRACKS) or {}).get("stone", 0))
                if barracks_stone > 0:
                    stone_claims.append(("economy", barracks_stone))
            if self._wants_bastion(picture, require_settled=False):
                gate_stone, tower_stone = self._bastion_stone_costs()
                has_gate = bool(picture.get("fortress_gates"))
                has_barracks = bool(picture["buildings"].get(siege.facts.BARRACKS_TYPE))
                bastion_stone = tower_stone if has_gate else (gate_stone + tower_stone)
                if picture["gold"] >= 800 or (
                    has_barracks
                    and (
                        len(self.quarries) >= 1
                        or (picture["stone"] >= gate_stone and picture["gold"] >= 300)
                    )
                ):
                    stone_claims.append(("fortification", bastion_stone))
            # On non-vanilla balances (e.g. Ascension) where Blacksmith costs 0 gold + stone/iron,
            # preserve starter iron/stone once past 0k bootstrap until weapon workshops are established.
            if (
                self._is_non_vanilla()
                and standing_shops < 3
                and (standing_shops >= 1 or picture["gold"] >= 150)
            ):
                bs_price = self.price.get(works.BLACKSMITH) or {}
                if bs_price.get("gold", 0) == 0:
                    if bs_price.get("stone", 0) > 0:
                        stone_claims.append(("economy", int(bs_price["stone"])))
                    if bs_price.get("iron", 0) > 0:
                        kept_wares[works.IRON] = max(
                            kept_wares.get(works.IRON, 0), bs_price["iron"]
                        )
        if stone_claims and not short:
            snap_trade = self._refresh_resource_ledger(picture, tick, stone_claims=stone_claims)
            kept_wares[works.STONE] = int(math.ceil(snap_trade.reserved["stone"]))
        elif not short:
            kept_wares[works.STONE] = granary_stone + ring_stone
        if (
            not short
            and picture["buildings"].get(siege.facts.BARRACKS_TYPE)
            and picture["buildings"].get(siege.facts.ARMOURY_TYPE)
            and picture.get("enemies")
        ):
            for w_res, qty in (
                (works.CROSSBOWS, 15),
                (works.LEATHER, 15),
                (works.BOWS, 10),
                (works.SWORDS, 10),
                (works.IRON_ARMOR, 10),
            ):
                kept_wares[w_res] = max(kept_wares.get(w_res, 0), qty)
        kept_wares, built_with = ({}, 0) if short else (kept_wares, self.wood_most)
        trade_directives = self._mind_directives() if not short else {}
        if not short and self.mind_pack is not None:
            food_reserve = int(self.mind_pack.economy.food_reserve_units)
            cur_food_keep = sum(kept_wares.get(fw, 0) for fw in works.FOOD)
            if food_reserve > cur_food_keep:
                kept_wares[works.FRUIT] = kept_wares.get(works.FRUIT, 0) + (
                    food_reserve - cur_food_keep
                )
            if built_with is not None:
                wood_reserve = int(
                    round(
                        float(self.mind_pack.economy.wood_reserve_months)
                        * self._live_monthly_wood_burn(picture)
                    )
                )
                built_with = max(built_with, wood_reserve)
        if not short and trade_directives:
            if trade_directives.get("food_reserve_met") is False:
                for fw in works.FOOD:
                    kept_wares[fw] = max(kept_wares.get(fw, 0), int(goods.get(fw, 0)))
            if trade_directives.get("wood_reserve_met") is False and built_with is not None:
                built_with = max(built_with, int(picture["wood"]))
        if built_with is not None and not short:
            built_with += self.shop_wood(economy.MONTH_TICKS)
        if short and self.once_for("emergency_sale", tick // economy.MONTH_TICKS):
            self.say(
                "Takt %d: Auf sie kommt ein Heer zu, und ihr Gold reicht nicht für die Abwehr (es fehlen %d "
                "Kämpfer). Sie verkauft, was im Lager liegt." % (tick, short[0]["missing"])
            )
        if not short:
            if self._recover_woodcutter_collapse(view, picture, allow_sell=True, allow_buy=False):
                return
            if self.stopped:
                return
        for ware, stock, kept in economy.surplus(
            picture, self.cost, built_with, kept_wares, rules=self._eco_rules()
        ):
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
            self._record_pending_market(ware, "sell", pieces, stock, tick)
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
        self._sync_euro_pending(tick, picture)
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
            if asked.get("ledger_cmd_id") and getattr(self, "ledger", None) is not None:
                self.ledger.settle(asked["ledger_cmd_id"])
            kind = asked["type"]
            asked_price = asked.get("price") or self._unit_gold_price(kind) or 1
            by_gold = round((asked["gold"] - gold) / asked_price)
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
        strike_pic = self.council.strike_context(latest)
        reckoned["strike"] = strikes.offer(strike_pic)
        waiting = army.strike.strength(strikes.waits(latest), latest.get("health", {}))
        reckoned["strikers_waiting"] = round(waiting)
        reckoned["strike_peasants"] = fire if strikes.first(strike_pic) else free
        reckoned["opening"] = strikes.wants_slaves(strike_pic)
        reckoned["escort"] = self.council.wants_shooters(latest)
        rested = self.council.without_diggers(latest)
        reckoned["raiders_waiting"] = self.council.raids.waits(rested)
        reckoned["diggers"] = len(self.council.diggers)
        reckoned["moat_men"] = self.ring_work.men if self.ring_work else 0
        reckoned["ditch"] = self.water.men if self.water else 0
        if free >= army.SPARE and latest["houses"]:
            gathers = army.beside(latest["home"])
            taken = {**latest["claimed"], **strikes.claims()}
            raid_offer = self.council.raids.offer(dict(rested, gathers=gathers, claimed=taken))
            if raid_offer is not None and getattr(self, "takings", None) is not None:
                r_enemy = raid_offer[0]
                mult = self.takings.yield_multiplier(r_enemy)
                if mult < 0.5 and not self.frozen:
                    raid_offer = None
            reckoned["raid"] = raid_offer
        mind_bundle = self.mind_decision
        if mind_bundle is not None:
            mil = mind_bundle.military_intent
            # Separate "may launch" from "may recruit": ONLY suppress raid/strike recruitment during
            # active home defense emergency, never during parity/FFA buildup when `commit_attack` is False.
            if mil.action in ("defend_home", "emergency_home_defense"):
                reckoned["raid"] = None
                reckoned["strike"] = None
            elif not bool(mil.params.get("recruit_reserve_met", True)):
                # Honor Mind's spare_peasant_raid_floor gate for discretionary raids without locking
                # emergency defense, home defense, or already-ready combat waves.
                reckoned["raid"] = None
        reckoned["unit_prices"] = self._live_unit_prices()
        live_fight = self._live_fight()
        self.raid_size = reckoned["raid"][2] if reckoned.get("raid") else 0
        self.open_needs = army.needs(reckoned, fight=live_fight)
        euro_mustered = 0
        if self._maybe_recruit_euro(tick, picture, free):
            if self.stopped:
                if quick:
                    if hasattr(quick, "epoch"):
                        quick.enlist(self.slot, None, epoch=self._press_epoch)
                    else:
                        quick.enlist(self.slot, None)
                return
            if not quick:
                return
            euro_mustered = getattr(self, "mustered", 0)
            spent_gold = getattr(self, "_euro_last_spent", 0)
            free = max(0, free - euro_mustered)
            fire = max(0, fire - euro_mustered)
            gold = max(0, gold - spent_gold)
            reckoned["idle_peasants"] = free
            reckoned["gold"] = gold
            reckoned["strike_peasants"] = fire if strikes.first(strike_pic) else free
            if free <= 0 and reckoned["strike_peasants"] <= 0:
                if hasattr(quick, "epoch"):
                    quick.enlist(self.slot, None, epoch=self._press_epoch)
                else:
                    quick.enlist(self.slot, None)
                return
        if self.stopped:
            if quick:
                if hasattr(quick, "epoch"):
                    quick.enlist(self.slot, None, epoch=self._press_epoch)
                else:
                    quick.enlist(self.slot, None)
            return
        wanted = (
            army.levy(reckoned, fire, fight=live_fight)
            if quick
            else army.recruit(reckoned, fight=live_fight)
        )
        n_enemies = max(1, len(picture.get("enemies") or ()))
        standing_combat = self._combat_unit_count(have) + sum(self.coming.values()) + euro_mustered
        wanted_purpose = wanted[-1].get("purpose") if wanted is not None else None
        if self.mind_pack is not None:
            if mind_bundle is not None:
                wanted = self._allocate_mind_force_plan(
                    tick=tick,
                    picture=picture,
                    reckoned=reckoned,
                    mind_bundle=mind_bundle,
                    live_fight=live_fight,
                    wanted=wanted,
                    quick=bool(quick),
                    free=free,
                    fire=fire,
                    gold=gold,
                    have=have,
                    standing_combat=standing_combat,
                    n_enemies=n_enemies,
                    open_jobs=s["open_jobs"],
                    view=view,
                )
            else:
                # Fail-closed when a declarative Mind pack is bound but Mind has not evaluated yet:
                # NEVER fall through to unbound legacy Assassin strikes for non-stealth packs!
                mil_spec = getattr(self.mind_pack, "military", None)
                ra = getattr(mil_spec, "role_affinity", None)
                pack_base_top = (
                    max(ra.as_mapping().items(), key=lambda kv: kv[1])[0]
                    if (ra is not None and hasattr(ra, "as_mapping") and ra.as_mapping())
                    else ""
                )
                if pack_base_top != "stealth_strike" and wanted is not None:
                    if wanted_purpose not in ("keep_guard", "defence", "lord_guard", "moat"):
                        self.last_mind_force_refusal = {
                            "tick": tick,
                            "role": pack_base_top or "unknown",
                            "reason": "mind_bundle_missing",
                            "gold": gold,
                            "free": free,
                        }
                        wanted = None
        elif n_enemies >= 2 and picture["buildings"].get(army.POST_TYPE) and free >= 1:
            # Legacy packless 1vMany fallback when no declarative Mind pack is bound
            frontline_units = (
                have.get(siege.facts.HORSE_ARCHER, 0)
                + have.get(army.ARAB_ARCHER, 0)
                + have.get(siege.facts.CROSSBOWMAN, 0)
                + have.get(siege.facts.ARCHER, 0)
                + have.get(army.ARAB_SWORDSMAN, 0)
                + have.get(siege.facts.SWORDSMAN, 0)
                + have.get(siege.facts.KNIGHT, 0)
                + have.get(siege.facts.MACEMAN, 0)
                + have.get(siege.facts.PIKEMAN, 0)
                + self.coming.get(siege.facts.HORSE_ARCHER, 0)
                + self.coming.get(army.ARAB_ARCHER, 0)
                + self.coming.get(army.ARAB_SWORDSMAN, 0)
            )
            coalition_override = free >= 2 and (
                (
                    wanted_purpose in ("raid", "strike")
                    and frontline_units < min(45, 15 * n_enemies)
                    and gold >= 400
                )
                or (
                    wanted_purpose == "raid"
                    and frontline_units < min(100, 30 * n_enemies)
                    and gold >= 1000
                )
                or (
                    wanted_purpose == "strike"
                    and frontline_units < min(65, 20 * n_enemies)
                    and gold >= 1500
                )
            )
            army_cap = min(240, max(_MIND_FALLBACK_ARMY_CAP, 60 * n_enemies))
            headroom = max(0, army_cap - standing_combat)
            chest_floor = max(
                army.GOLD_RESERVE,
                int(round(max(150.0, float(self._watch_chest(reckoned))))),
            )
            if standing_combat < min(120, 30 * n_enemies):
                chest_floor = min(chest_floor, 1000)
            if coalition_override and frontline_units < min(24, 8 * n_enemies):
                chest_floor = min(chest_floor, 240)
            coalition_surplus = (gold - chest_floor) >= 240 or (
                coalition_override and (gold - chest_floor) >= 80
            )
            if (wanted is None or coalition_override) and coalition_surplus and headroom >= 1:
                cur_ranged = (
                    have.get(siege.facts.HORSE_ARCHER, 0)
                    + have.get(army.ARAB_ARCHER, 0)
                    + have.get(siege.facts.CROSSBOWMAN, 0)
                )
                cur_melee = have.get(army.ARAB_SWORDSMAN, 0) + have.get(siege.facts.SWORDSMAN, 0)
                if cur_ranged <= int(cur_melee * 1.25):
                    pref_kind = (
                        siege.facts.HORSE_ARCHER
                        if self._unit_gold_price(siege.facts.HORSE_ARCHER) is not None
                        else army.ARAB_ARCHER
                    )
                else:
                    pref_kind = army.ARAB_SWORDSMAN
                unit_price = self._unit_gold_price(pref_kind)
                if unit_price is not None:
                    avail_gold = max(0, gold - chest_floor)
                    affordable_cnt = free if unit_price <= 0 else avail_gold // unit_price
                    count = min(free, affordable_cnt, army.WAVE, headroom)
                    if count >= 1:
                        target_enemy = next(iter(picture.get("enemies") or ()), 0)
                        need = {
                            "purpose": "recruiting",
                            "unit_type": pref_kind,
                            "missing": count,
                            "size": have.get(pref_kind, 0) + count,
                            "against": target_enemy,
                        }
                        wanted = (
                            (pref_kind, count, max(0, fire - free), need)
                            if quick
                            else (pref_kind, count, need)
                        )
        if wanted is None or self.stopped:
            if quick:
                if hasattr(quick, "epoch"):
                    quick.enlist(self.slot, None, epoch=self._press_epoch)
                else:
                    quick.enlist(self.slot, None)
            return
        kind, number, *leaves, need = wanted
        free = reckoned["strike_peasants"] if need["purpose"] == "strike" else free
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
        live_cost = self._unit_gold_price(kind)
        unit_cost = army.PRICE[kind] if live_cost is None else live_cost
        if quick:
            mind_floor = (
                getattr(self, "_last_mind_gold_floor", army.GOLD_RESERVE)
                if (self.mind_pack is not None and need.get("purpose") == "recruiting")
                else army.GOLD_RESERVE
            )
            price, keeps = unit_cost, max(army.GOLD_RESERVE, int(mind_floor))
            told = order, what_for
            levy_obj = hands.Levy(kind, number, price, *leaves, keeps, raised, told)
            if hasattr(quick, "epoch"):
                enlisted = quick.enlist(self.slot, levy_obj, epoch=self._press_epoch, tick=tick)
            else:
                enlisted = quick.enlist(self.slot, levy_obj)
            # the peasants it raises now are no workplace's (only when accepted for current epoch)
            if enlisted is not False:
                avail_quick = number if price <= 0 else max(0, (gold - keeps) // price)
                quick_mustered = max(0, min(number, fire - leaves[0], avail_quick))
                self.mustered = euro_mustered + quick_mustered
                self._tick_spent = getattr(self, "_tick_spent", 0) + quick_mustered * price
            return
        try:
            taken = self.hands.recruit(kind, number)
        except hands.NotStamped:
            self.halt(tick, "Der Befehl zum Anwerben")
            self.note("order", tick, answer="not_stamped", **order)
            return
        self.note("order", tick, answer="queued" if taken else "refused", **order)
        if not taken:
            self.turned_down = (kind, fire, have.get(kind, 0))
            self.say(
                "Takt %d: Das Spiel hat den Befehl zum Anwerben (%d %s) nicht angenommen."
                % (tick, number, RECRUITS[kind])
            )
            return
        cmd_id = self.pays(tick, taken * unit_cost, purpose=need["purpose"])
        self.asked = {
            "type": kind,
            "number": taken,
            "tick": tick,
            "gold": gold,
            "fire": fire,
            "price": unit_cost,
            "ledger_cmd_id": cmd_id,
        }
        self.mustered = euro_mustered + taken
        self.raises(tick, taken, kind, what_for, because)

    def _resolve_role_merc_unit(self, role, live_prices, live_fight):
        """Balance-agnostic resolver mapping an abstract Mind combat role to best available Mercenary Post unit."""
        role_candidates = {
            "stealth_strike": (army.ASSASSIN,),
            "fire_raider": (army.SLAVE,),
            "mobile_skirmish": (siege.facts.HORSE_ARCHER,),
            "ranged_dps": (army.ARAB_ARCHER, siege.facts.HORSE_ARCHER),
            "heavy_melee": (army.ARAB_SWORDSMAN,),
            "siege_breach": (army.ARAB_SWORDSMAN, siege.facts.HORSE_ARCHER, army.ARAB_ARCHER),
        }
        cands = role_candidates.get(role, (army.ARAB_ARCHER,))
        health_tbl = live_fight.get("health") or army.FIGHT["health"]
        best_kind = None
        best_score = -1.0
        for idx, kind in enumerate(cands):
            price = live_prices.get(kind)
            if price is None:
                continue
            hp = float(health_tbl.get(kind, 10000))
            eff = (hp / max(10.0, float(price))) * (1.15 if idx == 0 else 1.0)
            if eff > best_score:
                best_score = eff
                best_kind = kind
        if best_kind is None and role == "mobile_skirmish" and army.ARAB_ARCHER in live_prices:
            return army.ARAB_ARCHER
        return best_kind

    def _standing_defense_value(self, have, live_prices, live_fight):
        """Gold-equivalent combat value of live standing combat units (excluding civilians & lord)."""
        health_tbl = (live_fight or army.FIGHT).get("health") or army.FIGHT["health"]
        combat_kinds = frozenset(
            (
                *siege.facts.MELEE_UNITS,
                *siege.facts.RANGED_UNITS,
                *siege.facts.RAIDERS,
                *siege.facts.ENGINE_BUILDING_REACH.keys(),
            )
        )
        total = 0.0
        for u_kind, cnt in (have or {}).items():
            if cnt <= 0 or u_kind == army.LORD or u_kind not in combat_kinds:
                continue
            price = live_prices.get(u_kind)
            if price is None:
                price = army.PRICE.get(u_kind)
            if price is None:
                hp = float(health_tbl.get(u_kind, 10000))
                price = max(10.0, 80.0 * (hp / 20000.0))
            total += float(cnt) * float(price)
        for u_kind, cnt in (self.coming or {}).items():
            if cnt <= 0 or u_kind == army.LORD or u_kind not in combat_kinds:
                continue
            price = live_prices.get(u_kind) or army.PRICE.get(u_kind) or 60.0
            total += float(cnt) * float(price)
        return total

    def _woodcutter_hut_specs(self, picture):
        """Return `(standing_huts, pending_huts, hut_wood, hut_gold)` from live rules & picture."""
        buildings = picture.get("buildings") or {}
        types_map = getattr(self, "types", None) or {}
        hut_type = types_map.get(growth.HUT, siege.facts.HUT_TYPE)
        standing_huts = int(buildings.get(hut_type, 0))
        if standing_huts > 0:
            self._seen_huts = True
        pending_huts = (
            len(self.ordered_at(growth.HUT))
            if (hasattr(self, "ordered_at") and getattr(self, "orders", None) is not None)
            else 0
        )
        rules_obj = getattr(self, "rules", None) or corpus.VANILLA
        default_w, _, _, _, default_g = rules_obj.building_cost(siege.facts.HUT_TYPE)
        cost_map = getattr(self, "cost", None) or {}
        price_map = getattr(self, "price", None) or {}
        hut_wood = int(cost_map.get(growth.HUT, default_w))
        hut_gold = int((price_map.get(growth.HUT) or {}).get("gold", default_g))
        return standing_huts, pending_huts, max(1, hut_wood), max(0, hut_gold)

    def _is_woodcutter_collapsed(self, picture):
        """Detect post-opening zero-woodcutter collapse and compute live recovery wood/gold cost."""
        standing_huts, pending_huts, hut_wood, hut_gold = self._woodcutter_hut_specs(picture)
        wood = int(picture.get("wood", 0))
        gold = int(picture.get("gold", 0))
        tick = int(picture.get("tick", 0) or 0)
        wood_price = (self.buying or {}).get(works.WOOD) or 0
        wood_short = max(0, hut_wood - wood)
        wood_lots = math.ceil(wood_short / economy.LOT) if wood_short > 0 else 0
        recovery_gold = int(wood_lots * economy.LOT * wood_price + hut_gold)
        past_bootstrap = bool(
            getattr(self, "settled", False)
            or not getattr(self, "opening", True)
            or getattr(self, "_seen_huts", False)
            or tick >= economy.MONTH_TICKS
        )
        collapsed = past_bootstrap and standing_huts == 0 and pending_huts == 0
        info = {
            "standing_huts": standing_huts,
            "pending_huts": pending_huts,
            "hut_wood": hut_wood,
            "hut_gold": hut_gold,
            "wood": wood,
            "wood_price": wood_price,
            "wood_short": wood_short,
            "wood_lots": wood_lots,
            "recovery_gold": recovery_gold,
            "needs_liquidation": bool(
                collapsed and wood_short > 0 and wood_price > 0 and gold < recovery_gold
            ),
            "needs_wood_buy": bool(
                collapsed and wood_short > 0 and wood_price > 0 and gold >= recovery_gold
            ),
        }
        return collapsed, info

    def _eco_seed_reserve(
        self,
        picture,
        mind_bundle,
        *,
        standing_combat=0,
        open_jobs=0,
        idle_peasants=0,
    ):
        """Gold reserved for payback economy buildings & woodcutter collapse recovery.

        Only engages when live economy/market context exists (`self.buying[WOOD]` + economy
        structures/costs) so synthetic bare military unit tests never regress, and returns 0
        during emergency home defense.
        """
        if mind_bundle is not None:
            mil_action = getattr(getattr(mind_bundle, "military_intent", None), "action", "")
            if mil_action in ("defend_home", "emergency_home_defense"):
                return 0
        buying = self.buying or {}
        wood_price = buying.get(works.WOOD) or 0
        buildings = picture.get("buildings") or {}
        has_market = bool(buildings.get(economy.MARKET_TYPE))
        has_eco_context = bool(
            wood_price > 0 and (has_market or buildings.get(siege.facts.GRANARY_TYPE) or self.cost)
        )
        if not has_eco_context:
            return 0

        standing_huts, pending_huts, hut_wood, hut_gold = self._woodcutter_hut_specs(picture)
        huts = standing_huts + pending_huts
        wood = int(picture.get("wood", 0))
        active_strategy = (
            str(getattr(mind_bundle, "active_strategy", "") or "")
            if mind_bundle is not None
            else ""
        )

        # Tier A: woodcutter survival & zero-hut collapse protection
        tier_a = 0
        if huts == 0:
            # Reserve enough seed capital for 2 huts (wood buy + gold cost) so recovery never
            # stalls or gets drained by discretionary non-emergency troops.
            wood_def_2 = max(hut_wood, 2 * hut_wood - wood)
            lots_2 = math.ceil(wood_def_2 / economy.LOT)
            tier_a = int(round(lots_2 * economy.LOT * wood_price + 2 * hut_gold))
            tier_a = max(
                tier_a,
                int(round(math.ceil(hut_wood / economy.LOT) * economy.LOT * wood_price + hut_gold)),
            )
        elif huts < 3 and wood < hut_wood:
            deficit = hut_wood - wood
            lots = math.ceil(deficit / economy.LOT)
            tier_a = int(round(lots * economy.LOT * wood_price + hut_gold))

        # Tier B: idle peasant surplus with < 2 open jobs -> reserve seed capital for 1-2 payback
        # economy buildings (woodcutters / farms / workshops), scaled cleanly by active_strategy.
        tier_b = 0
        if idle_peasants >= 4 and open_jobs < 2 and standing_combat >= 6:
            farm_code = growth.APPLE_FARM if growth.APPLE_FARM in self.cost else growth.HUT
            farm_wood = int(self.cost.get(farm_code, 5))
            farm_gold = int((self.price.get(farm_code) or {}).get("gold", 0))
            shop_code = works.FLETCHER if works.FLETCHER in self.cost else farm_code
            shop_wood = int(self.cost.get(shop_code, 20))
            shop_gold = int((self.price.get(shop_code) or {}).get("gold", 100))
            n_shops = 2 if (idle_peasants >= 10 and open_jobs == 0) else 1
            wood_deficit = max(0, (farm_wood + n_shops * shop_wood) - wood)
            wood_buy_cost = math.ceil(wood_deficit / economy.LOT) * economy.LOT * wood_price
            raw_eco_cost = float(wood_buy_cost + farm_gold + n_shops * shop_gold)
            if active_strategy == "eco.growth_first":
                strat_mult, strat_cap = 1.35, 450
            elif active_strategy == "mil.raid_race":
                strat_mult, strat_cap = (0.65, 240) if huts >= 3 else (0.95, 320)
            elif active_strategy == "mil.turtle_then_strike":
                strat_mult, strat_cap = 1.00, 360
            else:
                strat_mult, strat_cap = 1.00, 360
            surplus_scale = 1.0 if idle_peasants >= 10 else 0.75
            if self.mind_pack is not None:
                wp_bias = float(self.mind_pack.economy.weapon_prod_vs_merc_bias)
                strat_mult *= 0.75 + 0.50 * wp_bias
                strat_cap = int(round(strat_cap * (0.75 + 0.50 * wp_bias)))
            tier_b = min(strat_cap, int(round(raw_eco_cost * strat_mult * surplus_scale)))

        return max(tier_a, tier_b)

    def _recover_woodcutter_collapse(self, view, picture, *, allow_sell=True, allow_buy=True):
        """Recover from zero-woodcutter collapse by liquidating safe surplus goods and buying
        wood to rebuild a woodcutter hut (even when normal `gold_to_spare` is negative)."""
        if self.stopped or self.hands is None:
            return False
        collapsed, info = self._is_woodcutter_collapsed(picture)
        if not collapsed or info["wood_short"] <= 0 or info["wood_price"] <= 0:
            return False
        buildings = picture.get("buildings") or {}
        if not buildings.get(economy.MARKET_TYPE):
            return False
        tick = int(view.get("tick", picture.get("tick", 0)))
        month = tick // economy.MONTH_TICKS
        self._settle_pending_market(
            tick, picture.get("goods") or {}, wood_stock=picture.get("wood")
        )
        acted = False

        # Step 1: Liquidate non-essential stockpile surplus in safe priority order ONLY until we
        # can afford buying the wood lot(s) + hut gold cost.
        if allow_sell and info["needs_liquidation"]:
            goods = dict(picture.get("goods") or {})
            ring = math.ceil(self.ring_work.keep[mason.STONE]) if self.ring_work else 0
            live_siege = [
                e
                for e in (picture.get("siege_engines") or ())
                if int(e.get("type", 0)) in siege.facts.SIEGE_RELOADABLE
            ]
            tracker_obj = getattr(self, "siege_tracker", None)
            tracked_cnt = len(tracker_obj.engine_types) if tracker_obj is not None else 0
            active_siege = max(len(live_siege), tracked_cnt)
            keep_stone = max(
                int((getattr(self, "keep", None) or {}).get(works.STONE, 0)),
                ring + active_siege * siege.facts.SIEGE_RELOAD_STONE,
            )
            liquidation_order = (
                works.PITCH,
                works.IRON,
                works.ALE,
                works.HOPS,
                works.FLOUR,
                works.WHEAT,
                works.STONE,
                works.BOWS,
                works.SPEARS,
                works.MACES,
                works.PIKES,
                works.CROSSBOWS,
                works.SWORDS,
                works.LEATHER,
                works.IRON_ARMOR,
            )
            gold_now = float(picture.get("gold", 0))
            target_gold = float(info["recovery_gold"])
            est_raised = 0.0
            for ware in liquidation_order:
                if gold_now + est_raised >= target_gold:
                    break
                stock = int(corpus.schema.goods_get(goods, ware, 0))
                if stock <= 0 or self.sold.get(ware) == stock:
                    continue
                pieces = economy.lot(stock)
                if pieces <= 0:
                    continue
                if ware == works.STONE and (stock - pieces) < keep_stone:
                    continue
                because = {
                    "stock": stock,
                    "kept": keep_stone if ware == works.STONE else 0,
                    "gold": int(gold_now),
                }
                order = {
                    "verb": "sell",
                    "ware": ware,
                    "number": pieces,
                    "because": because,
                    "purpose": "wood",
                }
                try:
                    taken = self.hands.sell(ware)
                except hands.NotStamped:
                    self.note("order", tick, answer="not_stamped", **order)
                    self.halt(tick, "Ein Verkauf am Markt")
                    return acted
                self.note("order", tick, answer="queued" if taken else "refused", **order)
                if not taken:
                    continue
                acted = True
                self._record_pending_market(ware, "sell", pieces, stock, tick)
                sell_unit = (self.prices or {}).get(ware) or self.rules.sell_unit_price(ware) or 1
                est_raised += pieces * float(sell_unit)
                if self.once_for("wood_collapse_sell", (ware, month)):
                    w_name = WARES.get(ware, (str(ware), str(ware)))[1]
                    self.say(
                        "Takt %d: Notverkauf von %d %s am Markt (keine Holzfällerhütte, %d Gold) "
                        "für den Wiederaufbau der Holzwirtschaft."
                        % (tick, pieces, w_name, int(gold_now))
                    )
            # Survival fallback: if protected liquidation still could not cover `recovery_gold`
            # and stone remains in stock, sell stone below `keep_stone` rather than starving with
            # zero woodcutters forever.
            if gold_now + est_raised < target_gold:
                stone_stock = int(corpus.schema.goods_get(goods, works.STONE, 0))
                if stone_stock > 0 and self.sold.get(works.STONE) != stone_stock:
                    pieces = economy.lot(stone_stock)
                    if pieces > 0:
                        because = {
                            "stock": stone_stock,
                            "kept": 0,
                            "gold": int(gold_now),
                            "survival_fallback": True,
                        }
                        order = {
                            "verb": "sell",
                            "ware": works.STONE,
                            "number": pieces,
                            "because": because,
                            "purpose": "wood",
                        }
                        try:
                            taken = self.hands.sell(works.STONE)
                        except hands.NotStamped:
                            self.note("order", tick, answer="not_stamped", **order)
                            self.halt(tick, "Ein Verkauf am Markt")
                            return acted
                        self.note(
                            "order",
                            tick,
                            answer="queued" if taken else "refused",
                            **order,
                        )
                        if taken:
                            acted = True
                            self._record_pending_market(
                                works.STONE, "sell", pieces, stone_stock, tick
                            )
                            sell_unit = (
                                (self.prices or {}).get(works.STONE)
                                or self.rules.sell_unit_price(works.STONE)
                                or 1
                            )
                            est_raised += pieces * float(sell_unit)
                            if self.once_for("wood_collapse_sell_stone_survival", month):
                                self.say(
                                    "Takt %d: Überlebens-Notverkauf von %d Stein unter "
                                    "Belagerungsreserve (keine Holzfällerhütte, %d Gold) für den "
                                    "Wiederaufbau der Holzwirtschaft."
                                    % (tick, pieces, int(gold_now))
                                )

        # Step 2: Buy the minimum wood lot(s) needed to rebuild a woodcutter hut as soon as gold
        # covers it (even when regular `gold_to_spare` is blocked by reserve/chest floors).
        if (
            allow_buy
            and info["needs_wood_buy"]
            and works.WOOD not in self.awaited
            and self.shut.get(works.WOOD) != month
        ):
            wood_price = info["wood_price"]
            gold_avail = max(0, int(picture.get("gold", 0)) - info["hut_gold"])
            lots = min(info["wood_lots"], int(gold_avail // (wood_price * economy.LOT)))
            room = (
                layout.room(self.slots, works.WOOD, WOOD_IN_A_PART)
                if self.slots is not None
                else None
            )
            if room is not None:
                lots = min(lots, room // economy.LOT)
            if lots > 0:
                stock_before = int(picture.get("wood", 0))
                because = {
                    "short": info["wood_short"],
                    "gold": int(picture.get("gold", 0)),
                    "stock": stock_before,
                }
                order = {
                    "verb": "buy",
                    "ware": works.WOOD,
                    "because": because,
                    "purpose": "wood",
                }
                try:
                    bought = self.hands.buy(works.WOOD, lots)
                except hands.NotStamped:
                    self.note("order", tick, answer="not_stamped", number=0, **order)
                    self.halt(tick, "Ein Kauf am Markt")
                    return acted
                pieces = bought * economy.LOT
                self.note(
                    "order",
                    tick,
                    answer="queued" if bought else "refused",
                    number=pieces,
                    **order,
                )
                if not bought:
                    self.shut[works.WOOD] = month
                else:
                    acted = True
                    self.awaited[works.WOOD] = (stock_before, tick, pieces)
                    self.bought_at = (stock_before + self.held_back, self.given(tick), pieces)
                    self.bought[works.WOOD] = self.bought.get(works.WOOD, 0) + pieces
                    self._record_pending_market(
                        works.WOOD, "buy", pieces, stock_before + self.held_back, tick
                    )
                    self.pays(tick, pieces * wood_price, deducted=True)
                    self._deduct_materials(picture, gold=pieces * wood_price)
                    self._sync_ledger_observed_deduction(gold=pieces * wood_price)
                    self.say(
                        "Takt %d: Notkauf von %d Holz am Markt (%g Gold das Stück) für eine neue "
                        "Holzfällerhütte." % (tick, pieces, wood_price)
                    )
        return acted

    def _mind_army_cap(
        self,
        *,
        n_enemies,
        gold,
        income_per_tick=0.0,
        is_strike_replacement=False,
        standing_army_value=0,
    ):
        """Scale Mind recruiting cap smoothly with peak treasury (`max(start_gold_seen, peak_gold_seen, gold)`)
        & income while keeping the 64-unit 1v1 baseline at low gold (<=2000g) and preventing
        10k starts or late-game 10k eco booms from collapsing as treasury is spent on troops."""
        n_e = max(1, int(n_enemies))
        start_gold = max(
            int(getattr(self, "_start_gold_seen", 0) or 0),
            int(getattr(self, "_opening_start_gold", 0) or 0),
            int(getattr(self, "_peak_gold_seen", 0) or 0),
        )
        effective_wealth = max(start_gold, int(gold) + max(0, int(standing_army_value)))
        excess_gold = max(0, effective_wealth - 2000)
        gold_bonus = min(136, excess_gold // 75)
        monthly_income = max(0.0, float(income_per_tick)) * economy.MONTH_TICKS
        income_bonus = min(40, int(max(0.0, monthly_income - 400.0) // 40.0))
        scaled_1v1 = min(220, _MIND_FALLBACK_ARMY_CAP + gold_bonus + income_bonus)
        army_cap = min(240, max(scaled_1v1, 60 * n_e))
        if is_strike_replacement:
            army_cap = min(240, max(army_cap, 96 * n_e))
        return army_cap

    def _open_workplace_rates(self, view, picture):
        """Per-slot marginal gold/tick output of open workplaces for `strike.weigh_peasant_allocation`."""
        if view is None or self.slot is None:
            return ()
        try:
            waiting_map = growth.waiting(view, self.slot, self.types)
        except (KeyError, TypeError, ValueError):
            return ()
        if not waiting_map:
            return ()
        chains = self.active_chains()
        worths = {ware: self.value(ware) or 0.0 for ware in chains}
        worths.update(self.dear(picture, worths))
        best_code = {}
        for ware, chain in chains.items():
            for code in chain:
                best_code[code] = max(best_code.get(code, 0.0), float(worths[ware]))
        rates = []
        for code, cnt in waiting_map.items():
            per_tick = best_code.get(code, 0.0) / float(economy.MONTH_TICKS)
            if per_tick > 0.0 and cnt > 0:
                rates.extend([per_tick] * int(cnt))
        return rates

    def _allocate_mind_force_plan(
        self,
        *,
        tick,
        picture,
        reckoned,
        mind_bundle,
        live_fight,
        wanted,
        quick,
        free,
        fire,
        gold,
        have,
        standing_combat,
        n_enemies,
        open_jobs=0,
        view=None,
    ):
        """Single fail-closed Mind ForcePlan allocator (replaces legacy `mind_role_override` & 55/45 clones).

        - Preserves immediate home-defense needs (`keep_guard`, `defence`, `lord_guard`, `moat`).
        - Uses ONE peasant pool (`strike_peasants` when strike/commit is requested, closing Gate A)
          and ONE deficit-based reserve floor (`chest_floor` net of live standing defenders),
          failing closed (`None` + refusal note) instead of silently falling back to legacy
          Assassins for non-stealth personalities (closing Gate B).
        - Selects the role with the largest share deficit against `pack.military.role_affinity`
          boosted by `mind_bundle.military_intent.params["primary_role"]` so every personality
          diverges cleanly across 1v1, 2v2, and FFA.
        """
        mil = mind_bundle.military_intent
        mil_action = mil.action
        active_strategy = str(getattr(mind_bundle, "active_strategy", "") or "")
        wanted_purpose = wanted[-1].get("purpose") if wanted is not None else None
        is_emergency = mil_action in ("defend_home", "emergency_home_defense")
        self._last_mind_gold_floor = army.GOLD_RESERVE

        # 1. Immediate defensive/survival needs always retain priority (except during Mind emergency)
        if wanted is not None and wanted_purpose in ("keep_guard", "defence", "lord_guard", "moat"):
            return wanted

        # 2. Compute normalized target role shares from pack affinity + live Mind primary_role
        mil_spec = getattr(self.mind_pack, "military", None)
        ra = getattr(mil_spec, "role_affinity", None)
        raw_shares = dict(ra.as_mapping()) if (ra is not None and hasattr(ra, "as_mapping")) else {}
        primary_role = str(mil.params.get("primary_role", "") or "")
        if primary_role:
            raw_shares[primary_role] = raw_shares.get(primary_role, 0.0) + 1.0
        total_w = sum(max(0.0, float(v)) for v in raw_shares.values())
        role_shares = (
            {k: max(0.0, float(v)) / total_w for k, v in raw_shares.items()}
            if total_w > 0.0
            else {"ranged_dps": 1.0}
        )
        pack_base_top = (
            max(ra.as_mapping().items(), key=lambda kv: kv[1])[0]
            if (ra is not None and hasattr(ra, "as_mapping") and ra.as_mapping())
            else primary_role
        )
        is_stealth_pack = pack_base_top == "stealth_strike"

        # Stealth-primary packs (e.g. SamurAI) keep native stealth strike/raid planning when present
        if is_stealth_pack and wanted is not None:
            return wanted

        # Non-stealth packs NEVER fall through to legacy stealth Assassin strike orders!
        # Preserve fire-raider slave raids ONLY when pack affinity actually values fire_raider.
        if (
            wanted is not None
            and wanted_purpose == "raid"
            and (
                float(ra.as_mapping().get("fire_raider", 0.0)) >= 0.35
                if (ra is not None and hasattr(ra, "as_mapping"))
                else False
            )
            and not is_emergency
        ):
            return wanted

        def _refuse(role_name, reason):
            self.last_mind_force_refusal = {
                "tick": tick,
                "role": role_name,
                "reason": reason,
                "gold": gold,
                "free": free,
            }
            month = tick // economy.MONTH_TICKS
            if self.once_for("mind_force_refusal", (role_name, reason, month)):
                self.say(
                    "Takt %d: Mind-Kraftplan (%s) zurückgestellt (%s; Gold %d, freie Bauern %d)."
                    % (tick, role_name, reason, gold, free)
                )
            return None

        if not picture["buildings"].get(army.POST_TYPE):
            return _refuse(primary_role or pack_base_top, "no_merc_post")

        # 3. Single unified peasant pool (closes Gate A: strike/commit uses strike_peasants, not just free!)
        is_strike_replacement = wanted is not None and wanted_purpose == "strike"
        want_offensive = (
            is_strike_replacement
            or mil_action == "launch_strike"
            or mil_action.startswith(("focused_strike:", "multi_front_strike:"))
            or bool(mil.params.get("commit_attack", False))
        )
        peasant_pool = (
            max(free, int(reckoned.get("strike_peasants", free)))
            if (want_offensive or is_emergency)
            else free
        )
        if peasant_pool < 1:
            return _refuse(primary_role or pack_base_top, "no_peasants")

        # 3b. Honor Mind `recruit_reserve_met` for discretionary non-urgent buildup when workplaces
        # still need peasants or the campfire cushion is thin — NEVER starving emergency defense,
        # strike replacements, or parity military buildup with abundant idle peasants (`open_jobs==0`).
        recruit_reserve_met = bool(mil.params.get("recruit_reserve_met", True))
        enemy_visible_combat = sum(
            int(v or 0)
            for k, v in (picture.get("enemy_units") or {}).items()
            if k not in (army.LORD,)
        )
        at_or_behind_parity = enemy_visible_combat > 0 and standing_combat <= enemy_visible_combat
        if (
            not is_emergency
            and not is_strike_replacement
            and not want_offensive
            and not recruit_reserve_met
            and not at_or_behind_parity
            and standing_combat >= 6
            and (open_jobs > 0 or free <= min(4, int(mil.params.get("effective_recruit_floor", 4))))
            and (mil_action.startswith("hold_and_prepare") or mil_action.startswith("fallback_"))
        ):
            return _refuse(primary_role or pack_base_top, "recruit_reserve_unmet")

        # 4. Deficit-based military budget & unified army cap.
        # Share ONE single-subtraction definition of uncovered home-defense deficit between
        # `MindEngine` and `_allocate_mind_force_plan` so Mind and Hand never contradict each
        # other at parity AND standing defense is never subtracted twice:
        # - Real `MindEngine` bundle (`"uncovered_threat_gold"` in `mil.params`): use Mind's exact
        #   single-subtraction `uncovered_threat_gold` directly.
        # - Stub bundle explicitly asserting `defence_chest_met=True` with no active home threats:
        #   treat uncovered deficit as 0.0 (honors Mind's green light without double subtraction).
        # - Otherwise: fall back to `self._watch_chest(reckoned)` directly (zero double subtraction).
        live_prices = reckoned.get("unit_prices") or self._live_unit_prices()
        if "uncovered_threat_gold" in mil.params:
            net_deficit = max(0.0, float(mil.params["uncovered_threat_gold"]))
        elif (
            bool(mil.params.get("defence_chest_met", False))
            and not any((picture.get("approaching") or {}).values())
            and not (picture.get("threats") or {}).get(self.slot)
        ):
            net_deficit = 0.0
        else:
            raw_watch = max(0.0, float(self._watch_chest(reckoned)))
            # When a stub bundle omits Mind's `uncovered_threat_gold` and `reckoned` supplies
            # raw enemy army counts without `home_kinds`, `army.watch_chest` only credits
            # `ARAB_SWORDSMAN` (`at_home`). Credit uncounted non-swordsman standing defenders
            # ONCE without double-subtracting!
            has_raw_enemy_kinds = bool(
                reckoned.get("field_most")
                or reckoned.get("defence_kinds")
                or reckoned.get("field_kinds")
            )
            if raw_watch > 0.0 and has_raw_enemy_kinds and not reckoned.get("home_kinds"):
                non_sw_have = {
                    k: c
                    for k, c in (have or {}).items()
                    if k != army.ARAB_SWORDSMAN and c and c > 0
                }
                non_sw_val = self._standing_defense_value(non_sw_have, live_prices, live_fight)
                net_deficit = max(0.0, raw_watch - non_sw_val)
            else:
                net_deficit = raw_watch
        raw_threat_chest = max(150.0, net_deficit)
        cov = float(getattr(mil_spec, "defence_chest_coverage", 1.0)) if mil_spec else 1.0
        if active_strategy == "mil.turtle_then_strike":
            cov *= 1.15
        elif active_strategy == "mil.raid_race":
            cov *= 0.90
        if is_emergency:
            chest_floor = army.GOLD_RESERVE
        elif standing_combat >= 6:
            chest_floor = max(army.GOLD_RESERVE, int(round(cov * net_deficit)))
        else:
            chest_floor = max(
                army.GOLD_RESERVE,
                int(round(min(raw_threat_chest, cov * max(150.0, net_deficit)))),
            )
        if n_enemies >= 2 and standing_combat < min(120, 30 * n_enemies):
            chest_floor = min(chest_floor, 1000)

        eco_reserve = (
            0
            if is_emergency
            else self._eco_seed_reserve(
                picture,
                mind_bundle,
                standing_combat=standing_combat,
                open_jobs=open_jobs,
                idle_peasants=free,
            )
        )
        total_floor = chest_floor + eco_reserve
        self._last_mind_gold_floor = army.GOLD_RESERVE if is_emergency else total_floor

        # Separate "may launch" from "may recruit": NEVER deadlock recruitment when not in an
        # uncovered `build_defence_chest` posture, when standing defenders already cover threats,
        # or when treasury comfortably exceeds `total_floor` + unit price (e.g. 10k gold vs 80g shortfall).
        min_unit_price = min((int(p) for p in live_prices.values() if p and p > 0), default=80)
        can_mass = (mil_action != "build_defence_chest") or (
            standing_combat >= 6 and (net_deficit <= 0.0 or gold >= (total_floor + min_unit_price))
        )
        if not (is_emergency or can_mass or is_strike_replacement):
            return _refuse(primary_role or pack_base_top, f"posture:{mil_action}")

        # Scale army cap smoothly with treasury, income, enemy count & strike replacements
        # (64 baseline at <=2k 1v1 -> 160-220 at high gold / 10k starts; up to 240 in 1vMany).
        inc_per_tick = float((picture.get("means") or {}).get("income", 0.0) or 0.0)
        if inc_per_tick <= 0.0:
            inc_per_tick = float(self.income() or 0.0)
        if int(gold) > int(getattr(self, "_peak_gold_seen", 0) or 0):
            self._peak_gold_seen = int(gold)
        army_cap = self._mind_army_cap(
            n_enemies=n_enemies,
            gold=gold,
            income_per_tick=inc_per_tick,
            is_strike_replacement=is_strike_replacement,
        )
        headroom = max(0, army_cap - standing_combat)
        if headroom < 1:
            return _refuse(primary_role or pack_base_top, "army_cap_reached")

        # 5. Choose target role by largest composition deficit (or defender role in emergency)
        siege_engine_count = sum(
            have.get(k, 0)
            for k in (
                siege.facts.CATAPULT,
                siege.facts.TREBUCHET,
                siege.facts.BATTERING_RAM,
                siege.facts.SIEGE_TOWER,
                siege.facts.BALLISTA,
                siege.facts.MANGONEL,
                siege.facts.FIRE_BALLISTA,
            )
        )
        role_unit_counts = {
            "stealth_strike": have.get(army.ASSASSIN, 0) + self.coming.get(army.ASSASSIN, 0),
            "fire_raider": have.get(army.SLAVE, 0) + self.coming.get(army.SLAVE, 0),
            "mobile_skirmish": have.get(siege.facts.HORSE_ARCHER, 0)
            + self.coming.get(siege.facts.HORSE_ARCHER, 0),
            "ranged_dps": have.get(army.ARAB_ARCHER, 0)
            + have.get(siege.facts.CROSSBOWMAN, 0)
            + have.get(siege.facts.ARCHER, 0)
            + self.coming.get(army.ARAB_ARCHER, 0),
            "heavy_melee": have.get(army.ARAB_SWORDSMAN, 0)
            + have.get(siege.facts.SWORDSMAN, 0)
            + have.get(siege.facts.KNIGHT, 0)
            + have.get(siege.facts.MACEMAN, 0)
            + have.get(siege.facts.PIKEMAN, 0)
            + self.coming.get(army.ARAB_SWORDSMAN, 0),
            # Track actual siege engines + engineers here rather than double-counting Arab Swordsmen!
            "siege_breach": siege_engine_count * 3
            + have.get(siege.facts.ENGINEER, 0)
            + self.coming.get(siege.facts.ENGINEER, 0),
        }
        if is_emergency:
            sw_price = live_prices.get(army.ARAB_SWORDSMAN)
            target_role = (
                "heavy_melee"
                if (
                    sw_price is not None
                    and (sw_price <= 0 or (gold - army.GOLD_RESERVE) >= sw_price)
                )
                else "ranged_dps"
            )
        else:
            # Early army (< 16 combat units): honor Mind's dynamic counter-pick `primary_role` directly
            # so every personality establishes its signature opener; once >= 16 units, balance full role_shares.
            if (
                not is_strike_replacement
                and standing_combat < 16
                and primary_role
                and (is_stealth_pack or primary_role != "stealth_strike")
            ):
                target_role = primary_role
            else:
                denom = max(1, sum(role_unit_counts.values()))
                # Non-stealth packs exclude stealth_strike from deficit recruitment
                eligible_roles = [
                    r
                    for r, w in role_shares.items()
                    if w > 0.0 and (is_stealth_pack or r != "stealth_strike")
                ] or [primary_role or "ranged_dps"]
                target_role = max(
                    eligible_roles,
                    key=lambda r: (
                        role_shares.get(r, 0.0) - (role_unit_counts.get(r, 0) / denom),
                        1.0 if r == primary_role else 0.0,
                        role_shares.get(r, 0.0),
                    ),
                )

        # Siege engines & engineers are built by `manage_siege_production()`; when Mercenary Post
        # recruits for `siege_breach`, build a combined-arms escort (ranged cover + swordsmen screen).
        merc_role = target_role
        if target_role == "siege_breach":
            ranged_have = role_unit_counts["ranged_dps"] + role_unit_counts["mobile_skirmish"]
            melee_have = role_unit_counts["heavy_melee"]
            merc_role = (
                "ranged_dps" if ranged_have < max(6, int(melee_have * 0.8)) else "heavy_melee"
            )

        pref_kind = self._resolve_role_merc_unit(merc_role, live_prices, live_fight)
        if pref_kind is None:
            return _refuse(target_role, "no_trainable_unit")
        unit_price = live_prices.get(pref_kind)
        if unit_price is None:
            return _refuse(target_role, "missing_price")
        # Weigh discretionary peasant diversion against ranked open-workplace yield when open jobs
        # exist and campfire peasants are scarce (never blocking emergency defense or initial garrison).
        if (
            not is_emergency
            and not is_strike_replacement
            and open_jobs > 0
            and standing_combat >= 6
            and fire <= open_jobs + 1
            and gold < 1500
        ):
            open_rates = self._open_workplace_rates(view, picture)
            if open_rates:
                tpp = army.ticks_per_peasant(picture.get("popularity", 50.0), rules=self.rules)
                enemies_for_val = list(picture.get("enemies") or ())
                tak_mult = (
                    self.takings.yield_multiplier(enemies_for_val[0])
                    if (getattr(self, "takings", None) is not None and enemies_for_val)
                    else 1.0
                )
                mil_vpt = (
                    (float(unit_price) / float(army.strike.aims.PAYS_BACK))
                    * (1.35 if want_offensive else 0.90)
                    * tak_mult
                )
                alloc = army.strike.weigh_peasant_allocation(
                    [
                        {
                            "name": target_role,
                            "value_per_tick": mil_vpt,
                            "unit_type": pref_kind,
                            "unit_gold_cost": unit_price,
                            "urgent": is_emergency,
                        }
                    ],
                    open_workplace_rates=open_rates,
                    open_jobs=open_jobs,
                    ticks_per_peasant=tpp,
                    castle_wants_gold=True,
                    rules=self.rules,
                )
                if alloc.choice == "work":
                    return _refuse(target_role, "peasant_opportunity_cost")
        # Never spend the last recovery gold on discretionary non-emergency troops during
        # zero-woodcutter collapse when economy context is live!
        if not is_emergency and eco_reserve > 0:
            collapsed_now, col_info = self._is_woodcutter_collapsed(picture)
            if (
                collapsed_now
                and col_info["wood_short"] > 0
                and gold < (total_floor + max(unit_price, col_info["recovery_gold"]))
            ):
                return _refuse(target_role, "eco_collapse_recovery")
        avail_after_chest = max(0, gold - chest_floor)
        if unit_price > 0 and avail_after_chest < unit_price:
            return _refuse(target_role, "defence_chest_reserve")
        avail_gold = max(0, gold - total_floor)
        affordable_cnt = peasant_pool if unit_price <= 0 else avail_gold // unit_price
        count = min(peasant_pool, affordable_cnt, army.WAVE, headroom)
        if count < 1:
            return _refuse(
                target_role,
                "eco_seed_reserve" if eco_reserve > 0 else "defence_chest_reserve",
            )

        team_int = getattr(mind_bundle, "team_intent", None)
        jt = team_int.params.get("joint_target") if team_int is not None else None
        enemies_list = list(picture.get("enemies") or ())
        target_enemy = jt if jt in enemies_list else (enemies_list[0] if enemies_list else 0)
        need = {
            "purpose": "recruiting",
            "unit_type": pref_kind,
            "missing": count,
            "size": have.get(pref_kind, 0) + count,
            "against": target_enemy,
        }
        leaves = max(0, fire - peasant_pool)
        return (pref_kind, count, leaves, need) if quick else (pref_kind, count, need)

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
            unit_cost = (
                getattr(one.levy, "price", None) or self._unit_gold_price(kind) or army.PRICE[kind]
            )
            self.pays(one.tick, one.number * unit_cost, deducted=(one.tick < tick))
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

    def _reconcile_garrison_state(self, tick, picture):
        """Reconcile `garrison_orders` and `_garrison_targets` against live standing own
        fortifications, live own units, and transit timers so destroyed fortifications or
        expired/dead assignments immediately release soldiers back to field combat."""
        is_blind = bool(picture.get("blind"))
        positions = picture.get("positions") or {}

        if self._garrison_targets:
            stale_targets = [
                nr
                for nr, (_dest, since) in self._garrison_targets.items()
                if tick < since
                or (tick - since) >= economy.MONTH_TICKS
                or (not is_blind and nr not in positions)
            ]
            for nr in stale_targets:
                del self._garrison_targets[nr]

        if is_blind:
            return

        fort_gates = picture.get("fortress_gates") or []
        fort_towers = picture.get("fortress_towers") or []
        attached_towers = [t for t in fort_towers if t.get("attached") is True]
        has_any_fort = bool(fort_gates or attached_towers)

        if not has_any_fort:
            if self.garrison_orders or self.last_garrison_sig is not None or self._garrison_targets:
                self.garrison_orders = []
                self.last_garrison_sig = None
                self._garrison_targets.clear()
            return

        live_gate_ids = {b["id"] for b in fort_gates if b.get("id") is not None}
        live_tower_ids = {b["id"] for b in attached_towers if b.get("id") is not None}
        live_fort_ids = live_gate_ids | live_tower_ids
        fort_footprints = {
            b["id"]: frozenset(fortress.building_footprint(b["tile"], b["type"]))
            for b in (*fort_gates, *attached_towers)
            if b.get("id") is not None and "tile" in b and "type" in b
        }
        army_block = picture.get("army") or {}
        live_units = (
            set(positions)
            | set(army_block.get("ranged") or ())
            | set(army_block.get("melee") or ())
        )

        kept_orders = []
        dropped_units = set()
        changed = False
        for g_order in self.garrison_orders or ():
            bid = g_order.building_id
            if g_order.role == "gatehouse_guard":
                fort_alive = bid in live_gate_ids
            elif g_order.role == "tower_garrison":
                fort_alive = bid in live_tower_ids
            elif bid is not None:
                fort_alive = bid in live_fort_ids
            else:
                fort_alive = has_any_fort
            if not fort_alive:
                dropped_units.update(g_order.unit_ids)
                changed = True
                continue
            dest = tuple(g_order.destination)
            fp = fort_footprints.get(bid, ())
            kept_ids = []
            for nr in g_order.unit_ids:
                if nr not in live_units:
                    dropped_units.add(nr)
                    changed = True
                    continue
                pos = positions.get(nr)
                on_site = pos is not None and (army.distance(pos, dest) <= 2 or tuple(pos) in fp)
                if nr in self._garrison_targets or on_site:
                    kept_ids.append(nr)
                else:
                    dropped_units.add(nr)
                    changed = True
            if kept_ids:
                kept_tuple = tuple(kept_ids)
                if kept_tuple == g_order.unit_ids:
                    kept_orders.append(g_order)
                else:
                    kept_orders.append(dataclasses.replace(g_order, unit_ids=kept_tuple))
            else:
                changed = True

        if changed:
            self.garrison_orders = kept_orders
            self.last_garrison_sig = None
            for nr in dropped_units:
                self._garrison_targets.pop(nr, None)

    def lead(self, view, picture):
        """Her fighters: what her council decides for this picture (ai/brain/army.py), handed to the game in one go. An
        order goes out once; one that could not be handed over is taken back, so that the next picture brings it
        again. She says how she plays when that changes."""
        if self.stopped:
            return
        tick = view["tick"]
        self.led, self.pictured = tick, picture
        tel = getattr(self, "_seat_telemetry", None)
        if tel is not None:
            tel["last_decision_tick"] = int(tick)
            obs_t = picture.get("_obs_tick")
            if obs_t is not None:
                tel["last_obs_tick"] = int(obs_t)
                tel["snapshot_age"] = max(0, int(tick) - int(obs_t))
        self._reconcile_garrison_state(tick, picture)
        mind_dec = self.mind_decision
        garrisoned_ids = frozenset(
            nr for g_order in (self.garrison_orders or ()) for nr in g_order.unit_ids
        ) | frozenset(self._garrison_targets.keys())
        mind_extras = {}
        camp_st_pre = getattr(self.council, "_campaign_state", None)
        council_lord_finish_locked = bool(
            hasattr(self.council, "_is_lord_finish_locked")
            and self.council._is_lord_finish_locked(picture)
        )
        if mind_dec is not None:
            directives = self._mind_directives(mind_dec)
            mil = mind_dec.military_intent
            mil_params = getattr(mil, "params", None) or {}
            active_strategy = str(
                directives.get("active_strategy") or getattr(mind_dec, "active_strategy", "") or ""
            )
            active_ace = directives.get("active_ace", getattr(mind_dec, "active_ace", None))
            home_crisis_preempted = bool(directives.get("home_crisis_preempted", False))
            assault_active = bool(
                directives.get("assault_active", False)
                or (
                    camp_st_pre is not None
                    and camp_st_pre.mode == "assault"
                    and bool(camp_st_pre.unit_ids)
                )
            )
            lord_finish_active = bool(
                directives.get("lord_finish_active", False) or council_lord_finish_locked
            )
            recall_mode = str(directives.get("recall_mode") or "none")
            recall_units_needed = int(directives.get("recall_units_needed", 0) or 0)
            deployment_ready = directives.get("deployment_ready")
            home_collapse = bool(mil_params.get("home_collapse", False) or recall_mode == "full")
            raw_emergency = (
                mil.action in ("defend_home", "emergency_home_defense")
                or bool(mil_params.get("home_crisis_active", False))
                or home_crisis_preempted
            )
            # Partial recall during an active assault or an active Lord-finish lock NEVER
            # aborts the entire campaign unless home keep faces genuine collapse (`recall_mode == "full"`).
            if lord_finish_active and not home_collapse:
                emergency = False
            elif recall_mode == "partial" and assault_active and not home_collapse:
                emergency = False
            else:
                emergency = raw_emergency
            mind_extras["mind_decision"] = mind_dec
            mind_extras["mind_emergency_defense"] = emergency
            mind_extras["home_crisis"] = emergency
            mind_extras["home_crisis_preempted"] = home_crisis_preempted
            mind_extras["active_strategy"] = active_strategy
            if active_ace is not None:
                mind_extras["active_ace"] = active_ace
            mind_extras["assault_active"] = assault_active
            mind_extras["lord_finish_active"] = lord_finish_active
            mind_extras["recall_mode"] = recall_mode
            mind_extras["recall_units_needed"] = recall_units_needed
            if deployment_ready is not None:
                mind_extras["deployment_ready"] = bool(deployment_ready)
            if home_collapse:
                mind_extras["home_collapse"] = True
            mind_extras["military_action"] = str(mil.action or "")
            squad_fronts = int(
                directives.get("squad_fronts", mil_params.get("squad_fronts", 1)) or 1
            )
            if str(mil.action or "").startswith("multi_front_strike:"):
                squad_fronts = max(2, squad_fronts)
            mind_extras["squad_fronts"] = squad_fronts
            lord_order = str(directives.get("lord_order", mil_params.get("lord_order", "")) or "")
            if lord_order:
                mind_extras["lord_order"] = lord_order
            if self.mind_pack is not None:
                mind_extras["lord_sortie_min_hp_frac"] = float(
                    self.mind_pack.military.lord_sortie_min_hp_frac
                )
            if emergency:
                mind_extras["campaign_assault_enabled"] = False
                mind_extras["campaign_harass_enabled"] = False
                mind_extras["commit_attack"] = False
            elif self.mind_pack is not None:
                explicit_commit = directives.get("commit_attack", mil_params.get("commit_attack"))
                is_explicit_harass = str(mil.action or "").startswith(
                    ("harass", "raid", "skirmish")
                ) or bool(mil_params.get("harass_authorized"))
                is_defensive_hold = not lord_finish_active and (
                    _is_mind_hold(mil.action)
                    or (explicit_commit is False and not is_explicit_harass)
                )
                is_commit_action = mil.action == "launch_strike" or str(
                    mil.action or ""
                ).startswith(("focused_strike:", "multi_front_strike:"))
                if lord_finish_active:
                    effective_commit = True
                elif explicit_commit is False:
                    effective_commit = False
                elif explicit_commit is True:
                    effective_commit = not _is_mind_hold(mil.action)
                else:
                    effective_commit = is_commit_action
                mind_extras["commit_attack"] = effective_commit
                if lord_finish_active:
                    mind_extras["campaign_assault_enabled"] = True
                # AIPackV2.military.risk_quantile is downside conservatism (0.25 aggressive ..
                # 0.90 cautious). Convert to strike.py risk appetite (0.0 cautious .. 1.0
                # aggressive) and nudge by active_strategy.
                pack_risk_q = max(
                    0.0, min(1.0, float(getattr(self.mind_pack.military, "risk_quantile", 0.5)))
                )
                strat_risk_nudge = (
                    0.08
                    if active_strategy == "mil.raid_race"
                    else (-0.08 if active_strategy == "mil.turtle_then_strike" else 0.0)
                )
                mind_extras["risk_quantile"] = max(
                    0.0, min(1.0, (1.0 - pack_risk_q) + strat_risk_nudge)
                )
                strat_mass_delta = (
                    -2
                    if active_strategy == "mil.raid_race"
                    else (
                        2
                        if active_strategy == "eco.growth_first"
                        else (4 if active_strategy == "mil.turtle_then_strike" else 0)
                    )
                )
                mass_thr = max(10, int(round(12 + 12 * pack_risk_q)) + strat_mass_delta)
                if effective_commit:
                    mind_extras["campaign_min_army"] = mass_thr
                elif _is_mind_hold(mil.action):
                    mind_extras["campaign_min_army"] = max(mass_thr + 6, 20)
                else:
                    mind_extras["campaign_min_army"] = mass_thr
                if is_defensive_hold:
                    # Astra P0 #5: Defensive holds & `commit_attack=False` veto offensive
                    # harassment BEFORE `Council.decide()` (taking precedence over `mil.raid_race`).
                    mind_extras["campaign_harass_enabled"] = False
                elif active_strategy == "mil.raid_race":
                    mind_extras["campaign_harass_enabled"] = True
                elif active_strategy == "mil.turtle_then_strike":
                    mind_extras["campaign_harass_enabled"] = False
                elif active_strategy == "eco.growth_first":
                    standing_ranged = len((picture.get("army") or {}).get("ranged") or ())
                    ra = getattr(self.mind_pack.military, "role_affinity", None)
                    mob_aff = float(getattr(ra, "mobile_skirmish", 0.0)) if ra is not None else 0.0
                    ra_total = (
                        sum(
                            float(getattr(ra, r_name, 0.0))
                            for r_name in (
                                "stealth_strike",
                                "fire_raider",
                                "ranged_dps",
                                "heavy_melee",
                                "siege_breach",
                                "mobile_skirmish",
                            )
                        )
                        if ra is not None
                        else 0.0
                    )
                    mob_share = (mob_aff / ra_total) if ra_total > 0.0 else mob_aff
                    if standing_ranged < 12 and mob_share < 0.25:
                        mind_extras["campaign_harass_enabled"] = False
            else:
                explicit_commit = directives.get("commit_attack", mil_params.get("commit_attack"))
                is_explicit_harass = str(mil.action or "").startswith(
                    ("harass", "raid", "skirmish")
                ) or bool(mil_params.get("harass_authorized"))
                is_defensive_hold = not lord_finish_active and (
                    _is_mind_hold(mil.action)
                    or (explicit_commit is False and not is_explicit_harass)
                )
                is_commit_action = mil.action == "launch_strike" or str(
                    mil.action or ""
                ).startswith(("focused_strike:", "multi_front_strike:"))
                if lord_finish_active:
                    mind_extras["commit_attack"] = True
                    mind_extras["campaign_assault_enabled"] = True
                elif explicit_commit is False:
                    mind_extras["commit_attack"] = False
                elif explicit_commit is True:
                    mind_extras["commit_attack"] = not _is_mind_hold(mil.action)
                else:
                    mind_extras["commit_attack"] = is_commit_action
                if is_defensive_hold:
                    mind_extras["campaign_harass_enabled"] = False
            team_int = getattr(mind_dec, "team_intent", None)
            if team_int is not None:
                team_act = str(team_int.action or "")
                mind_extras["team_action"] = team_act
                jt = directives.get("joint_target", team_int.params.get("joint_target"))
                if jt is not None:
                    mind_extras["joint_target"] = int(jt)
                if (
                    team_act == "defend_ally"
                    and not self.council.campaign_out
                    and not lord_finish_active
                ):
                    ally_threats = any(
                        bool((picture.get("threats") or {}).get(a))
                        for a in (picture.get("allies") or ())
                    )
                    if ally_threats:
                        mind_extras["campaign_assault_enabled"] = False
                        mind_extras["campaign_harass_enabled"] = False
            if self.mind_pack is not None and getattr(self.mind_pack, "team", None) is not None:
                mind_extras["ally_defense_priority"] = float(
                    self.mind_pack.team.ally_defense_priority
                )
        elif council_lord_finish_locked:
            mind_extras["lord_finish_active"] = True
            mind_extras["assault_active"] = True
            mind_extras["campaign_assault_enabled"] = True
            mind_extras["commit_attack"] = True
        # 2v2 shared campaign targets: read active allied campaigns on our team bucket cleanly
        # (mirroring how `self.fronts` shares assassin plans) and feed `joint_target`!
        allies_list = picture.get("allies") or ()
        keeps_map = picture.get("keeps") or {}
        enemies_set = set(picture.get("enemies") or ())
        if allies_list and getattr(self, "campaigns", None):
            ally_camps = [
                (place, info)
                for place, info in self.campaigns.items()
                if place != self.slot
                and place in allies_list
                and isinstance(info, dict)
                and info.get("target") in keeps_map
                and info.get("target") in enemies_set
                and 0 <= (tick - int(info.get("tick", tick))) <= economy.MONTH_TICKS
            ]
            if ally_camps:
                mind_extras["ally_campaign_targets"] = {
                    place: int(info["target"]) for place, info in ally_camps
                }
                if "joint_target" not in mind_extras:
                    best_ally_camp = max(
                        ally_camps,
                        key=lambda item: (
                            1 if item[1].get("mode") == "assault" else 0,
                            int(item[1].get("size", 0)),
                            -int(item[1]["target"]),
                        ),
                    )
                    mind_extras["joint_target"] = int(best_ally_camp[1]["target"])
        if (
            "catapult_range" not in picture
            and getattr(self, "rules", None) is not None
            and siege.facts.CATAPULT in self.rules.unit_range
        ):
            mind_extras["catapult_range"] = int(self.rules.unit_range[siege.facts.CATAPULT])
        sync_storm_on = self._wants_sync_storm()
        if getattr(self.council, "strikes", None) is not None:
            self.council.strikes.sync_storm = sync_storm_on
        if sync_storm_on:
            mind_extras["sync_storm"] = True
        live_fight = self._live_fight()
        if "enemy_walls" not in picture and getattr(self, "_enemy_walls_cache", None):
            raw_ew_cache = self._enemy_walls_cache
            cached_walls = (
                dict(raw_ew_cache[1])
                if (
                    isinstance(raw_ew_cache, tuple)
                    and len(raw_ew_cache) == 2
                    and isinstance(raw_ew_cache[1], dict)
                )
                else (dict(raw_ew_cache) if isinstance(raw_ew_cache, dict) else {})
            )
            if cached_walls:
                mind_extras["enemy_walls"] = {
                    slot: [{"nr": None, "type": 73, "x": wx, "y": wy, "hp": 1} for wx, wy in tiles]
                    for slot, tiles in cached_walls.items()
                }
                mind_extras["enemy_wall_tiles"] = {
                    slot: list(tiles) for slot, tiles in cached_walls.items()
                }
        # Routine hold/defensive_hold NEVER disables campaign_enabled while lord_finish_active
        # unless home_collapse / recall_mode == "full".
        eff_campaign_enabled = picture.get("campaign_enabled", True)
        if mind_extras.get("lord_finish_active") and not mind_extras.get("home_collapse"):
            eff_campaign_enabled = True
        picture = dict(
            picture,
            campaign_enabled=eff_campaign_enabled,
            fight=live_fight,
            rules=self.rules,
            garrisoned_units=garrisoned_ids,
            **mind_extras,
        )
        # Council.decide() owns multi-front allocation (`secondary_front_units`,
        # `explicit_target_units`, canonical `because["place"]` with `"front"`/`"role"`).
        orders = self.council.decide(picture)
        self.multi_front_assignments = dict(
            getattr(self.council, "multi_front_assignments", None) or {}
        )
        orders = self._apply_worker_harass(tick, picture, orders)

        # Wire Wave 11A `ai/brain/riders.py` (`self.riders`) on idle/available Horse Archers
        # NOT already committed to emergency home defense, garrison, primary/secondary fronts,
        # or active sorties/help/escort/strikes.
        # Astra P0: Defensive hold (`_is_mind_hold` or explicit `commit_attack=False` without an
        # authorized harass/raid action) & `home_crisis` strictly VETO offensive rider attacks,
        # permitting only homeward withdrawal if previously assigned riders are still far out.
        owned_rider_ids = set()
        riders_ctrl = getattr(self, "riders", None)
        home_crisis = bool(
            picture.get("mind_emergency_defense")
            or picture.get("home_crisis")
            or picture.get("military_action") in ("defend_home", "emergency_home_defense")
            or getattr(self.council, "held", False)
            or (
                bool((picture.get("threats") or {}).get(self.slot))
                and army.battle.outmatched_at_home(picture, (), live_fight)
            )
        )
        mil_action_now = str(picture.get("military_action") or "")
        explicit_harass_action = (
            mil_action_now.startswith(("harass", "raid", "skirmish"))
            or bool(picture.get("active_harassment"))
            or bool(
                self.mind_decision is not None
                and (getattr(self.mind_decision.military_intent, "params", None) or {}).get(
                    "harass_authorized"
                )
            )
        )
        mind_hold_veto = bool(
            _is_mind_hold(mil_action_now)
            or (picture.get("commit_attack") is False and not explicit_harass_action)
        )
        riders_disabled = (
            home_crisis
            or mind_hold_veto
            or picture.get("blind")
            or picture.get("campaign_enabled") is False
            or picture.get("campaign_harass_enabled") is False
        )
        if riders_ctrl is not None:
            if riders_disabled:
                prev_assigned_riders = set(getattr(riders_ctrl, "assigned", ()))
                rider_tuples, owned_rider_ids = riders_ctrl.decide(
                    picture,
                    (),
                    rules=self.rules,
                    fight=live_fight,
                    takings_book=getattr(self, "takings", None),
                    home_crisis=True,
                    tick=tick,
                )
                # Allow homeward withdrawal ONLY if previously assigned riders are still far out
                if (
                    prev_assigned_riders
                    and not picture.get("blind")
                    and picture.get("home") is not None
                ):
                    positions_r = picture.get("positions") or {}
                    ranged_live = set((picture.get("army") or {}).get("ranged") or ())
                    already_ord = {int(u) for o in orders for u in (o.get("units") or ())} | set(
                        garrisoned_ids
                    )
                    home_pt = tuple(picture["home"])
                    withdraw_ids = sorted(
                        nr
                        for nr in prev_assigned_riders
                        if nr in ranged_live
                        and nr not in already_ord
                        and nr in positions_r
                        and army.distance(positions_r[nr], home_pt) > 20
                    )
                    if withdraw_ids:
                        orders.append(
                            {
                                "mode": "guard",
                                "verb": "move",
                                "units": withdraw_ids,
                                "to": home_pt,
                                "because": {
                                    "reason": "guard_home",
                                    "place": self.slot,
                                    "role": "riders_retreat",
                                },
                            }
                        )
            else:
                committed_elsewhere = (
                    set(garrisoned_ids)
                    | set(getattr(self.council, "campaign_out", ()))
                    | set(getattr(self.council, "secondary_front_units", ()))
                    | set(getattr(getattr(self.council, "strikes", None), "out", ()))
                    | set(getattr(getattr(self.council, "escort", None), "out", ()))
                    | set(getattr(self.council, "by_lord", ()))
                    | set(getattr(self.council, "marks", ()))
                    | {
                        nr
                        for o in getattr(self.council, "outings", ())
                        for nr in o.get("units", ())
                    }
                    | set((getattr(self.council, "helpers", None) or {}).get("units", ()))
                    | {
                        nr
                        for o in orders
                        if o.get("mode") in ("defend", "help")
                        for nr in (o.get("units") or ())
                    }
                )
                kinds_map = picture.get("kinds") or {}
                ranged_pool = (picture.get("army") or {}).get("ranged") or ()
                available_riders = [
                    nr
                    for nr in ranged_pool
                    if kinds_map.get(nr) == riders.RIDER and nr not in committed_elsewhere
                ]
                rider_tuples, owned_rider_ids = riders_ctrl.decide(
                    picture,
                    available_riders,
                    rules=self.rules,
                    fight=live_fight,
                    takings_book=getattr(self, "takings", None),
                    home_crisis=False,
                    tick=tick,
                )
            if owned_rider_ids:
                # Strip owned riders from Council's non-urgent guard orders so Council doesn't
                # pull skirmishing/holding-fire Horse Archers back to the keep.
                stripped_guard = []
                filtered_orders = []
                for o in orders:
                    if o.get("mode") == "guard":
                        kept_u = [nr for nr in (o.get("units") or ()) if nr not in owned_rider_ids]
                        dropped_u = [nr for nr in (o.get("units") or ()) if nr in owned_rider_ids]
                        if dropped_u:
                            stripped_guard.extend(dropped_u)
                        if kept_u:
                            filtered_orders.append(dict(o, units=kept_u))
                    else:
                        filtered_orders.append(o)
                if stripped_guard:
                    self.council.forget(stripped_guard)
                orders = filtered_orders
                for u_ids, verb, target, bec in rider_tuples:
                    bec_dict = dict(bec)
                    if "place" not in bec_dict and "against" in bec_dict:
                        bec_dict["place"] = bec_dict["against"]
                    raw_reason = str(bec_dict.get("reason") or "")
                    if raw_reason not in army.REASONS:
                        if raw_reason:
                            bec_dict["role"] = raw_reason
                        bec_dict["reason"] = "campaign_harass"
                    bec_dict.setdefault("role", "riders")
                    if verb == "move":
                        orders.append(
                            {
                                "mode": "strike",
                                "verb": "move",
                                "units": list(u_ids),
                                "to": target,
                                "because": bec_dict,
                            }
                        )
                    elif verb == "attack":
                        orders.append(
                            {
                                "mode": "strike",
                                "verb": "attack",
                                "units": list(u_ids),
                                "target": int(target),
                                "because": bec_dict,
                            }
                        )
        # Opus Blocker #2: Balance-agnostic melee-threat kite/retreat safety net for ALL active
        # harass-mode Horse Archers (6-12+ campaign harass, secondary front, or tracked worker-hunt)
        # whenever not in home crisis / hold, complementing `army.py`'s harass branch!
        if not riders_disabled and not picture.get("blind") and picture.get("hostile"):
            kinds_map = picture.get("kinds") or {}
            positions_h = picture.get("positions") or {}
            ranged_live = set((picture.get("army") or {}).get("ranged") or ())
            camp_st_h = getattr(self.council, "_campaign_state", None)
            already_kiting_or_def = {
                int(u)
                for o in orders
                if o.get("mode") in ("defend", "help")
                or (o.get("because") or {}).get("role") in ("riders_kite", "riders_retreat")
                for u in (o.get("units") or ())
            }
            harass_ha_ids = set()
            if camp_st_h is not None and camp_st_h.mode == "harass":
                harass_ha_ids.update(getattr(self.council, "campaign_out", ()))
            harass_ha_ids.update(getattr(self.council, "secondary_front_units", ()))
            harass_ha_ids.update(getattr(self, "_worker_hunt_targets", {}).keys())
            for o in orders:
                bec_o = o.get("because") or {}
                if bec_o.get("reason") == "campaign_harass" or bec_o.get("role") == "worker_hunt":
                    harass_ha_ids.update(int(u) for u in (o.get("units") or ()))
            harass_ha_ids = {
                int(nr)
                for nr in harass_ha_ids
                if nr in ranged_live
                and nr in positions_h
                and nr not in garrisoned_ids
                and nr not in owned_rider_ids
                and nr not in already_kiting_or_def
                and kinds_map.get(nr) == riders.RIDER
            }
            if harass_ha_ids:
                bal_h = riders.resolve_rider_balance(
                    rules=self.rules, fight=live_fight, picture=picture
                )
                e_slots_h = riders._extract_allowed_enemies(picture, None)
                _prey_h, shooters_h, melee_h = riders._collect_prey_and_threats(
                    picture, e_slots_h, bal_h, rules=self.rules
                )
                if melee_h:
                    keeps_h = picture.get("keeps") or {}
                    home_h = tuple(picture["home"]) if picture.get("home") is not None else None
                    blocked_h = frozenset(
                        (int(t[0]), int(t[1])) for t in (picture.get("blocked") or ())
                    )
                    ground_h = picture.get("ground")
                    fb_enemy = (
                        camp_st_h.target
                        if (camp_st_h is not None and camp_st_h.target in keeps_h)
                        else (
                            min(e_slots_h)
                            if e_slots_h
                            else (
                                (picture.get("enemies") or (self.slot,))[0]
                                if picture.get("enemies")
                                else self.slot
                            )
                        )
                    )
                    fb_keep_raw = keeps_h.get(fb_enemy)
                    fb_keep = (
                        (int(fb_keep_raw[0]), int(fb_keep_raw[1]))
                        if fb_keep_raw is not None
                        else None
                    )
                    kite_by_dest: dict[tuple[int, int], list[int]] = {}
                    for nr in sorted(harass_ha_ids):
                        rpos = (int(positions_h[nr][0]), int(positions_h[nr][1]))
                        if any(riders._dist(rpos, m.pos) <= m.danger_radius for m in melee_h):
                            safe_t = riders._pick_retreat_tile(
                                rpos,
                                shooters_h,
                                melee_h,
                                home_h,
                                fb_keep,
                                bal_h,
                                blocked_h,
                                ground_h,
                            )
                            if safe_t != rpos:
                                kite_by_dest.setdefault(safe_t, []).append(nr)
                    if kite_by_dest:
                        kiting_set = {nr for grp in kite_by_dest.values() for nr in grp}
                        pruned_orders = []
                        for o in orders:
                            if o.get("mode") in ("defend", "help"):
                                pruned_orders.append(o)
                                continue
                            rem_u = [u for u in (o.get("units") or ()) if int(u) not in kiting_set]
                            if rem_u:
                                pruned_orders.append(dict(o, units=rem_u))
                        orders = pruned_orders
                        for nr in kiting_set:
                            self.council.given.pop(nr, None)
                        owned_rider_ids.update(kiting_set)
                        for dest, u_ids in sorted(kite_by_dest.items()):
                            orders.append(
                                {
                                    "mode": "strike",
                                    "verb": "move",
                                    "units": sorted(u_ids),
                                    "to": dest,
                                    "because": {
                                        "place": int(fb_enemy),
                                        "role": "riders_kite",
                                        "reason": "campaign_harass",
                                    },
                                }
                            )
        self._owned_rider_ids = set(owned_rider_ids)

        # Opus Blocker #1 + #3: Multi-look worker-hunt persistence, live active-range gating,
        # standoff movement for out-of-range workers, and automatic retargeting!
        # Persists `shooter_nr -> worker_nr` across looks when Council deduplicates unchanged
        # orders so `focus_fire_ranged` NEVER steals active worker-hunters onto enemy fighters,
        # NEVER freezes a squad on an out-of-range worker (switching to in-range exposed workers
        # or marching to standoff range, then firing once inside active range!), and immediately
        # retargets when the tracked worker dies!
        wh_targets = getattr(self, "_worker_hunt_targets", None)
        if wh_targets is None:
            wh_targets = self._worker_hunt_targets = {}
        wh_slots = getattr(self, "_worker_hunt_slots", None)
        if wh_slots is None:
            wh_slots = self._worker_hunt_slots = {}
        wh_mode = getattr(self, "_worker_hunt_mode", None)
        if wh_mode is None:
            wh_mode = self._worker_hunt_mode = {}
        wh_dest = getattr(self, "_worker_hunt_dest", None)
        if wh_dest is None:
            wh_dest = self._worker_hunt_dest = {}
        wh_leg = getattr(self, "_worker_hunt_leg", None)
        if wh_leg is None:
            wh_leg = self._worker_hunt_leg = {}
        wh_spot = getattr(self, "_worker_hunt_spot", None)
        if wh_spot is None:
            wh_spot = self._worker_hunt_spot = {}
        wh_woven = getattr(self, "_worker_hunt_woven_final", None)
        if wh_woven is None:
            wh_woven = self._worker_hunt_woven_final = set()
        wh_stall = getattr(self, "_worker_hunt_idle_stall", None)
        if wh_stall is None:
            wh_stall = self._worker_hunt_idle_stall = {}
        pending_wh = getattr(self, "_pending_worker_hunt", None) or {}
        if (
            home_crisis
            or mind_hold_veto
            or picture.get("campaign_enabled") is False
            or picture.get("campaign_harass_enabled") is False
        ):
            wh_targets.clear()
            wh_slots.clear()
            wh_mode.clear()
            wh_dest.clear()
            wh_leg.clear()
            wh_spot.clear()
            wh_woven.clear()
            wh_stall.clear()
        elif not picture.get("blind"):
            ew_map = picture.get("enemy_workers") or {}
            living_combat = set((picture.get("army") or {}).get("ranged") or ()) | set(
                (picture.get("army") or {}).get("melee") or ()
            )
            for o in orders:
                bec_o = o.get("because") or {}
                tgt_o = o.get("target")
                is_wh_attack = (
                    o.get("verb") == "attack"
                    and tgt_o is not None
                    and (
                        int(tgt_o) in ew_map
                        or bec_o.get("role") == "worker_hunt"
                        or bool(bec_o.get("worker_hunt"))
                    )
                )
                is_wh_move = o.get("verb") == "move" and (
                    bec_o.get("role") == "worker_hunt" or bool(bec_o.get("worker_hunt"))
                )
                if is_wh_attack:
                    w_id = int(tgt_o)
                    w_slot = bec_o.get("place", bec_o.get("against"))
                    if w_slot is None and isinstance(ew_map.get(w_id), dict):
                        w_slot = ew_map[w_id].get("owner")
                    for u in o.get("units") or ():
                        ui = int(u)
                        wh_targets[ui] = w_id
                        wh_mode[ui] = "attack"
                        wh_dest.pop(ui, None)
                        wh_leg.pop(ui, None)
                        wh_spot.pop(ui, None)
                        wh_woven.discard(ui)
                        wh_stall.pop(ui, None)
                        if w_slot is not None:
                            wh_slots[ui] = int(w_slot)
                elif is_wh_move:
                    dest_o = o.get("to")
                    dest_t = (int(dest_o[0]), int(dest_o[1])) if dest_o is not None else None
                    slot_o = bec_o.get("place", bec_o.get("against"))
                    for u in o.get("units") or ():
                        ui = int(u)
                        p_info = pending_wh.get(ui)
                        if p_info is not None:
                            w_id, w_slot, p_dest = p_info
                            wh_targets[ui] = int(w_id)
                            wh_slots[ui] = int(w_slot)
                            wh_mode[ui] = "move"
                            wh_dest[ui] = p_dest
                            wh_leg[ui] = p_dest
                            wh_spot.pop(ui, None)
                            wh_woven.discard(ui)
                        elif slot_o is not None and ui in wh_targets:
                            wh_slots[ui] = int(slot_o)
                            wh_mode[ui] = "move"
                            if dest_t is not None:
                                wh_dest[ui] = dest_t
                                wh_leg[ui] = dest_t
                                wh_spot.pop(ui, None)
                                wh_woven.discard(ui)
                else:
                    for u in o.get("units") or ():
                        ui = int(u)
                        wh_targets.pop(ui, None)
                        wh_slots.pop(ui, None)
                        wh_mode.pop(ui, None)
                        wh_dest.pop(ui, None)
                        wh_leg.pop(ui, None)
                        wh_spot.pop(ui, None)
                        wh_woven.discard(ui)
                        wh_stall.pop(ui, None)
            ordered_now = {int(u) for o in orders for u in (o.get("units") or ())}
            positions_rt = picture.get("positions") or {}
            keeps_rt_chk = picture.get("keeps") or {}
            lord_tiles_rt_chk = picture.get("lord_tiles") or {}
            guard_grid_chk = (
                self._build_guard_grid(
                    picture.get("hostile"), picture.get("hostile_kinds"), cell=10
                )
                if (wh_targets and ew_map)
                else None
            )
            retarget_by_slot: dict[int | None, list[int]] = {}
            arrived_attacks: dict[tuple[int, int], list[int]] = {}
            out_of_range_units: dict[int | None, list[int]] = {}
            for nr, tracked_w in list(wh_targets.items()):
                if nr not in living_combat or nr in garrisoned_ids:
                    wh_targets.pop(nr, None)
                    wh_slots.pop(nr, None)
                    wh_mode.pop(nr, None)
                    wh_dest.pop(nr, None)
                    wh_leg.pop(nr, None)
                    wh_spot.pop(nr, None)
                    wh_woven.discard(nr)
                    wh_stall.pop(nr, None)
                    continue
                if nr in ordered_now or nr in owned_rider_ids:
                    continue
                if tracked_w in ew_map:
                    w_info = ew_map.get(tracked_w)
                    raw_wpos = w_info.get("pos") if isinstance(w_info, dict) else None
                    u_pos = positions_rt.get(nr)
                    if raw_wpos is not None and len(raw_wpos) >= 2 and u_pos is not None:
                        w_pos = (int(raw_wpos[0]), int(raw_wpos[1]))
                        w_slot_chk = wh_slots.get(nr)
                        if w_slot_chk is None and isinstance(w_info, dict):
                            w_slot_chk = w_info.get("owner")
                        e_keep_chk = (
                            keeps_rt_chk.get(w_slot_chk) if w_slot_chk is not None else None
                        )
                        e_lord_chk = (
                            lord_tiles_rt_chk.get(w_slot_chk) if w_slot_chk is not None else None
                        )
                        worker_guarded = (
                            (e_keep_chk is not None and army.distance(w_pos, e_keep_chk) <= 10)
                            or (e_lord_chk is not None and army.distance(w_pos, e_lord_chk) <= 10)
                            or (
                                guard_grid_chk is not None
                                and self._has_nearby_guard(
                                    w_pos, guard_grid_chk, radius=10, cell=10
                                )
                            )
                        )
                        u_reach = self._worker_hunt_reach(
                            picture, units=(nr,), live_fight=live_fight
                        )
                        # OpenSHC `acquireShootTarget.cpp:109` uses squared Euclidean distance!
                        if not worker_guarded and self._euclid(u_pos, w_pos) <= u_reach:
                            if wh_mode.get(nr) == "move":
                                if w_slot_chk is not None:
                                    arrived_attacks.setdefault(
                                        (int(tracked_w), int(w_slot_chk)), []
                                    ).append(nr)
                        else:
                            # Worker became guarded, walked out of Euclidean range, or unit is marching
                            out_of_range_units.setdefault(wh_slots.get(nr), []).append(nr)
                    continue
                # Tracked worker died (absent from living enemy_workers): clear & schedule retarget!
                prev_slot = wh_slots.pop(nr, None)
                wh_targets.pop(nr, None)
                wh_mode.pop(nr, None)
                wh_dest.pop(nr, None)
                wh_leg.pop(nr, None)
                wh_spot.pop(nr, None)
                wh_woven.discard(nr)
                wh_stall.pop(nr, None)
                retarget_by_slot.setdefault(prev_slot, []).append(nr)

            camp_st_rt = getattr(self.council, "_campaign_state", None)
            # 1) Units that were marching to standoff and just entered active range -> ATTACK NOW!
            for (w_id, w_slot), u_list in sorted(arrived_attacks.items()):
                sorted_u = sorted(u_list)
                orders.append(
                    {
                        "mode": "strike",
                        "verb": "attack",
                        "units": sorted_u,
                        "target": int(w_id),
                        "because": {
                            "reason": "campaign_harass",
                            "place": int(w_slot),
                            "role": "worker_hunt",
                            "worker_hunt": True,
                        },
                    }
                )
                for nr in sorted_u:
                    wh_targets[nr] = int(w_id)
                    wh_slots[nr] = int(w_slot)
                    wh_mode[nr] = "attack"
                    wh_dest.pop(nr, None)
                    wh_leg.pop(nr, None)
                    wh_spot.pop(nr, None)
                    wh_woven.discard(nr)
                    wh_stall.pop(nr, None)
                if camp_st_rt is not None and (set(sorted_u) & camp_st_rt.unit_ids):
                    camp_st_rt.last_progress_tick = int(tick)

            # 2) Out-of-range/guarded tracked units & dead-target units: prefer exposed in-range
            #    workers, otherwise march to active standoff range (NEVER issue frozen out-of-range
            #    attack!), and forget stale Council patrol orders when no exposed workers remain!
            need_resolve = bool(retarget_by_slot or out_of_range_units)
            if need_resolve and picture.get("home") is not None:
                guard_grid_rt = (
                    guard_grid_chk
                    if guard_grid_chk is not None
                    else (
                        self._build_guard_grid(
                            picture.get("hostile"), picture.get("hostile_kinds"), cell=10
                        )
                        if ew_map
                        else {}
                    )
                )
                home_rt = tuple(picture["home"])
                keeps_rt = picture.get("keeps") or {}
                eligible_rt = [e for e in (picture.get("enemies") or ()) if e in keeps_rt]
                exposed_cache_rt: dict[int, list] = {}

                def _exposed_for(slot_id):
                    if slot_id not in exposed_cache_rt:
                        exposed_cache_rt[slot_id] = self._unprotected_workers_for(
                            picture, slot_id, guard_grid=guard_grid_rt
                        )
                    return exposed_cache_rt[slot_id]

                all_resolve_groups = [("dead", sp, ul) for sp, ul in retarget_by_slot.items()] + [
                    ("oor", sp, ul) for sp, ul in out_of_range_units.items()
                ]
                for kind_r, slot_pref, u_list in all_resolve_groups:
                    if not ew_map:
                        self._forget_worker_hunt(u_list)
                        self.council.forget(u_list)
                        continue
                    located_u = [positions_rt[u] for u in u_list if u in positions_rt]
                    sq_center = (
                        (
                            round(sum(pt[0] for pt in located_u) / len(located_u)),
                            round(sum(pt[1] for pt in located_u) / len(located_u)),
                        )
                        if located_u
                        else home_rt
                    )
                    sq_reach = self._worker_hunt_reach(picture, units=u_list, live_fight=live_fight)
                    cands_rt = []
                    if slot_pref is not None and slot_pref in keeps_rt:
                        for _dh, w_nr, w_pos in _exposed_for(slot_pref):
                            d_sq = self._euclid(w_pos, sq_center)
                            cands_rt.append(
                                (0 if d_sq <= sq_reach else 1, d_sq, w_nr, slot_pref, w_pos)
                            )
                    if not cands_rt:
                        for e_slot in eligible_rt:
                            for _dh, w_nr, w_pos in _exposed_for(e_slot):
                                d_sq = self._euclid(w_pos, sq_center)
                                cands_rt.append(
                                    (0 if d_sq <= sq_reach else 1, d_sq, w_nr, e_slot, w_pos)
                                )
                    if not cands_rt:
                        # No exposed workers left on the map -> release BOTH worker-hunt tracking
                        # AND stale Council patrol memory so focus_fire & Council resume immediately!
                        self._forget_worker_hunt(u_list)
                        self.council.forget(u_list)
                        continue
                    cands_rt.sort()
                    _in_rng_flag, _d_sq, next_w_nr, next_owner, next_w_pos = cands_rt[0]
                    in_rng_u = []
                    move_u = []
                    for nr in sorted(u_list):
                        u_pos = positions_rt.get(nr)
                        u_reach = self._worker_hunt_reach(
                            picture, units=(nr,), live_fight=live_fight
                        )
                        if u_pos is None or self._euclid(u_pos, next_w_pos) <= u_reach:
                            in_rng_u.append(nr)
                        else:
                            move_u.append(nr)
                    if in_rng_u:
                        orders.append(
                            {
                                "mode": "strike",
                                "verb": "attack",
                                "units": in_rng_u,
                                "target": int(next_w_nr),
                                "because": {
                                    "reason": "campaign_harass",
                                    "place": int(next_owner),
                                    "role": "worker_hunt",
                                    "worker_hunt": True,
                                },
                            }
                        )
                        for nr in in_rng_u:
                            wh_targets[nr] = int(next_w_nr)
                            wh_slots[nr] = int(next_owner)
                            wh_mode[nr] = "attack"
                            wh_dest.pop(nr, None)
                            wh_leg.pop(nr, None)
                            wh_spot.pop(nr, None)
                            wh_woven.discard(nr)
                            wh_stall.pop(nr, None)
                        if camp_st_rt is not None and (set(in_rng_u) & camp_st_rt.unit_ids):
                            camp_st_rt.last_progress_tick = int(tick)
                    if move_u:
                        move_loc = [positions_rt[u] for u in move_u if u in positions_rt]
                        m_center = (
                            (
                                round(sum(pt[0] for pt in move_loc) / len(move_loc)),
                                round(sum(pt[1] for pt in move_loc) / len(move_loc)),
                            )
                            if move_loc
                            else sq_center
                        )
                        idle_rt = set(picture.get("idle") or ())
                        wh_no_way = getattr(self, "_worker_hunt_no_way", None)
                        if wh_no_way is None:
                            wh_no_way = self._worker_hunt_no_way = set()
                        # Opus Blockers (Wave 11.5 + 11.6) + Astra Wave 11.7 guards:
                        # Detect plain-walk snapped spots (`told.spot != prev_d`), final weave legs
                        # that stopped SHORT (`distance(u_xy, prev_d) > 2.0`), or whole-group
                        # zero-progress idle stalls while STILL outside firing reach.
                        # Never let a single straggler blacklist a shared destination while
                        # squadmates are still actively marching to it, and NEVER blacklist a
                        # reachable destination that the squad actually reached (`<= 2.0` tiles)!
                        marching_dests = {
                            d
                            for o, d in wh_dest.items()
                            if o in positions_rt and o not in idle_rt and wh_mode.get(o) == "move"
                        }
                        snapped_arrived_set = set()
                        for nr in move_u:
                            prev_d = wh_dest.get(nr)
                            spot_d = wh_spot.get(nr)
                            u_pos = positions_rt.get(nr)
                            if prev_d is None or u_pos is None:
                                continue
                            u_xy = (int(u_pos[0]), int(u_pos[1]))
                            if spot_d is not None and army.distance(u_xy, spot_d) <= 2.0:
                                snapped_arrived_set.add(nr)
                                if spot_d != prev_d and prev_d not in marching_dests:
                                    wh_no_way.add(prev_d)
                            elif (
                                nr in idle_rt
                                and nr in wh_woven
                                and army.distance(u_xy, prev_d) > 2.0
                            ):
                                # Final weave leg genuinely stopped SHORT of `prev_d` (> 2 tiles)
                                snapped_arrived_set.add(nr)
                                if prev_d not in marching_dests:
                                    wh_no_way.add(prev_d)
                            elif nr in idle_rt and army.distance(u_xy, prev_d) > 2.0:
                                prev_st = wh_stall.get(nr)
                                if (
                                    prev_st is not None
                                    and prev_st[1] == prev_d
                                    and army.distance(u_xy, prev_st[0]) <= 1.0
                                    and prev_d not in marching_dests
                                ):
                                    # Whole-group zero progress across consecutive idle looks
                                    snapped_arrived_set.add(nr)
                                    wh_no_way.add(prev_d)
                        standoff_dest = self._worker_hunt_standoff_tile(
                            picture, m_center, next_w_pos, next_owner, sq_reach, units=move_u
                        )
                        # Keep an accepted standoff destination (including a rotated `no_way`
                        # alternative!) while it remains inside `reach - 1.0` of `next_w_pos`
                        # and NOT rejected/snapped-short, preventing redundant mid-leg replacement
                        # moves as the squad advances (Astra #2 + Opus Blocker).
                        issue_by_dest: dict[tuple[int, int], list[int]] = {}
                        for nr in move_u:
                            prev_d = wh_dest.get(nr)
                            leg_d = wh_leg.get(nr) or prev_d
                            spot_d = wh_spot.get(nr)
                            u_pos = positions_rt.get(nr)
                            u_reach = self._worker_hunt_reach(
                                picture, units=(nr,), live_fight=live_fight
                            )
                            at_snapped = nr in snapped_arrived_set
                            prev_d_valid = (
                                prev_d is not None
                                and not at_snapped
                                and prev_d not in wh_no_way
                                and self._euclid(prev_d, next_w_pos) <= float(u_reach) - 1.0
                            )
                            stopped_or_arrived = (
                                (nr in idle_rt)
                                or at_snapped
                                or (
                                    u_pos is not None
                                    and leg_d is not None
                                    and army.distance(u_pos, leg_d) <= 2.0
                                )
                                or (
                                    u_pos is not None
                                    and spot_d is not None
                                    and army.distance(u_pos, spot_d) <= 2.0
                                )
                            )
                            need_new_move = (
                                kind_r == "dead"
                                or wh_mode.get(nr) != "move"
                                or wh_targets.get(nr) != int(next_w_nr)
                                or not prev_d_valid
                                or stopped_or_arrived
                            )
                            wh_targets[nr] = int(next_w_nr)
                            wh_slots[nr] = int(next_owner)
                            wh_mode[nr] = "move"
                            if need_new_move:
                                # Preserve a still-valid accepted standoff dest across multi-leg
                                # weaves (unless the unit reached it or its snapped spot!)
                                chosen_d = (
                                    prev_d
                                    if (
                                        prev_d_valid
                                        and kind_r != "dead"
                                        and (u_pos is None or army.distance(u_pos, prev_d) > 2.0)
                                    )
                                    else standoff_dest
                                )
                                wh_dest[nr] = chosen_d
                                wh_leg[nr] = chosen_d
                                wh_spot.pop(nr, None)
                                wh_woven.discard(nr)
                                if nr in idle_rt and u_pos is not None:
                                    wh_stall[nr] = ((int(u_pos[0]), int(u_pos[1])), chosen_d)
                                else:
                                    wh_stall.pop(nr, None)
                                issue_by_dest.setdefault(chosen_d, []).append(nr)
                        for dest_out, issue_move_u in sorted(issue_by_dest.items()):
                            orders.append(
                                {
                                    "mode": "strike",
                                    "verb": "move",
                                    "units": issue_move_u,
                                    "to": dest_out,
                                    "because": {
                                        "reason": "campaign_harass",
                                        "place": int(next_owner),
                                        "role": "worker_hunt",
                                        "worker_hunt": True,
                                    },
                                }
                            )
                            if camp_st_rt is not None and (set(issue_move_u) & camp_st_rt.unit_ids):
                                camp_st_rt.last_progress_tick = int(tick)
        # Wire Portable Shield screen orders (`siege.plan_live_shield_orders`) to position own
        # shields between advancing siege/ranged units and enemy ranged fire!
        if not picture.get("blind"):
            shield_target = self._active_siege_target(picture)
            blocked_sh = frozenset((int(t[0]), int(t[1])) for t in (picture.get("blocked") or ()))
            shield_plans = siege.plan_live_shield_orders(
                picture,
                rules=self.rules,
                fight=live_fight,
                target_slot=shield_target,
                blocked=blocked_sh,
            )
            if shield_plans:
                pos_sh = picture.get("positions") or {}
                already_sh = {int(u) for o in orders for u in (o.get("units") or ())}
                shields_by_dest: dict[tuple[int, int], list[int]] = {}
                for sh_ord in shield_plans:
                    sid = int(sh_ord.shield_id)
                    if sid in already_sh:
                        continue
                    cur_p = pos_sh.get(sid)
                    if cur_p is not None and army.distance(cur_p, sh_ord.destination) <= 1.0:
                        continue
                    shields_by_dest.setdefault(tuple(sh_ord.destination), []).append(sid)
                for dest_sh, s_ids in sorted(shields_by_dest.items()):
                    orders.append(
                        {
                            "mode": "strike",
                            "verb": "move",
                            "units": sorted(s_ids),
                            "to": dest_sh,
                            "because": {
                                "reason": "campaign_assault",
                                "place": int(shield_target)
                                if shield_target is not None
                                else int(self.slot or 0),
                                "role": "shield_screen",
                            },
                        }
                    )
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
            camp_st = self.council._campaign_state
            if getattr(self, "campaigns", None) is not None and self.slot is not None:
                if camp_st.target is not None and camp_st.unit_ids:
                    self.campaigns[self.slot] = {
                        "target": int(camp_st.target),
                        "tick": int(tick),
                        "size": len(camp_st.unit_ids),
                        "mode": str(camp_st.mode),
                    }
                else:
                    self.campaigns.pop(self.slot, None)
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
        siege_tr = getattr(self, "siege_tracker", None)
        has_siege_work = not picture.get("blind") and (
            bool(picture.get("siege_engines"))
            or (siege_tr is not None and bool(siege_tr.ammo or siege_tr.pending_reloads))
        )
        if has_siege_work:
            self._sync_siege_tracker(list(picture.get("siege_engines") or ()), tick=tick)
        normal_orders = self._dispatch_weave_orders(tick, picture, orders)
        self.hand_on(tick, normal_orders, picture["positions"])
        if has_siege_work:
            try:
                self.reload_siege_engines(tick, picture)
            except hands.NoAnswer:
                pass
        fort_gates = picture.get("fortress_gates") or []
        fort_towers = picture.get("fortress_towers") or []
        has_attached_tower = any(t.get("attached") is True for t in fort_towers)
        garrison_moving = set()
        if not picture["blind"] and (fort_gates or has_attached_tower):
            allow_ai_rules = self._allow_computer_ai_rules()
            enemy_rulers = []
            if allow_ai_rules:
                rulers = picture.get("rulers") or {}
                enemy_rulers = [rulers[e] for e in picture.get("enemies", ()) if e in rulers]
                if not enemy_rulers and isinstance(picture.get("enemy_lords"), (list, tuple)):
                    enemy_rulers = list(picture["enemy_lords"])
            assassin_threat = bool(getattr(self, "_enemy_assassins_seen", ()))
            garrison_pic = self._garrison_idle_picture(picture)
            planned = self.garrison_fortifications(
                tick,
                garrison_pic,
                gatehouses=fort_gates,
                towers=fort_towers,
                wall_positions=picture.get("fortress_walls") or (),
                enemy_lords=enemy_rulers,
                assassin_threat=assassin_threat,
                dispatch=False,
            )
            sig = tuple((o.role, o.building_id, o.destination, o.unit_ids) for o in planned)
            if sig and sig != self.last_garrison_sig:
                try:
                    self.garrison_fortifications(
                        tick,
                        garrison_pic,
                        gatehouses=fort_gates,
                        towers=fort_towers,
                        wall_positions=picture.get("fortress_walls") or (),
                        enemy_lords=enemy_rulers,
                        assassin_threat=assassin_threat,
                        dispatch=True,
                    )
                    if getattr(self, "_last_garrison_walk_ok", True):
                        self.last_garrison_sig = sig
                    positions = picture.get("positions") or {}
                    fort_footprints = {
                        b["id"]: frozenset(fortress.building_footprint(b["tile"], b["type"]))
                        for b in (*fort_gates, *fort_towers)
                        if "id" in b and "tile" in b and "type" in b
                    }
                    for g_order in self.garrison_orders:
                        dest = tuple(g_order.destination)
                        fp = fort_footprints.get(g_order.building_id, ())
                        for nr in g_order.unit_ids:
                            pos = positions.get(nr)
                            if pos is None or (
                                army.distance(pos, dest) > 2 and tuple(pos) not in fp
                            ):
                                garrison_moving.add(nr)
                except hands.NoAnswer:
                    pass
        if self._garrison_targets:
            positions = picture.get("positions") or {}
            is_blind = bool(picture.get("blind"))
            stale = []
            for nr, (dest, since) in self._garrison_targets.items():
                pos = positions.get(nr)
                if (
                    tick < since
                    or (tick - since) >= economy.MONTH_TICKS
                    or (not is_blind and pos is None)
                    or (
                        not is_blind
                        and pos is not None
                        and nr not in garrison_moving
                        and army.distance(pos, dest) <= 2
                    )
                ):
                    stale.append(nr)
            for nr in stale:
                del self._garrison_targets[nr]
        if not picture["blind"]:
            cur_ranged_list = list((picture.get("army") or {}).get("ranged") or ())
            cur_hostile = picture.get("hostile") or {}
            last_ff = getattr(self, "_last_focus_fire", None)
            if last_ff is None:
                last_ff = self._last_focus_fire = {}
            if not cur_ranged_list or not cur_hostile:
                # Astra P1: Clear stale focus-fire cache immediately when all hostiles vanish
                # so returning/reused hostile slot IDs ALWAYS receive fresh attack orders!
                last_ff.clear()
                self.focus_fire_map.clear()
            else:
                cur_ranged_set = set(cur_ranged_list)
                hostile_kinds_ff = picture.get("hostile_kinds") or {}
                hostile_owners_ff = picture.get("hostile_owners") or {}
                enemy_workers_map = picture.get("enemy_workers") or {}
                enemy_lords_raw = picture.get("enemy_lords")
                enemy_lord_ids = (
                    set(enemy_lords_raw.values()) if isinstance(enemy_lords_raw, dict) else set()
                )
                lord_owner_by_id = (
                    {int(lnr): int(own) for own, lnr in enemy_lords_raw.items()}
                    if isinstance(enemy_lords_raw, dict)
                    else {}
                )

                def _ff_target_sig(tid):
                    tid_i = int(tid)
                    own = hostile_owners_ff.get(tid_i)
                    if own is None and isinstance(enemy_workers_map.get(tid_i), dict):
                        own = enemy_workers_map[tid_i].get("owner")
                    if own is None:
                        own = lord_owner_by_id.get(tid_i)
                    return (
                        tid_i,
                        int(own) if own is not None else None,
                        hostile_kinds_ff.get(tid_i),
                    )

                emergency_recall_active = bool(
                    home_crisis
                    or picture.get("mind_emergency_defense")
                    or picture.get("home_crisis")
                    or picture.get("military_action") in ("defend_home", "emergency_home_defense")
                    or getattr(self.council, "held", False)
                    or (
                        getattr(self.council, "pictures", 0) > 0
                        and getattr(self.council, "_campaign_aborted_pic", -1)
                        == self.council.pictures
                    )
                )
                moving_ranged = (
                    {
                        nr
                        for order in orders
                        if order["verb"] == "move"
                        for nr in order["units"]
                        if nr in cur_ranged_set
                    }
                    | {nr for nr in garrison_moving if nr in cur_ranged_set}
                    | {nr for nr in self._garrison_targets if nr in cur_ranged_set}
                )
                camp_st_ff = getattr(self.council, "_campaign_state", None)
                harass_moving_ids = set()
                if camp_st_ff is not None and camp_st_ff.mode == "harass":
                    pos_ff_h = picture.get("positions") or {}
                    given_ff_h = getattr(self.council, "given", None) or {}
                    for nr in getattr(self.council, "campaign_out", ()):
                        aim_h = given_ff_h.get(nr)
                        if (
                            isinstance(aim_h, tuple)
                            and len(aim_h) >= 2
                            and aim_h[0] == "move"
                            and nr in pos_ff_h
                            and army.distance(pos_ff_h[nr], aim_h[1]) > 1.5
                        ):
                            harass_moving_ids.add(int(nr))
                harass_kiting_active = (
                    set(getattr(self.council, "_harass_kiting_units", ()))
                    if (
                        camp_st_ff is not None
                        and camp_st_ff.mode == "harass"
                        and not mind_hold_veto
                        and not home_crisis
                    )
                    else set()
                )
                # Opus #1 + #2 + #3 + Astra P0: Protect ALL explicit tactical shooter orders,
                # actively hunting/kiting/moving harass squads, AND emergency recalls / homeward
                # walks from `focus_fire_ranged` without freezing idle squads once workers vanish!
                protected_shooters = (
                    set(moving_ranged)
                    | set(owned_rider_ids)
                    | harass_moving_ids
                    | harass_kiting_active
                    | set(getattr(self, "_worker_hunt_targets", {}).keys())
                    | set(getattr(self.council, "secondary_front_units", ()))
                    | set(getattr(self.council, "explicit_target_units", ()))
                    | set(getattr(getattr(self.council, "escort", None), "out", ()))
                )
                if emergency_recall_active and picture.get("home") is not None:
                    home_ff = tuple(picture["home"])
                    pos_ff = picture.get("positions") or {}
                    council_given = getattr(self.council, "given", None) or {}
                    for nr in cur_ranged_list:
                        u_pos = pos_ff.get(nr)
                        if u_pos is None:
                            continue
                        dist_h = army.distance(u_pos, home_ff)
                        prev_aim = council_given.get(nr)
                        if dist_h > 18 or (
                            dist_h > 12
                            and isinstance(prev_aim, tuple)
                            and prev_aim
                            and prev_aim[0] in ("guard", "move")
                        ):
                            protected_shooters.add(int(nr))
                for order in orders:
                    bec = order.get("because") or {}
                    reason = str(bec.get("reason") or "")
                    role = str(bec.get("role") or "")
                    front = str(bec.get("front") or "")
                    target_id = order.get("target")
                    verb_o = order.get("verb")
                    mode_o = order.get("mode")
                    is_homeward_recall = (
                        verb_o == "move"
                        or (
                            verb_o == "guard"
                            and (
                                emergency_recall_active
                                or "recall" in reason
                                or "retreat" in reason
                                or "home" in role
                                or "recall" in role
                            )
                        )
                        or (emergency_recall_active and mode_o in ("defend", "guard"))
                        or "recall" in reason
                        or "retreat" in reason
                        or "kite" in reason
                    )
                    is_protected = (
                        is_homeward_recall
                        or role
                        in (
                            "worker_hunt",
                            "riders",
                            "riders_kite",
                            "riders_retreat",
                            "lord_focus",
                            "siege_escort",
                            "recall",
                            "emergency_recall",
                        )
                        or bool(bec.get("worker_hunt"))
                        or front == "secondary"
                        or reason in ("covers_strike", "strike_lord", "lord_finish")
                        or reason.startswith("riders_")
                        or (target_id is not None and target_id in enemy_workers_map)
                        or (target_id is not None and target_id in enemy_lord_ids)
                    )
                    if is_protected:
                        protected_shooters.update(int(u) for u in (order.get("units") or ()))

                # Prune stale focus-fire entries: dead/protected shooters, targets absent from
                # living hostiles, or targets whose `(target_nr, target_owner, target_type)` changed!
                for sid, prev_val in list(last_ff.items()):
                    if sid not in cur_ranged_set or sid in protected_shooters:
                        last_ff.pop(sid, None)
                        self.focus_fire_map.pop(sid, None)
                        continue
                    prev_tid = prev_val[0] if isinstance(prev_val, tuple) else prev_val
                    if prev_tid not in cur_hostile:
                        last_ff.pop(sid, None)
                        self.focus_fire_map.pop(sid, None)
                        continue
                    cur_sig = _ff_target_sig(prev_tid)
                    if isinstance(prev_val, tuple):
                        if prev_val != cur_sig:
                            last_ff.pop(sid, None)
                            self.focus_fire_map.pop(sid, None)
                    else:
                        last_ff[sid] = cur_sig
                for nr in protected_shooters:
                    self.focus_fire_map.pop(nr, None)
                    last_ff.pop(nr, None)

                if any(nr not in protected_shooters for nr in cur_ranged_list):
                    # Astra P0 #4: Compute global focus-fire assignment ONCE with `protected_shooters`
                    # and dispatch the exact `changed` delta DIRECTLY (grouped by target) — NEVER
                    # re-running `assign_focus_fire` on only the changed shooter subset!
                    prev_meta = dict(last_ff)
                    prev_ff_map = dict(self.focus_fire_map)
                    full_assign = self.focus_fire_ranged(
                        tick,
                        picture,
                        dispatch=False,
                        protected_shooters=protected_shooters,
                    )
                    full_meta = {sid: _ff_target_sig(tid) for sid, tid in full_assign.items()}
                    changed = {
                        sid: tid
                        for sid, tid in full_assign.items()
                        if prev_meta.get(sid) != full_meta[sid]
                    }
                    if changed:
                        try:
                            self._dispatch_focus_fire_assignments(tick, changed)
                        except hands.NoAnswer:
                            # Retain previous assignment state for failed changes so next look retries
                            self._last_focus_fire = dict(prev_meta)
                            self.focus_fire_map = dict(prev_ff_map)
                        else:
                            self._last_focus_fire = dict(full_meta)
                            self.focus_fire_map = dict(full_assign)
                    else:
                        self._last_focus_fire = dict(full_meta)
                        self.focus_fire_map = dict(full_assign)
                else:
                    self._last_focus_fire = {}
                    self.focus_fire_map = {}
        self.press_on(tick)

    @staticmethod
    def _build_guard_grid(hostile, hostile_kinds, cell=10):
        """Build O(E) spatial bucket grid of non-worker hostile guard positions."""
        grid = {}
        for gnr, pt in (hostile or {}).items():
            if (hostile_kinds or {}).get(gnr) in takings.WORKERS:
                continue
            gx, gy = int(pt[0]), int(pt[1])
            grid.setdefault((gx // cell, gy // cell), []).append((gx, gy))
        return grid

    @staticmethod
    def _has_nearby_guard(pos, guard_grid, radius=10, cell=10):
        """O(1)-average spatial check for any enemy guard within Chebyshev `radius` of `pos`."""
        wx, wy = int(pos[0]), int(pos[1])
        cx, cy = wx // cell, wy // cell
        span = max(1, math.ceil(radius / cell))
        for dx in range(-span, span + 1):
            for dy in range(-span, span + 1):
                for gx, gy in guard_grid.get((cx + dx, cy + dy), ()):
                    if max(abs(wx - gx), abs(wy - gy)) <= radius:
                        return True
        return False

    def _unprotected_workers_for(
        self, picture, target_slot, *, guard_grid=None, radius=10, cell=10
    ):
        """Return sorted `[(dist_home, worker_nr, worker_pos)]` unprotected enemy workers using
        O(W + E) spatial guard-grid lookups (Astra P1 #12)."""
        keeps = picture.get("keeps") or {}
        home = picture.get("home")
        e_keep = keeps.get(target_slot)
        enemy_workers = picture.get("enemy_workers") or {}
        if home is None or e_keep is None or not enemy_workers:
            return []
        if guard_grid is None:
            guard_grid = self._build_guard_grid(
                picture.get("hostile"), picture.get("hostile_kinds"), cell=cell
            )
        e_lord_tile = (picture.get("lord_tiles") or {}).get(target_slot)
        cands = []
        for w_nr, w_info in enemy_workers.items():
            if not isinstance(w_info, dict) or w_info.get("owner") != target_slot:
                continue
            raw_pos = w_info.get("pos")
            if raw_pos is None or len(raw_pos) < 2:
                continue
            w_pos = (int(raw_pos[0]), int(raw_pos[1]))
            if army.distance(w_pos, e_keep) <= radius:
                continue
            if e_lord_tile is not None and army.distance(w_pos, e_lord_tile) <= radius:
                continue
            if self._has_nearby_guard(w_pos, guard_grid, radius=radius, cell=cell):
                continue
            cands.append((army.distance(w_pos, home), int(w_nr), w_pos))
        cands.sort()
        return cands

    @staticmethod
    def _euclid(a, b) -> float:
        """Euclidean distance matching OpenSHC `acquireShootTarget.cpp:109` (`_rangeSquared`)."""
        return math.hypot(float(a[0]) - float(b[0]), float(a[1]) - float(b[1]))

    def _forget_worker_hunt(self, units):
        """Clear worker-hunt tracking state for `units` (e.g., on release, `NoAnswer`, or `no_way`)."""
        wh_t = getattr(self, "_worker_hunt_targets", None)
        wh_s = getattr(self, "_worker_hunt_slots", None)
        wh_m = getattr(self, "_worker_hunt_mode", None)
        wh_d = getattr(self, "_worker_hunt_dest", None)
        wh_l = getattr(self, "_worker_hunt_leg", None)
        wh_sp = getattr(self, "_worker_hunt_spot", None)
        wh_wv = getattr(self, "_worker_hunt_woven_final", None)
        wh_st = getattr(self, "_worker_hunt_idle_stall", None)
        p_wh = getattr(self, "_pending_worker_hunt", None)
        for u in units or ():
            ui = int(u)
            if wh_t is not None:
                wh_t.pop(ui, None)
            if wh_s is not None:
                wh_s.pop(ui, None)
            if wh_m is not None:
                wh_m.pop(ui, None)
            if wh_d is not None:
                wh_d.pop(ui, None)
            if wh_l is not None:
                wh_l.pop(ui, None)
            if wh_sp is not None:
                wh_sp.pop(ui, None)
            if wh_wv is not None:
                wh_wv.discard(ui)
            if wh_st is not None:
                wh_st.pop(ui, None)
            if p_wh is not None:
                p_wh.pop(ui, None)

    def _worker_hunt_reach(self, picture, *, units=None, live_fight=None):
        """Active balance firing reach (tiles) for worker-hunting ranged units (`54` Vanilla /
        `40` Ascension for Horse Archers) so out-of-range attacks NEVER freeze human-seat units."""
        kinds = picture.get("kinds") or {}
        u_rng = (
            getattr(self.rules, "unit_range", None)
            or getattr(self.rules, "unit_nominal_range", None)
            if getattr(self, "rules", None) is not None
            else None
        )
        fight_tbl = live_fight or picture.get("fight") or self._live_fight()
        reach_tbl = (fight_tbl or {}).get("reach") or {}
        reaches = []
        for u in units or ():
            k = kinds.get(u, army.HORSE_ARCHER)
            r_val = (
                (u_rng.get(k) if isinstance(u_rng, dict) else None)
                or reach_tbl.get(k)
                or reach_tbl.get(army.HORSE_ARCHER)
            )
            if r_val:
                reaches.append(float(r_val))
        if reaches:
            return min(reaches)
        ha_r = (
            (u_rng.get(army.HORSE_ARCHER) if isinstance(u_rng, dict) else None)
            or reach_tbl.get(army.HORSE_ARCHER)
            or 54.0
        )
        return float(ha_r)

    def _worker_hunt_standoff_tile(
        self, picture, origin_pos, worker_pos, target_slot, reach, *, units=None
    ):
        """Compute a walkable on-map standoff tile inside Euclidean `reach` (`reach - 6`, i.e.,
        `48` Vanilla / `34` Ascension) approaching `worker_pos` from `origin_pos`, staying off
        the enemy keep, avoiding `blocked` tiles, and rotating to an alternative reachable angle
        whenever a tile is cached in `self.no_way` (Astra #1)."""
        standoff = max(12.0, float(reach) - 6.0)
        wx, wy = float(worker_pos[0]), float(worker_pos[1])
        ox, oy = float(origin_pos[0]), float(origin_pos[1])
        dx, dy = ox - wx, oy - wy
        dist = math.hypot(dx, dy)
        if dist <= 1e-6:
            home = picture.get("home") or (wx, wy)
            dx, dy = float(home[0]) - wx, float(home[1]) - wy
            dist = math.hypot(dx, dy) or 1.0
        scale = min(1.0, standoff / dist)
        tx = max(6, min(393, round(wx + dx * scale)))
        ty = max(6, min(393, round(wy + dy * scale)))
        e_keep = (picture.get("keeps") or {}).get(target_slot)
        if e_keep is not None and army.distance((tx, ty), e_keep) < 18.0:
            home = picture.get("home")
            if home is not None:
                hx, hy = float(home[0]) - wx, float(home[1]) - wy
                hdist = math.hypot(hx, hy) or 1.0
                alt_x = max(6, min(393, round(wx + (hx / hdist) * standoff)))
                alt_y = max(6, min(393, round(wy + (hy / hdist) * standoff)))
                if army.distance((alt_x, alt_y), e_keep) > army.distance((tx, ty), e_keep):
                    tx, ty = alt_x, alt_y
        blocked = picture.get("blocked")
        blocked_set = {(int(t[0]), int(t[1])) for t in blocked} if blocked else set()
        no_way_map = getattr(self, "no_way", None) or {}
        wh_no_way = getattr(self, "_worker_hunt_no_way", None) or set()
        positions = picture.get("positions") or {}
        first_key = (units[0], positions.get(units[0])) if units else None

        def _is_usable(cand):
            if cand in blocked_set or cand in wh_no_way:
                return False
            if self._euclid(cand, worker_pos) > float(reach) - 1.0:
                return False
            if first_key is not None and no_way_map.get(("move", cand)) == first_key:
                return False
            return True

        primary = (int(tx), int(ty))
        if _is_usable(primary):
            return primary

        # Rotate around `worker_pos` (and try slightly tighter radii) to bypass `blocked` / `no_way`
        ux, uy = dx / dist, dy / dist
        fallback_keep_close = None
        for r_try in (standoff, max(12.0, standoff - 8.0), max(12.0, standoff - 16.0)):
            for ang_deg in (0, 20, -20, 40, -40, 60, -60, 90, -90, 120, -120, 150, -150, 180):
                rad = math.radians(ang_deg)
                rx = ux * math.cos(rad) - uy * math.sin(rad)
                ry = ux * math.sin(rad) + uy * math.cos(rad)
                cand = (
                    max(6, min(393, round(wx + rx * r_try))),
                    max(6, min(393, round(wy + ry * r_try))),
                )
                if not _is_usable(cand):
                    continue
                if e_keep is None or army.distance(cand, e_keep) >= 18.0:
                    return cand
                if fallback_keep_close is None:
                    fallback_keep_close = cand
        if fallback_keep_close is not None:
            return fallback_keep_close
        for ox_i in (0, -1, 1, -2, 2):
            for oy_i in (0, -1, 1, -2, 2):
                cand = (max(6, min(393, tx + ox_i)), max(6, min(393, ty + oy_i)))
                if _is_usable(cand):
                    return cand
        return primary

    def _apply_worker_harass(self, tick, picture, orders):
        """Redirect `campaign_harass` orders onto unprotected living visible enemy workers
        using O(W + E) spatial guard checks while preserving canonical `because['place']`,
        tagging `role='worker_hunt'`, and emitting standoff `move` orders whenever a worker
        lies outside active balance range (`54` Vanilla / `40` Ascension)."""
        self._pending_worker_hunt = {}
        if picture.get("blind") or picture.get("mind_emergency_defense"):
            return orders
        if picture.get("home") is None or not picture.get("enemy_workers"):
            return orders
        hostile = picture.get("hostile") or {}
        hostile_kinds = picture.get("hostile_kinds") or {}
        positions = picture.get("positions") or {}
        live_fight = picture.get("fight") or self._live_fight()
        guard_grid = self._build_guard_grid(hostile, hostile_kinds, cell=10)
        tpp = army.ticks_per_peasant(picture.get("popularity", 50.0), rules=self.rules)
        base_worker_val = takings.worker_kill_value(
            rules=self.rules,
            ticks_per_peasant=tpp,
        )
        tb = getattr(self, "takings", None)
        workers_cache = {}
        updated_orders = []
        for order in orders:
            because = order.get("because") or {}
            if (
                because.get("reason") == "campaign_harass"
                and because.get("role") not in ("worker_hunt", "riders_kite", "riders_retreat")
                and not because.get("worker_hunt")
            ):
                target_slot = because.get("place", because.get("against"))
                if target_slot not in workers_cache:
                    workers_cache[target_slot] = self._unprotected_workers_for(
                        picture, target_slot, guard_grid=guard_grid
                    )
                workers_open = workers_cache[target_slot]
                if workers_open:
                    mult = tb.yield_multiplier(target_slot) if tb is not None else 1.0
                    worker_score = base_worker_val * mult
                    prefer_worker = False
                    if order.get("verb") == "move":
                        prefer_worker = worker_score > 0.0
                    elif order.get("verb") == "attack":
                        cur_tgt = order.get("target")
                        cur_kind = hostile_kinds.get(cur_tgt)
                        cur_pos = hostile.get(cur_tgt)
                        nearby_guards = 0
                        if cur_pos is not None:
                            cx, cy = int(cur_pos[0]) // 10, int(cur_pos[1]) // 10
                            for dx in (-1, 0, 1):
                                for dy in (-1, 0, 1):
                                    for gx, gy in guard_grid.get((cx + dx, cy + dy), ()):
                                        if (
                                            max(
                                                abs(int(cur_pos[0]) - gx), abs(int(cur_pos[1]) - gy)
                                            )
                                            <= 10
                                        ):
                                            nearby_guards += 1
                            if cur_kind not in takings.WORKERS and nearby_guards > 0:
                                nearby_guards -= 1
                        cur_val = float(self._unit_gold_price(cur_kind) or 40.0) / max(
                            1, 1 + nearby_guards
                        )
                        prefer_worker = nearby_guards >= 2 and worker_score > cur_val
                    if prefer_worker:
                        u_ids = [int(u) for u in (order.get("units") or ())]
                        located_u = [positions[u] for u in u_ids if u in positions]
                        new_bec = dict(because, worker_hunt=True, role="worker_hunt")
                        if target_slot is not None and "place" not in new_bec:
                            new_bec["place"] = target_slot
                        if not located_u:
                            _dist, best_w_nr, _best_w_pos = workers_open[0]
                            new_order = dict(order)
                            new_order["verb"] = "attack"
                            new_order["target"] = best_w_nr
                            new_order.pop("to", None)
                            new_order["because"] = new_bec
                            updated_orders.append(new_order)
                            continue
                        sq_center = (
                            round(sum(pt[0] for pt in located_u) / len(located_u)),
                            round(sum(pt[1] for pt in located_u) / len(located_u)),
                        )
                        sq_reach = self._worker_hunt_reach(
                            picture, units=u_ids, live_fight=live_fight
                        )
                        best_w_choice = min(
                            workers_open,
                            key=lambda item: (
                                0 if self._euclid(item[2], sq_center) <= sq_reach else 1,
                                self._euclid(item[2], sq_center),
                                item[1],
                            ),
                        )
                        _dh, best_w_nr, best_w_pos = best_w_choice
                        in_rng_u = []
                        far_u = []
                        for u in u_ids:
                            u_pos = positions.get(u)
                            u_reach = self._worker_hunt_reach(
                                picture, units=(u,), live_fight=live_fight
                            )
                            if u_pos is None or self._euclid(u_pos, best_w_pos) <= u_reach:
                                in_rng_u.append(u)
                            else:
                                far_u.append(u)
                        if in_rng_u:
                            atk_order = dict(order, units=in_rng_u)
                            atk_order["verb"] = "attack"
                            atk_order["target"] = best_w_nr
                            atk_order.pop("to", None)
                            atk_order["because"] = dict(new_bec)
                            updated_orders.append(atk_order)
                        if far_u:
                            far_loc = [positions[u] for u in far_u if u in positions]
                            f_center = (
                                (
                                    round(sum(pt[0] for pt in far_loc) / len(far_loc)),
                                    round(sum(pt[1] for pt in far_loc) / len(far_loc)),
                                )
                                if far_loc
                                else sq_center
                            )
                            dest = self._worker_hunt_standoff_tile(
                                picture, f_center, best_w_pos, target_slot, sq_reach, units=far_u
                            )
                            prev_wh_t = getattr(self, "_worker_hunt_targets", None) or {}
                            prev_wh_m = getattr(self, "_worker_hunt_mode", None) or {}
                            prev_wh_d = getattr(self, "_worker_hunt_dest", None) or {}
                            prev_wh_l = getattr(self, "_worker_hunt_leg", None) or {}
                            prev_wh_sp = getattr(self, "_worker_hunt_spot", None) or {}
                            prev_wh_wv = getattr(self, "_worker_hunt_woven_final", None) or set()
                            prev_wh_st = getattr(self, "_worker_hunt_idle_stall", None)
                            if prev_wh_st is None:
                                prev_wh_st = self._worker_hunt_idle_stall = {}
                            wh_no_way_a = getattr(self, "_worker_hunt_no_way", None)
                            if wh_no_way_a is None:
                                wh_no_way_a = self._worker_hunt_no_way = set()
                            idle_wh = set(picture.get("idle") or ())
                            marching_dests_a = {
                                d
                                for o, d in prev_wh_d.items()
                                if o in positions
                                and o not in idle_wh
                                and prev_wh_m.get(o) == "move"
                            }
                            snapped_at_a = set()
                            for u in far_u:
                                pd = prev_wh_d.get(u)
                                sp = prev_wh_sp.get(u)
                                up = positions.get(u)
                                if pd is None or up is None:
                                    continue
                                u_xy = (int(up[0]), int(up[1]))
                                if sp is not None and army.distance(u_xy, sp) <= 2.0:
                                    snapped_at_a.add(u)
                                    if sp != pd and pd not in marching_dests_a:
                                        wh_no_way_a.add(pd)
                                elif (
                                    u in idle_wh
                                    and u in prev_wh_wv
                                    and army.distance(u_xy, pd) > 2.0
                                ):
                                    snapped_at_a.add(u)
                                    if pd not in marching_dests_a:
                                        wh_no_way_a.add(pd)
                                elif u in idle_wh and army.distance(u_xy, pd) > 2.0:
                                    prev_s = prev_wh_st.get(u)
                                    if (
                                        prev_s is not None
                                        and prev_s[1] == pd
                                        and army.distance(u_xy, prev_s[0]) <= 1.0
                                        and pd not in marching_dests_a
                                    ):
                                        snapped_at_a.add(u)
                                        wh_no_way_a.add(pd)
                            if snapped_at_a:
                                dest = self._worker_hunt_standoff_tile(
                                    picture,
                                    f_center,
                                    best_w_pos,
                                    target_slot,
                                    sq_reach,
                                    units=far_u,
                                )
                            fresh_by_dest: dict[tuple[int, int], list[int]] = {}
                            for u in far_u:
                                pd = prev_wh_d.get(u)
                                leg_d = prev_wh_l.get(u) or pd
                                sp = prev_wh_sp.get(u)
                                up = positions.get(u)
                                u_reach = self._worker_hunt_reach(
                                    picture, units=(u,), live_fight=live_fight
                                )
                                at_snapped_u = u in snapped_at_a
                                pd_valid = (
                                    pd is not None
                                    and not at_snapped_u
                                    and pd not in wh_no_way_a
                                    and self._euclid(pd, best_w_pos) <= float(u_reach) - 1.0
                                )
                                already_marching = (
                                    prev_wh_m.get(u) == "move"
                                    and prev_wh_t.get(u) == int(best_w_nr)
                                    and pd_valid
                                    and u not in idle_wh
                                    and (
                                        up is None
                                        or leg_d is None
                                        or army.distance(up, leg_d) > 2.0
                                    )
                                    and (up is None or sp is None or army.distance(up, sp) > 2.0)
                                )
                                chosen_dest = (
                                    pd
                                    if (
                                        pd_valid
                                        and prev_wh_t.get(u) == int(best_w_nr)
                                        and (up is None or army.distance(up, pd) > 2.0)
                                    )
                                    else dest
                                )
                                if not already_marching:
                                    fresh_by_dest.setdefault(chosen_dest, []).append(u)
                                    if u in idle_wh and up is not None:
                                        prev_wh_st[u] = ((int(up[0]), int(up[1])), chosen_dest)
                                    else:
                                        prev_wh_st.pop(u, None)
                                if target_slot is not None:
                                    self._pending_worker_hunt[u] = (
                                        int(best_w_nr),
                                        int(target_slot),
                                        pd if already_marching else chosen_dest,
                                    )
                            for d_out, fresh_far in sorted(fresh_by_dest.items()):
                                mv_order = dict(order, units=fresh_far)
                                mv_order["verb"] = "move"
                                mv_order["to"] = d_out
                                mv_order.pop("target", None)
                                mv_order["because"] = dict(new_bec)
                                updated_orders.append(mv_order)
                        continue
            updated_orders.append(order)
        return updated_orders

    def _apply_worker_harass_and_multifront(self, tick, picture, orders, garrisoned_ids):
        """Legacy helper retained for direct unit-test callers; live `lead()` delegates multi-front
        ownership to `Council.decide()`. Always emits canonical `because['place']` + `front`/`role`
        and uses O(W + E) spatial guard bucketing."""
        if picture.get("blind") or picture.get("mind_emergency_defense"):
            self.multi_front_assignments = {}
            return orders
        keeps = picture.get("keeps") or {}
        home = picture.get("home")
        if home is None:
            return orders
        positions = picture.get("positions") or {}
        kinds = picture.get("kinds") or {}
        guard_grid = self._build_guard_grid(
            picture.get("hostile"), picture.get("hostile_kinds"), cell=10
        )
        updated_orders = self._apply_worker_harass(tick, picture, orders)

        self.multi_front_assignments = {}
        mind_dec = self.mind_decision
        if mind_dec is None or mind_dec.military_intent is None:
            return updated_orders
        mil = mind_dec.military_intent
        mil_params = getattr(mil, "params", None) or {}
        if _is_mind_hold(mil.action) or mil_params.get("commit_attack") is False:
            return updated_orders
        squad_fronts = int(mil_params.get("squad_fronts", 1) or 1)
        is_multi = squad_fronts >= 2 or str(mil.action or "").startswith("multi_front_strike:")
        eligible_enemies = [e for e in (picture.get("enemies") or ()) if e in keeps]
        if not is_multi or len(eligible_enemies) < 2:
            return updated_orders
        primary_target = getattr(self.council, "_campaign_target", None)
        if primary_target not in eligible_enemies:
            jt = (
                mind_dec.team_intent.params.get("joint_target")
                if getattr(mind_dec, "team_intent", None) is not None
                else None
            )
            primary_target = jt if jt in eligible_enemies else eligible_enemies[0]
        secondary_candidates = [e for e in eligible_enemies if e != primary_target]
        if not secondary_candidates:
            return updated_orders
        def_map = picture.get("defence") or {}
        workers_by_enemy = {
            e: self._unprotected_workers_for(picture, e, guard_grid=guard_grid)
            for e in secondary_candidates
        }
        secondary_target = min(
            secondary_candidates,
            key=lambda e: (
                0 if workers_by_enemy.get(e) else 1,
                int(def_map.get(e, 0)),
                army.distance(home, keeps[e]),
                e,
            ),
        )
        busy_defend = {
            nr
            for o in updated_orders
            if o.get("mode") in ("defend", "help")
            for nr in (o.get("units") or ())
        } | set(garrisoned_ids)
        primary_units = [
            nr
            for o in updated_orders
            if (
                (o.get("because") or {}).get("place", (o.get("because") or {}).get("against"))
                == primary_target
            )
            and o.get("mode") == "strike"
            for nr in (o.get("units") or ())
        ]
        guard_mobile = [
            nr
            for o in updated_orders
            if o.get("mode") == "guard"
            for nr in (o.get("units") or ())
            if nr not in busy_defend
            and nr in positions
            and kinds.get(nr) in (siege.facts.HORSE_ARCHER, army.ARAB_ARCHER, army.SLAVE)
        ]
        aux_squad = []
        if len(guard_mobile) >= 4:
            aux_squad = sorted(
                guard_mobile,
                key=lambda nr: (0 if kinds.get(nr) == siege.facts.HORSE_ARCHER else 1, nr),
            )[: max(4, len(guard_mobile) // 2)]
        elif len(primary_units) >= 16:
            mobile_primary = [
                nr
                for nr in primary_units
                if kinds.get(nr) in (siege.facts.HORSE_ARCHER, army.ARAB_ARCHER)
                and nr not in busy_defend
            ]
            split_n = min(
                len(mobile_primary), len(primary_units) - 12, max(4, len(primary_units) // 4)
            )
            if split_n >= 4:
                aux_squad = sorted(mobile_primary)[:split_n]
        if not aux_squad:
            return updated_orders
        aux_set = set(aux_squad)
        rebuilt = []
        for o in updated_orders:
            rem = [nr for nr in (o.get("units") or ()) if nr not in aux_set]
            if rem:
                rebuilt.append(dict(o, units=rem))
        sec_workers = workers_by_enemy.get(secondary_target) or []
        if sec_workers:
            _d, w_nr, _w_pos = sec_workers[0]
            sec_order = {
                "mode": "strike",
                "verb": "attack",
                "units": sorted(aux_squad),
                "target": w_nr,
                "because": {
                    "reason": "campaign_harass",
                    "place": secondary_target,
                    "against": secondary_target,
                    "front": "secondary",
                    "role": "worker_hunt",
                    "multi_front": True,
                    "worker_hunt": True,
                },
            }
        else:
            sk = keeps[secondary_target]
            dx, dy = home[0] - sk[0], home[1] - sk[1]
            dist = math.hypot(dx, dy) or 1.0
            scale = min(1.0, 22.0 / dist)
            patrol = (
                max(6, min(393, round(sk[0] + dx * scale))),
                max(6, min(393, round(sk[1] + dy * scale))),
            )
            sec_order = {
                "mode": "strike",
                "verb": "move",
                "units": sorted(aux_squad),
                "to": patrol,
                "because": {
                    "reason": "campaign_harass",
                    "place": secondary_target,
                    "against": secondary_target,
                    "front": "secondary",
                    "role": "secondary_harass",
                    "multi_front": True,
                },
            }
        rebuilt.append(sec_order)
        self.multi_front_assignments = {
            int(primary_target): sorted(set(primary_units) - aux_set),
            int(secondary_target): sorted(aux_squad),
        }
        return rebuilt

    def _garrison_idle_picture(self, picture):
        """Copy of `picture` containing only guarding home units so garrisoning never steals active squads."""
        busy = (
            set(self.council.strikes.out)
            | set(self.council.escort.out)
            | set(getattr(self.council, "campaign_out", ()))
            | set(getattr(self.council, "secondary_front_units", ()))
            | set(getattr(self, "_owned_rider_ids", ()))
            | set(self.council.marks)
            | {nr for o in self.council.outings for nr in o["units"]}
            | set((self.council.helpers or {}).get("units", ()))
            | set(self.council.by_lord)
        )
        return dict(
            picture,
            army=dict(
                picture["army"],
                ranged=[nr for nr in picture["army"]["ranged"] if nr not in busy],
                melee=[nr for nr in picture["army"]["melee"] if nr not in busy],
            ),
        )

    def _sync_euro_pending(self, tick, picture):
        """Reconcile pending Euro recruit reservations against observed armory stock & unit spawns.

        One completed recruit simultaneously increments unit count by 1 AND decrements its
        required weapon/armor stock by 1, so each observation reconciles at most
        `max(spawned_delta, min_gear_consumption_delta)` — never the sum of both signals.
        """
        if self._euro_sync_tick is not None and tick < self._euro_sync_tick:
            self._euro_reservations.clear()
            self.euro_pending.clear()
            self._euro_obs_units.clear()
            self._euro_obs_weapons.clear()
            self._euro_sync_tick = None

        cur_units = picture.get("units") or {}
        cur_goods = picture.get("goods") or {}
        gear_wares = {
            w
            for req in siege.facts.EURO_UNIT_REQUIREMENTS.values()
            for w in (req.get("weapon"), req.get("armor"))
            if w is not None
        }
        if self._euro_reservations:
            unit_gains = {}
            gear_drops = {}
            if self._euro_sync_tick is None or tick > self._euro_sync_tick:
                for utype in siege.facts.EURO_UNITS:
                    cur_u = int(cur_units.get(utype, 0))
                    prev_u = self._euro_obs_units.get(utype, cur_u)
                    if cur_u > prev_u:
                        unit_gains[utype] = cur_u - prev_u
                for w in gear_wares:
                    cur_w = int(cur_goods.get(w, 0))
                    prev_w = self._euro_obs_weapons.get(w, cur_w)
                    if prev_w > cur_w:
                        gear_drops[w] = prev_w - cur_w

            kept = []
            for res in self._euro_reservations:
                if tick - res["tick"] >= RECRUIT_SHOWN_WITHIN:
                    continue
                rem = res["count"]
                if tick > res["tick"]:
                    utype = res["unit_type"]
                    u_avail = unit_gains.get(utype, 0)
                    weapon = res.get("weapon")
                    armor = res.get("armor")
                    if weapon is not None and armor is not None:
                        w_avail = min(gear_drops.get(weapon, 0), gear_drops.get(armor, 0))
                    elif weapon is not None:
                        w_avail = gear_drops.get(weapon, 0)
                    elif armor is not None:
                        w_avail = gear_drops.get(armor, 0)
                    else:
                        w_avail = 0
                    observed_completions = max(u_avail, w_avail)
                    hit = min(rem, observed_completions)
                    if hit > 0:
                        rem -= hit
                        if u_avail > 0:
                            unit_gains[utype] = max(0, u_avail - hit)
                        if weapon is not None and gear_drops.get(weapon, 0) > 0:
                            gear_drops[weapon] = max(0, gear_drops[weapon] - hit)
                        if armor is not None and gear_drops.get(armor, 0) > 0:
                            gear_drops[armor] = max(0, gear_drops[armor] - hit)
                if rem > 0:
                    res["count"] = rem
                    kept.append(res)
            self._euro_reservations = kept
            self.euro_pending = {}
            for res in kept:
                utype = res["unit_type"]
                self.euro_pending[utype] = self.euro_pending.get(utype, 0) + res["count"]

        if self._euro_sync_tick is None or tick > self._euro_sync_tick:
            for utype in siege.facts.EURO_UNITS:
                self._euro_obs_units[utype] = int(cur_units.get(utype, 0))
            for w in gear_wares:
                self._euro_obs_weapons[w] = int(cur_goods.get(w, 0))
            self._euro_sync_tick = tick

    @staticmethod
    def _combat_unit_count(units):
        """Count combat units only (excluding lord and civilian workers/peasants)."""
        return sum(
            cnt
            for u_kind, cnt in (units or {}).items()
            if u_kind != army.LORD and u_kind in army.FIGHT["health"]
        )

    def _maybe_recruit_euro(self, tick, picture, free):
        """Recruit a gated European barracks unit when barracks+armoury+weapons satisfy the top combat need
        or when stockpiled crossbows/swords are ready for coalition army scaling."""
        buildings = picture.get("buildings") or {}
        if (
            free <= 0
            or not buildings.get(siege.facts.BARRACKS_TYPE)
            or not buildings.get(siege.facts.ARMOURY_TYPE)
        ):
            return False
        mind_role = (
            str(self.mind_decision.military_intent.params.get("primary_role", ""))
            if self.mind_decision is not None
            else ""
        )
        pack_top_role = ""
        if not mind_role and self.mind_pack is not None:
            ra = getattr(getattr(self.mind_pack, "military", None), "role_affinity", None)
            if ra is not None and hasattr(ra, "as_mapping"):
                ra_map = ra.as_mapping()
                if ra_map:
                    pack_top_role = max(ra_map.items(), key=lambda kv: kv[1])[0]
        eff_role = mind_role or pack_top_role
        if self.open_needs:
            need = self.open_needs[0]
            purpose = need["purpose"]
            if purpose not in ("defence", "lord_guard", "keep_guard", "escort", "strike"):
                return False
            ranged_need = (
                purpose in ("keep_guard", "escort") or need["unit_type"] == army.ARAB_ARCHER
            )
            max_want = int(need["missing"])
        else:
            n_enemies = max(1, len(picture.get("enemies") or ()))
            inc_per_tick = float((picture.get("means") or {}).get("income", 0.0) or 0.0)
            if inc_per_tick <= 0.0:
                inc_per_tick = float(self.income() or 0.0)
            cur_g = int(picture.get("gold", 0) or 0)
            if cur_g > int(getattr(self, "_peak_gold_seen", 0) or 0):
                self._peak_gold_seen = cur_g
            army_cap = (
                self._mind_army_cap(
                    n_enemies=n_enemies,
                    gold=cur_g,
                    income_per_tick=inc_per_tick,
                )
                if self.mind_pack is not None
                else min(240, max(_MIND_FALLBACK_ARMY_CAP, 60 * n_enemies))
            )
            standing = self._combat_unit_count(picture.get("units")) + sum(
                self.euro_pending.values()
            )
            if not picture.get("enemies") or standing >= army_cap:
                return False
            # Do NOT force `ranged_need = True` when `open_needs` is empty for `heavy_melee` packs!
            ranged_need = eff_role != "heavy_melee"
            max_want = min(army.WAVE, army_cap - standing)
        cur_units = picture.get("units") or {}
        cur_ranged = (
            cur_units.get(siege.facts.CROSSBOWMAN, 0)
            + cur_units.get(siege.facts.ARCHER, 0)
            + cur_units.get(army.ARAB_ARCHER, 0)
            + cur_units.get(siege.facts.HORSE_ARCHER, 0)
        )
        cur_melee = (
            cur_units.get(siege.facts.SWORDSMAN, 0)
            + cur_units.get(army.ARAB_SWORDSMAN, 0)
            + cur_units.get(siege.facts.KNIGHT, 0)
            + cur_units.get(siege.facts.MACEMAN, 0)
            + cur_units.get(siege.facts.PIKEMAN, 0)
        )
        prefer_melee = eff_role == "heavy_melee" and not ranged_need
        prefer_ranged = eff_role in ("ranged_dps", "siege_breach")
        candidates = (
            (
                siege.facts.CROSSBOWMAN,
                siege.facts.ARCHER,
                siege.facts.SWORDSMAN,
                siege.facts.KNIGHT,
                siege.facts.MACEMAN,
                siege.facts.PIKEMAN,
                siege.facts.SPEARMAN,
            )
            if (
                prefer_ranged
                or (not prefer_melee and (ranged_need or cur_ranged <= int(cur_melee * 1.4)))
            )
            else (
                siege.facts.SWORDSMAN,
                siege.facts.KNIGHT,
                siege.facts.CROSSBOWMAN,
                siege.facts.MACEMAN,
                siege.facts.PIKEMAN,
                siege.facts.ARCHER,
                siege.facts.SPEARMAN,
            )
        )
        horses = int(picture.get("available_horses", 0))
        eval_pic = dict(picture, idle_peasants=free)
        live_prices = self._live_unit_prices()
        for euro_kind in candidates:
            gate = siege.check_euro_recruit_gate(
                unit_type=euro_kind,
                buildings=buildings,
                goods=picture.get("goods") or {},
                gold=int(picture.get("gold", 0)),
                idle_peasants=free,
                available_horses=horses,
                army_size=sum((picture.get("units") or {}).values()),
                gold_costs=live_prices,
                pending_recruits=self.euro_pending,
            )
            if gate.allowed and gate.max_trainable > 0:
                want = min(army.WAVE, max_want, gate.max_trainable)
                taken, used_gate = self.recruit_euro(
                    tick,
                    eval_pic,
                    euro_kind,
                    count=want,
                    available_horses=horses,
                    gold_costs=live_prices,
                )
                if taken > 0 and used_gate is not None:
                    spent = taken * used_gate.gold_cost
                    self.pays(tick, spent)
                    self.mustered = taken
                    self._euro_last_spent = spent
                    return True
        return False

    def dispatch_weave(
        self,
        tick,
        picture,
        units,
        goal,
        start=None,
        occupied_rally_slots=0,
        tribe=None,
        blocked=frozenset(),
        wall_tiles=frozenset(),
        leg_tiles=tactics.DEFAULT_BOLT_WEAVE_LEG,
        side=1,
    ):
        """Plan an anti-projectile zig-zag weave and dispatch initial move + rally extensions."""
        if self.stopped or not units:
            return False, None
        positions = picture.get("positions") or {}
        if start is None:
            pts = [positions[nr] for nr in units if nr in positions]
            if not pts:
                return False, None
            start = (
                round(sum(p[0] for p in pts) / len(pts)),
                round(sum(p[1] for p in pts) / len(pts)),
            )
        hostile = picture.get("hostile") or {}
        hostile_kinds = picture.get("hostile_kinds") or {}
        threats = [
            {"type": int(hostile_kinds[nr]), "x": pos[0], "y": pos[1]}
            for nr, pos in hostile.items()
            if nr in hostile_kinds and int(hostile_kinds[nr]) in tactics.ANTI_PROJECTILE_RANGES
        ]
        walls = wall_tiles or frozenset(tuple(w) for w in (picture.get("fortress_walls") or ()))
        plan = tactics.plan_kiting_weave(
            start=tuple(start),
            goal=tuple(goal),
            threats=threats,
            blocked=blocked,
            wall_tiles=walls,
            leg_tiles=leg_tiles,
            side=side,
            occupied_rally_slots=occupied_rally_slots,
            rules=self.rules,
            fight=self._live_fight(),
        )
        self.last_weave_plan = plan
        self.weave_plans[tuple(sorted(units))] = plan
        if not plan.waypoints or self.hands is None:
            return False, plan
        if self.press is not None:
            self.press.let_be(self.slot, set(units))
        try:
            ok = self.hands.weave_march(units, plan, tribe=tribe)
        except hands.NotStamped:
            self.halt(tick, "Der Ausweichbefehl")
            return False, plan
        if ok:
            self.note(
                "order",
                tick,
                verb="weave_march",
                purpose="strike",
                units=list(units),
                waypoints=[list(pt) for pt in plan.waypoints],
                rally_start_step=plan.rally_start_step,
                answer="queued",
            )
        return ok, plan

    def _dispatch_weave_orders(self, tick, picture, orders):
        """Route advancing move orders crossing crossbow/ballista arcs through `weave_march`."""
        if self.hands is None or not orders:
            return orders
        hostile = picture.get("hostile") or {}
        hostile_kinds = picture.get("hostile_kinds") or {}
        bolt_types = (
            tactics.facts.CROSSBOWMAN,
            tactics.facts.BALLISTA,
            tactics.facts.FIRE_BALLISTA,
        )
        bolt_threats = [
            {"type": int(hostile_kinds[nr]), "x": pos[0], "y": pos[1]}
            for nr, pos in hostile.items()
            if nr in hostile_kinds and int(hostile_kinds[nr]) in bolt_types
        ]
        if not bolt_threats:
            return orders
        remaining = []
        positions = picture.get("positions") or {}
        walls = frozenset(tuple(w) for w in (picture.get("fortress_walls") or ()))
        for order in orders:
            if (
                order["verb"] != "move"
                or order["mode"] not in ("help", "strike", "raid")
                or order.get("runs")
                or order.get("first")
                or (order.get("because") or {}).get("role") in ("riders", "shield_screen")
            ):
                remaining.append(order)
                continue
            units = order["units"]
            pts = [positions[nr] for nr in units if nr in positions]
            if not pts:
                remaining.append(order)
                continue
            start = (
                round(sum(p[0] for p in pts) / len(pts)),
                round(sum(p[1] for p in pts) / len(pts)),
            )
            goal = tuple(order["to"])
            plan = tactics.plan_kiting_weave(
                start=start,
                goal=goal,
                threats=bolt_threats,
                wall_tiles=walls,
                side=1 if units[0] % 2 else -1,
                rules=self.rules,
                fight=self._live_fight(),
            )
            if not plan.active_threats or len(plan.waypoints) < 2:
                remaining.append(order)
                continue
            self.last_weave_plan = plan
            self.weave_plans[tuple(sorted(units))] = plan
            if self.press is not None:
                self.press.let_be(self.slot, set(units))
            try:
                ok = self.hands.weave_march(units, plan)
            except hands.NotStamped:
                for rem_o in orders:
                    self._forget_worker_hunt(rem_o.get("units"))
                self.halt(tick, "Der Ausweichbefehl")
                return []
            except hands.NoAnswer:
                remaining.append(order)
                continue
            if ok:
                self.council.taken(units, plan.waypoints[-1])
                wh_leg = getattr(self, "_worker_hunt_leg", None)
                wh_dest = getattr(self, "_worker_hunt_dest", None)
                if wh_leg is not None and wh_dest is not None:
                    leg_end = (int(plan.waypoints[-1][0]), int(plan.waypoints[-1][1]))
                    wh_wv = getattr(self, "_worker_hunt_woven_final", None)
                    if wh_wv is None:
                        wh_wv = self._worker_hunt_woven_final = set()
                    for u in units:
                        ui = int(u)
                        if ui in wh_dest:
                            wh_leg[ui] = leg_end
                            if army.distance(leg_end, wh_dest[ui]) <= 2.0:
                                wh_wv.add(ui)
                            else:
                                wh_wv.discard(ui)
                self.note(
                    "order",
                    tick,
                    verb="weave_march",
                    purpose="raid" if order.get("mode") == "raid" else "strike",
                    units=list(units),
                    waypoints=[list(pt) for pt in plan.waypoints],
                    rally_start_step=plan.rally_start_step,
                    answer="queued",
                )
            else:
                remaining.append(order)
        return remaining

    def recruit_euro(
        self,
        tick,
        picture,
        unit_type,
        count=1,
        available_horses=0,
        army_cap=500,
        gold_costs=None,
        euro_recruitable=None,
        skirmish_troops_cost_gold=True,
        solitary_mode=False,
    ):
        """Enforce F2 European barracks prerequisites via `siege.check_euro_recruit_gate` before recruiting."""
        if self.stopped or self.hands is None:
            return 0, None
        self._sync_euro_pending(tick, picture)
        gate = siege.check_euro_recruit_gate(
            unit_type=unit_type,
            buildings=picture.get("buildings") or {},
            goods=picture.get("goods") or {},
            gold=int(picture.get("gold", 0)),
            idle_peasants=int(picture.get("idle_peasants", 0)),
            available_horses=available_horses,
            army_size=sum((picture.get("units") or {}).values()),
            army_cap=army_cap,
            gold_costs=gold_costs,
            euro_recruitable=euro_recruitable,
            pending_recruits=self.euro_pending,
            skirmish_troops_cost_gold=skirmish_troops_cost_gold,
            solitary_mode=solitary_mode,
        )
        if not gate.allowed or gate.max_trainable <= 0:
            return 0, gate
        qty = min(max(1, int(count)), gate.max_trainable)
        try:
            taken = self.hands.recruit(unit_type, qty)
        except hands.NotStamped:
            self.halt(tick, "Der Befehl zum Anwerben")
            return 0, gate
        if taken > 0:
            req = siege.facts.EURO_UNIT_REQUIREMENTS.get(unit_type) or {}
            self._euro_reservations.append(
                {
                    "tick": tick,
                    "unit_type": unit_type,
                    "count": taken,
                    "weapon": req.get("weapon"),
                    "armor": req.get("armor"),
                }
            )
            self.euro_pending[unit_type] = self.euro_pending.get(unit_type, 0) + taken
            self.say(
                "Takt %d: wirbt %d %s in der Kaserne an. Gold %d, freie Bauern %d."
                % (
                    tick,
                    taken,
                    RECRUITS.get(unit_type, f"Typ {unit_type}"),
                    int(picture.get("gold", 0)),
                    int(picture.get("idle_peasants", 0)),
                )
            )
            self.note(
                "order",
                tick,
                verb="recruit_euro",
                purpose="defence",
                unit_type=unit_type,
                number=taken,
                answer="queued",
            )
        return taken, gate

    def _sync_siege_tracker(self, own_engines, *, tick=None):
        """Sync `self.siege_tracker` with optional `tick` and `rules` kwargs."""
        sync_kw = {}
        if tick is not None and _accepts_kwarg(self.siege_tracker.sync, "tick"):
            sync_kw["tick"] = tick
        if _accepts_kwarg(self.siege_tracker.sync, "rules"):
            sync_kw["rules"] = self.rules
        if sync_kw:
            try:
                self.siege_tracker.sync(own_engines, **sync_kw)
                return
            except TypeError:
                pass
        self.siege_tracker.sync(own_engines)

    def _reserve_siege_reload(self, unit_id, *, tick=None):
        """Reserve an in-flight siege reload with optional `tick` kwarg."""
        if tick is not None and _accepts_kwarg(self.siege_tracker.reserve_reload, "tick"):
            try:
                return self.siege_tracker.reserve_reload(unit_id, tick=tick)
            except TypeError:
                pass
        return self.siege_tracker.reserve_reload(unit_id)

    def _siege_reload_stone_deficit(self, picture):
        """Return stone needed (up to `SIEGE_RELOAD_STONE - effective_stone`) when an active
        non-pending reloadable siege engine is at or below reload threshold and unreserved stone
        (`stone - pending_stone_reserved`) < 10."""
        stone = int(picture.get("stone", 0))
        tracker = getattr(self, "siege_tracker", None)
        reserved = int(getattr(tracker, "pending_stone_reserved", 0)) if tracker is not None else 0
        effective_stone = max(0, stone - reserved)
        if effective_stone >= siege.facts.SIEGE_RELOAD_STONE:
            return 0
        if tracker is not None:
            helper = getattr(tracker, "needs_stone_procurement", None)
            if callable(helper):
                try:
                    res = helper(stone)
                    if isinstance(res, bool):
                        return (
                            max(0, siege.facts.SIEGE_RELOAD_STONE - effective_stone) if res else 0
                        )
                    if isinstance(res, (int, float)):
                        return max(0, int(res))
                except TypeError:
                    pass
        threshold = int(getattr(tracker, "reload_threshold", 4)) if tracker is not None else 4
        pending_map = tracker.pending_reloads if tracker is not None else {}
        needing = False
        if tracker is not None and tracker.ammo:
            for uid, ammo in tracker.ammo.items():
                if uid in tracker.engine_types and uid not in pending_map and ammo <= threshold:
                    needing = True
                    break
        else:
            for eng in picture.get("siege_engines") or ():
                if (
                    int(eng.get("type", 0)) in siege.facts.SIEGE_RELOADABLE
                    and int(eng.get("nr", -1)) not in pending_map
                    and int(eng.get("stone_ammo", 0)) <= threshold
                ):
                    needing = True
                    break
        return max(0, siege.facts.SIEGE_RELOAD_STONE - effective_stone) if needing else 0

    def reload_siege_engines(self, tick, picture, engines=None, prefer_tribe_mode=False):
        """Track ammo unconditionally on non-blind views and issue `GCT_UNKNOWN_86` boulder
        reloads via `siege` + `hands.reload_siege` transactionally through `self.ledger`."""
        if self.stopped:
            return []
        own_engines = list(engines if engines is not None else (picture.get("siege_engines") or ()))
        if engines is not None or not picture.get("blind"):
            self._sync_siege_tracker(own_engines, tick=tick)
        if self.hands is None:
            return []
        led = getattr(self, "ledger", None)
        if led is None or led.tick != int(tick):
            self._refresh_resource_ledger(picture, tick, men=False, chest=True)
            led = self.ledger
        pic_stone = int(picture.get("stone", 0) or 0)
        led_stone = int(led.available("stone")) if led is not None else pic_stone
        stone = min(pic_stone, led_stone)
        if stone < siege.facts.SIEGE_RELOAD_STONE:
            return []
        boulders_per_reload = siege.default_boulders_for_rules(self.rules)
        if prefer_tribe_mode:
            effective_stone = max(0, stone - self.siege_tracker.pending_stone_reserved)
            plan_kw = {
                "reload_threshold": self.siege_tracker.reload_threshold,
                "prefer_tribe_mode": True,
            }
            if _accepts_kwarg(siege.plan_siege_reloads, "rules"):
                plan_kw["rules"] = self.rules
            elif _accepts_kwarg(siege.plan_siege_reloads, "boulders_added"):
                plan_kw["boulders_added"] = boulders_per_reload
            orders = siege.plan_siege_reloads(own_engines, effective_stone, **plan_kw)
            if not _accepts_kwarg(siege.plan_siege_reloads, "rules") and not _accepts_kwarg(
                siege.plan_siege_reloads, "boulders_added"
            ):
                orders = [
                    dataclasses.replace(order, boulders_added=boulders_per_reload)
                    for order in orders
                ]
        else:
            plan_kw = {}
            if _accepts_kwarg(self.siege_tracker.plan_reloads, "rules"):
                plan_kw["rules"] = self.rules
            elif _accepts_kwarg(self.siege_tracker.plan_reloads, "boulders_per_reload"):
                plan_kw["boulders_per_reload"] = boulders_per_reload
            orders = self.siege_tracker.plan_reloads(stone, **plan_kw)
            if not plan_kw:
                orders = [
                    dataclasses.replace(order, boulders_added=boulders_per_reload)
                    for order in orders
                ]
        queued = []
        reload_stone = float(siege.facts.SIEGE_RELOAD_STONE)
        for order in orders:
            tok_sr = (
                led.reserve(
                    "siege_reload",
                    stone=reload_stone,
                    allow_below_defense_chest=False,
                    label="siege_reload",
                )
                if led is not None
                else None
            )
            if led is not None and tok_sr is None:
                break
            try:
                ok = self.hands.reload_siege(order.target_id, by_tribe=order.by_tribe)
            except hands.NotStamped:
                if tok_sr is not None:
                    led.release(tok_sr)
                self.halt(tick, "Der Befehl zum Nachladen")
                return queued
            except Exception:
                if tok_sr is not None:
                    led.release(tok_sr)
                raise
            if ok:
                actual_stone = reload_stone
                if tok_sr is not None:
                    led.commit(
                        tok_sr,
                        actual_stone=actual_stone,
                        balance_already_deducted=True,
                    )
                self._deduct_materials(picture, stone=int(actual_stone))
                self._sync_ledger_observed_deduction(stone=actual_stone)
                if not order.by_tribe:
                    self._reserve_siege_reload(order.target_id, tick=tick)
                queued.append(order)
                self.note(
                    "order",
                    tick,
                    verb="reload_siege",
                    purpose="siege",
                    target=order.target_id,
                    by_tribe=order.by_tribe,
                    boulders_added=order.boulders_added,
                    answer="queued",
                )
            elif tok_sr is not None:
                led.release(tok_sr)
        return queued

    def garrison_fortifications(
        self,
        tick,
        picture,
        gatehouses,
        towers,
        wall_positions=(),
        enemy_lords=(),
        min_gate_guards=None,
        assassin_threat=None,
        dispatch=True,
    ):
        """Assign stand-ground gatehouse & attached-tower garrisons via `fortress.plan_garrison_assignments`."""
        if self.stopped:
            return []
        has_attached_tower = any(t.get("attached") is True for t in towers)
        if picture.get("home") is None or (not gatehouses and not has_attached_tower):
            if dispatch:
                self.garrison_orders = []
                self.last_garrison_sig = None
                self._garrison_targets.clear()
                self._last_garrison_walk_ok = True
            return []
        home = tuple(picture["home"])
        keeps = picture.get("keeps") or {}
        enemy_keeps = [tuple(keeps[e]) for e in picture.get("enemies", ()) if e in keeps]
        threat_origin = (
            min(enemy_keeps, key=lambda t: army.distance(home, t)) if enemy_keeps else home
        )
        orders = fortress.plan_garrison_assignments(
            ranged_units=picture["army"]["ranged"],
            melee_units=picture["army"]["melee"],
            gatehouses=gatehouses,
            towers=towers,
            keep_tile=home,
            threat_origin=threat_origin,
            wall_positions=list(wall_positions),
            enemy_lords=enemy_lords,
            min_gate_guards=min_gate_guards,
            assassin_threat=assassin_threat,
        )
        if not dispatch:
            return orders
        self._last_garrison_walk_ok = True
        if self.hands is None or not orders:
            self.garrison_orders = []
            self.last_garrison_sig = None
            self._garrison_targets.clear()
            if self.hands is None and orders:
                self._last_garrison_walk_ok = False
            return orders
        positions = picture.get("positions") or {}
        fort_footprints = {
            b["id"]: frozenset(fortress.building_footprint(b["tile"], b["type"]))
            for b in (*gatehouses, *towers)
            if "id" in b and "tile" in b and "type" in b
        }
        walks = []
        moving_pairs = []
        confirmed_by_order = {}
        for order_idx, order in enumerate(orders):
            try:
                self.hands.stance(order.unit_ids, order.stance)
            except hands.NotStamped:
                self.halt(tick, "Der Haltungsbefehl")
                self._last_garrison_walk_ok = False
                self.garrison_orders = []
                return orders
            dest = tuple(order.destination)
            fp = fort_footprints.get(order.building_id, ())
            need_walk = [
                nr
                for nr in order.unit_ids
                if nr not in positions
                or (army.distance(positions[nr], dest) > 2 and tuple(positions[nr]) not in fp)
            ]
            need_walk_set = set(need_walk)
            confirmed_by_order[order_idx] = [nr for nr in order.unit_ids if nr not in need_walk_set]
            if need_walk:
                walks.append((need_walk, "walk", dest))
                moving_pairs.append((order_idx, need_walk, dest))

        def _commit_confirmed():
            confirmed_orders = []
            for idx, ord_obj in enumerate(orders):
                conf_set = set(confirmed_by_order.get(idx, ()))
                if not conf_set:
                    continue
                conf_ids = tuple(nr for nr in ord_obj.unit_ids if nr in conf_set)
                if conf_ids == ord_obj.unit_ids:
                    confirmed_orders.append(ord_obj)
                else:
                    confirmed_orders.append(dataclasses.replace(ord_obj, unit_ids=conf_ids))
            self.garrison_orders = confirmed_orders
            confirmed_units = {nr for ord_obj in confirmed_orders for nr in ord_obj.unit_ids}
            for nr in list(self._garrison_targets):
                if nr not in confirmed_units:
                    del self._garrison_targets[nr]

        if walks:
            try:
                walk_answers = self.hands.order(walks)
            except hands.NotStamped:
                self.halt(tick, "Der Besatzungsbefehl")
                self._last_garrison_walk_ok = False
                _commit_confirmed()
                return orders
            except hands.NoAnswer:
                self._last_garrison_walk_ok = False
                _commit_confirmed()
                raise
            if not walk_answers:
                self._last_garrison_walk_ok = False
            elif isinstance(walk_answers, (list, tuple)):
                all_ok = len(walk_answers) == len(moving_pairs)
                for i, (order_idx, unit_ids, dest) in enumerate(moving_pairs):
                    if i >= len(walk_answers):
                        all_ok = False
                        continue
                    res = walk_answers[i]
                    if isinstance(res, hands.Told) or hasattr(res, "answer"):
                        ok = getattr(res, "answer", None) == "queued"
                        raw_dest = getattr(res, "spot", None)
                        if raw_dest is None:
                            raw_dest = getattr(res, "to", None)
                        if raw_dest is None:
                            raw_dest = getattr(res, "tile", None)
                        actual_dest = tuple(raw_dest) if raw_dest is not None else dest
                    else:
                        ok = False
                        actual_dest = dest
                    if ok:
                        for nr in unit_ids:
                            self._garrison_targets[nr] = (actual_dest, tick)
                        confirmed_by_order[order_idx].extend(unit_ids)
                    else:
                        all_ok = False
                self._last_garrison_walk_ok = all_ok
            elif (isinstance(walk_answers, hands.Told) or hasattr(walk_answers, "answer")) and len(
                moving_pairs
            ) == 1:
                ok = getattr(walk_answers, "answer", None) == "queued"
                self._last_garrison_walk_ok = ok
                if ok:
                    raw_dest = getattr(walk_answers, "spot", None)
                    if raw_dest is None:
                        raw_dest = getattr(walk_answers, "to", None)
                    if raw_dest is None:
                        raw_dest = getattr(walk_answers, "tile", None)
                    order_idx, unit_ids, dest = moving_pairs[0]
                    actual_dest = tuple(raw_dest) if raw_dest is not None else dest
                    for nr in unit_ids:
                        self._garrison_targets[nr] = (actual_dest, tick)
                    confirmed_by_order[order_idx].extend(unit_ids)
            else:
                self._last_garrison_walk_ok = False
        _commit_confirmed()
        return orders

    def _dispatch_focus_fire_assignments(self, tick, assignments):
        """Dispatch an exact `{shooter_id: target_id}` focus-fire delta grouped by target."""
        if not assignments or self.hands is None:
            return
        by_target = {}
        for shooter_id, target_id in sorted(assignments.items()):
            by_target.setdefault(target_id, []).append(shooter_id)
        orders = [
            (unit_ids, "unit", target_id) for target_id, unit_ids in sorted(by_target.items())
        ]
        try:
            self.hands.order(orders)
        except hands.NotStamped:
            self.halt(tick, "Der Fokusfeuerbefehl")
            return
        tel = getattr(self, "_seat_telemetry", None)
        if tel is not None:
            tel["dispatches"] = int(tel.get("dispatches", 0)) + len(orders)

    def focus_fire_ranged(
        self, tick, picture, enemies=None, dispatch=True, *, protected_shooters=None
    ):
        """Assign overkill-aware ranged focus-fire targets via `tactics.assign_focus_fire`."""
        if self.stopped:
            return {}
        positions = picture.get("positions") or {}
        kinds = picture.get("kinds") or {}
        shooters = [
            {
                "nr": nr,
                "type": kinds.get(nr, army.ARAB_ARCHER),
                "x": positions[nr][0],
                "y": positions[nr][1],
            }
            for nr in picture["army"]["ranged"]
            if nr in positions
        ]
        if enemies is not None:
            enemy_rows = list(enemies)
        else:
            hostile = picture.get("hostile") or {}
            hostile_kinds = picture.get("hostile_kinds") or {}
            hostile_hp = dict(picture.get("hostile_health") or {})
            lords_hp = picture.get("lords_health") or {}
            enemy_lords = picture.get("enemy_lords")
            if isinstance(enemy_lords, dict):
                for owner, lord_nr in enemy_lords.items():
                    if lord_nr not in hostile_hp and owner in lords_hp:
                        hostile_hp[lord_nr] = lords_hp[owner]
            enemy_rows = [
                {
                    "nr": nr,
                    "type": hostile_kinds.get(nr, army.ARAB_SWORDSMAN),
                    "x": pos[0],
                    "y": pos[1],
                    **({"hp": hostile_hp[nr]} if nr in hostile_hp else {}),
                }
                for nr, pos in hostile.items()
            ]
        ff_kw = {
            "own_keep": tuple(picture["home"]) if picture.get("home") is not None else None,
            "rules": self.rules,
            "fight": self._live_fight(),
        }
        if protected_shooters is not None and _accepts_kwarg(
            tactics.assign_focus_fire, "protected_shooters"
        ):
            ff_kw["protected_shooters"] = protected_shooters
        assignments = tactics.assign_focus_fire(shooters, enemy_rows, **ff_kw)
        self.focus_fire_map = assignments
        if dispatch and self.hands is not None and assignments:
            self._dispatch_focus_fire_assignments(tick, assignments)
        return assignments

    def send_allied_tribute(self, tick, picture, requests, reserves=None):
        """Plan & dispatch F3 allied-only resource transfers via `diplomacy.plan_allied_tribute`."""
        if self.stopped or self.hands is None or self.slot is None:
            return [], []
        teams = picture.get("teams") or {}
        my_team = picture.get("team")
        allies = picture.get("allies") if picture.get("allies") is not None else self._allies
        raw_goods = dict(picture.get("goods") or {})
        gold_rt = siege.facts.WARE_RT["GOLD"]
        if gold_rt in raw_goods:
            raw_goods[gold_rt] = max(0, int(raw_goods[gold_rt]) - getattr(self, "_tick_spent", 0))
        elif "gold" in picture:
            raw_goods[gold_rt] = max(0, int(picture["gold"]) - getattr(self, "_tick_spent", 0))
        decisions = diplomacy.plan_allied_tribute(
            sender_slot=self.slot,
            teams=teams,
            sender_goods=raw_goods,
            requests=requests,
            reserves=reserves,
            my_team=my_team,
            allies=allies,
        )
        verified_allies = {
            slot
            for slot in set(teams) | set(allies or ())
            if diplomacy.is_verified_ally(self.slot, slot, teams, my_team=my_team, allies=allies)
        }
        sent = []
        for dec in decisions:
            if not dec.allowed:
                continue
            try:
                ok = self.hands.send_goods(
                    dec.receiver_slot, dec.ware, dec.amount, allies=verified_allies
                )
            except hands.NotStamped:
                self.halt(tick, "Der Tributbefehl")
                return decisions, sent
            if ok:
                if dec.ware == gold_rt:
                    amt = int(dec.amount)
                    self._tick_spent = getattr(self, "_tick_spent", 0) + amt
                    # Opus Team: record tribute in BOTH `self.paid` AND `self.ledger.record_tribute`
                    # so monthly income estimation never drops after sending allied gold tribute!
                    self.paid.append((tick, amt))
                    led = getattr(self, "ledger", None)
                    if led is not None and hasattr(led, "record_tribute"):
                        led.record_tribute(
                            float(amt),
                            command_id=self._next_ledger_cmd_id("tribute"),
                            balance_already_deducted=False,
                            expires_at=int(tick) + 1,
                        )
                sent.append(dec)
                self.note(
                    "order",
                    tick,
                    verb="send_goods",
                    purpose="tribute",
                    to=dec.receiver_slot,
                    ware=dec.ware,
                    amount=dec.amount,
                    answer="queued",
                )
        return decisions, sent

    def press_on(self, tick):
        """Until her next look her quick hand keeps those going who are out for something (hands.Press): it learns here who that is
        and at what each of them has been sent. And into the record how many had to hear their order again since her last look."""
        if self.press is None or self.stopped:
            return
        goals = {
            nr: hands.Goal(WHAT[goal[0]], goal[1], goal[2], goal[3], *goal[4:])
            if len(goal) > 4
            else hands.Goal(WHAT[goal[0]], goal[1], goal[2], goal[3])
            for nr, goal in self.council.goals().items()
        }
        if hasattr(self.press, "epoch"):
            epoch = self._press_epoch
            self.press.send_out(self.slot, goals, epoch=epoch, tick=tick)
            self.press.stay(self.slot, self.council.stays(), epoch=epoch, tick=tick)
            self.press.weave(self.slot, self.council.weaves(), epoch=epoch, tick=tick)
        else:
            self.press.send_out(self.slot, goals)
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
        self.say(
            "Takt %d: Ihre Meuchelmörder bisher: %d zogen los, %d sind gefallen. %d Gebäude haben sie abgerissen. Das hat "
            "die Gegner rund %d Gold gekostet." % (tick, *now, worth)
        )
        self.note(
            "event",
            tick,
            name="strikes",
            sent=tally["sent"],
            lost=tally["lost"],
            razed=sorted(map(list, tally["razed"].items())),
            worth=worth,
        )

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
        worth = sum(self._soldier_worth(kind) for kind in kinds)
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
                    "Takt %d: %d Schwertkämpfer %s sich direkt neben ihren Lord, %d %s es werden. Platz %s %s jetzt "
                    "%d Meuchelmörder haben, und die sieht man erst kurz vorher."
                    % (
                        tick,
                        here,
                        "stellt" if here == 1 else "stellen",
                        men,
                        "soll" if men == 1 else "sollen",
                        " und ".join(map(str, his)),
                        "kann" if len(his) == 1 else "können zusammen",
                        number,
                    )
                )
            return
        if because["reason"] in (
            "campaign_assault",
            "campaign_harass",
            "riders_harass",
            "riders_approach",
            "riders_kite",
            "riders_retreat",
        ):
            place = because.get("place", because.get("against"))
            if place is not None and self.once_for(
                because["reason"], (place, tick // economy.MONTH_TICKS)
            ):
                kind_txt = (
                    "Heeresstoß gegen Platz %d"
                    if because["reason"] == "campaign_assault"
                    else "berittener Störangriff gegen Platz %d"
                )
                self.say(
                    "Takt %d: %d Kämpfer rücken aus (%s)."
                    % (tick, len(order["units"]), kind_txt % place)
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
                because.get("place", because.get("against")),
                order.get("building") or order.get("target"),
            )
            if about in self.said_of.setdefault(mode, set()):
                return
            self.said_of[mode].add(about)
        else:
            about = (
                because["reason"],
                because.get("place", because.get("against")),
                order.get("building"),
            )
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
        wanted = self.council.strikes.offer(picture)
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
            return "Takt %d: %d Meuchelmörder %s bei Platz %d ab: %s." % (
                tick,
                sent,
                "reißt" if one else "reißen",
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
        full_lord = int(self._live_fight()["health"].get(army.LORD, LORD_HEALTH))
        health = round(100 * picture["lord_unit"]["health"] / full_lord)
        self.say(LORD_LINES[reason] % {"tick": tick, "place": place, "health": health})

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
                self._forget_worker_hunt(units)
                continue
            go.append((order, what, aim, first))
        if not go:
            return
        if self.press is not None:  # what her quick hand would still tell them is out of date now
            self.press.let_be(self.slot, {nr for order, *_ in go for nr in order["units"]})
        try:
            answers = self.hands.order([(order["units"], what, aim) for order, what, aim, _ in go])
        except hands.NoAnswer:
            for order, *_ in go:
                self.council.forget(order["units"])
                self._forget_worker_hunt(order["units"])
            raise
        except hands.NotStamped:
            answers = [hands.Told("not_stamped")] * len(go)
        if self.hands.stopped:
            units, ticks = self.hands.stopped
            self.note("event", tick, name="halted", units=units, ticks=ticks)
        tel = getattr(self, "_seat_telemetry", None)
        if tel is not None:
            tel["dispatches"] = int(tel.get("dispatches", 0)) + sum(
                1 for told in answers if getattr(told, "answer", None) == "queued"
            )
        for (order, what, aim, first), told in zip(go, answers, strict=True):
            verb, units = order["verb"], order["units"]
            line = {name: order[name] for name in ("verb", "mode", "units", "because")}
            if what in hands.TO_A_TILE:
                line["around"] = list(aim)
                line["to"] = None if told.spot is None else list(told.spot)
                if what == "run":
                    line["runs"] = True
            else:
                line[army.AIM[verb]] = list(aim) if what in ("dig", "fill") else aim
            self.note("order", tick, **line, answer=told.answer)
            if told.answer == "no_way":
                self.no_way[verb, tuple(aim)] = first
                if (order.get("because") or {}).get("role") == "worker_hunt":
                    aim_nw = (int(aim[0]), int(aim[1]))
                    units_set_nw = {int(u) for u in units}
                    wh_d_nw = getattr(self, "_worker_hunt_dest", None) or {}
                    wh_m_nw = getattr(self, "_worker_hunt_mode", None) or {}
                    others_marching_to_aim = any(
                        o not in units_set_nw
                        and wh_m_nw.get(o) == "move"
                        and d == aim_nw
                        and o in positions
                        for o, d in wh_d_nw.items()
                    )
                    if not others_marching_to_aim:
                        wh_nw = getattr(self, "_worker_hunt_no_way", None)
                        if wh_nw is None:
                            wh_nw = self._worker_hunt_no_way = set()
                        wh_nw.add(aim_nw)
                self.council.forget(units)
                self._forget_worker_hunt(units)
                self.once(
                    "Takt %d: Das Spiel nimmt bei (%d,%d) kein Feld als Ziel an. Die Einheiten bleiben, wo sie sind."
                    % ((tick,) + tuple(aim))
                )
            elif told.answer == "refused":
                if what in hands.TO_A_TILE:
                    self.council.forget(units)
                self._forget_worker_hunt(units)
                self.once(
                    "Takt %d: Die Lord-Sperre des Befehlskanals hat den Angriff auf Einheit %s verworfen."
                    % (tick, aim)
                )
            elif told.answer == "not_stamped":
                self._forget_worker_hunt(units)
            elif told.answer == "queued" and what in hands.TO_A_TILE:
                self.no_way.pop((verb, tuple(aim)), None)
                aim_t = (int(aim[0]), int(aim[1]))
                spot_t = (int(told.spot[0]), int(told.spot[1])) if told.spot is not None else None
                wh_nw = getattr(self, "_worker_hunt_no_way", None)
                if wh_nw is not None:
                    if spot_t is None or spot_t == aim_t:
                        wh_nw.discard(aim_t)
                    if spot_t is not None:
                        wh_nw.discard(spot_t)
                if spot_t is not None and (order.get("because") or {}).get("role") == "worker_hunt":
                    wh_sp = getattr(self, "_worker_hunt_spot", None)
                    if wh_sp is None:
                        wh_sp = self._worker_hunt_spot = {}
                    wh_d_map = getattr(self, "_worker_hunt_dest", None) or {}
                    for u in units:
                        ui = int(u)
                        if ui in wh_d_map:
                            wh_sp[ui] = spot_t
                self.council.taken(units, told.spot)
            elif told.answer == "queued" and what in hands.AT_UNITS:
                self.council.queued(aim, told.place)
        if answers[0].answer == "not_stamped":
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
            cache = self.match_cache
            if cache is not None:
                # Reuse same-week baeume.txt across sibling seats when farm count did not change;
                # if a new farm just appeared, only reuse same-tick baeume.txt so the new farm's trees are read.
                same_week = self.season is not None and self.season[0][1] == len(self.farms)
                trees = cache.orchards(self.hands, self.read_file, tick, same_week=same_week)
            else:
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
            if not self.trees_read:
                self._read_tree_logs()
            return self.hut_place() or self.home
        stores = self.stores + self.ordered_at(growth.GRANARY)
        if code in (growth.APPLE_FARM, works.DAIRY_FARM, works.HUNTER) and stores:
            return hands.nearest(stores, self.home)
        if code == growth.GRANARY and self.fields is not None:
            # with no fertile ground of her own it stands at her keep
            return self.granary_at or self.home
        if code == growth.GRANARY and growth.APPLE_FARM not in self.no_place:
            farm, test = self.table[growth.APPLE_FARM], self.allowed(growth.APPLE_FARM)
            try:
                return (
                    self.hands.place(farm, self.home, (), self.reach, test, self.known_places)
                    or self.home
                )
            except hands.NoAnswer:
                return (
                    self.home
                )  # no answer about the farms: the granary is not kept waiting for it
        if code == works.QUARRY:
            stone = self.open_deposits("stone")
            if stone:
                return hands.nearest(stone, self.depot())
        if code == works.IRON_MINE:
            iron = self.open_deposits("iron")
            if iron:
                return hands.nearest(iron, self.depot())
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

    def living_quarter(self):
        """The tile her hovels and her market are looked for around: where nothing else needs the ground (divide), else on
        the side of her keep away from her stockpile (layout.quarter), and there her inns too. Found once for a match, at
        her first view with her stockpile in the list: a view without the list must not send a house to her keep."""
        if self.quarter_at is None and self.piles:
            self.quarter_at = layout.quarter(self.home, hands.nearest(self.piles, self.home))
        return self.quarter_at or self.home

    def _read_tree_logs(self):
        """Read `abzug/baeume.txt` ONCE into both `self.tree_logs` and `self.trees` (zero extra queries)."""
        cache = self.match_cache
        tick = getattr(self, "_tick", 0)
        if cache is not None:
            raw_logs = cache.tree_logs(self.hands, self.read_file, tick)
        elif hasattr(self.hands, "tree_logs"):
            raw_logs = self.hands.tree_logs(self.read_file)
        else:
            raw_trees = self.hands.tree_list(self.read_file)
            raw_logs = [(t, 9) for t in raw_trees]
        self.tree_logs = list(raw_logs)
        self.trees = [tile for tile, _rest in raw_logs]
        self.trees_read = True
        self._trees_tick = tick
        return self.tree_logs

    def _forest_stores(self):
        """Stockpile/depot entrance tiles used by `forest.Forest` & `forest.Season`."""
        if self.wood_at:
            return list(self.wood_at)
        if self.piles:
            return list(self.piles)
        depot = self.depot()
        return [depot] if depot is not None else []

    def hut_place(self, *, ticks=None, force_forest=False):
        """Choose the highest-marginal-wood tree site via `forest.Forest` (bounded `max_evals=64`)
        and `layout.hut_doors()` (recorded `ex/ey` or `(1, 3)` fallback), keeping clean fallback to
        `self.tree_with_room()` during opening, zero-hut collapse recovery, or when log counts are absent."""
        if not self.tree_logs:
            return self.tree_with_room()
        if not force_forest and (
            not self.settled or self.opening or (not self.huts and not self.ordered_at(growth.HUT))
        ):
            return self.tree_with_room()
        stores = self._forest_stores()
        if not stores:
            return self.tree_with_room()
        granaries = self.stores + self.ordered_at(growth.GRANARY) if self.fields is None else []
        all_tiles = [tile for tile, _rest in self.tree_logs]
        candidates = layout.for_huts(all_tiles, self.home or stores[0], granaries, self.reach)
        if self.full_trees:
            candidates = [t for t in candidates if t not in self.full_trees]
        if not candidates:
            return self.tree_with_room()
        huts_all = list(self.huts or ()) + list(self.ordered_at(growth.HUT))
        doors = layout.hut_doors(huts_all, recorded=self.hut_doors_map)
        horizon = float(mason.PAYS_BACK if ticks is None else ticks)
        f = forest.Forest(
            dict(self.tree_logs),
            stores,
            doors,
            horizon,
            rules=self.rules,
        )
        ranked = f.best(candidates, sure=1, max_evals=forest.DEFAULT_MAX_BEST_EVALS)
        if ranked:
            return ranked[0][1]
        return self.tree_with_room()

    def relocate_hut(self, view, picture, seen):
        """Safe one-at-a-time woodcutter hut relocation per Astra's contract:
        - At most 1 relocation per economic month (`self._relocate_month != month`).
        - Never during opening (`not self.settled or self.opening`) or zero-hut collapse recovery.
        - Never tears down the last productive hut (`len(self.hut_numbers) <= 1`).
        - Requires a verified profitable alternative (bounded `marginal_losses(max_evals=8)` vs
          `best(max_evals=64)`), adequate replacement resources, and NO immediate enemy threat.
        - NEVER mutates `self.huts_gone` before observed demolition in a subsequent `castle_seen`!
        """
        if (
            self.stopped
            or picture.get("blind")
            or not self.settled
            or self.opening
            or self._relocating_hut is not None
            or len(self.hut_numbers) <= 1
            or not self.tree_logs
            or growth.HUT not in self.cost
            or growth.HUT not in self.price
        ):
            return False
        tick = int(view.get("tick", picture.get("tick", 0)))
        if tick < economy.MONTH_TICKS:
            return False
        month = tick // economy.MONTH_TICKS
        if self._relocate_month == month:
            return False
        hut_wood = int(self.cost[growth.HUT])
        hut_gold = int((self.price.get(growth.HUT) or {}).get("gold", 0))
        if picture.get("wood", 0) < 2 * hut_wood or picture.get("gold", 0) < hut_gold:
            return False
        stores = self._forest_stores()
        if not stores:
            return False
        hut_corners = sorted(self.hut_numbers.keys())
        doors = layout.hut_doors(hut_corners, recorded=self.hut_doors_map)
        fear_lvl = int(picture.get("fear_level", 0) or 0)
        horizon = float(economy.MONTH_TICKS * 4)
        f = forest.Forest(
            dict(self.tree_logs),
            stores,
            doors,
            horizon,
            rules=self.rules,
            fear_level=fear_lvl,
        )
        # Protect last productive hut: at least 2 huts must exist and at least 1 other must produce wood.
        brought = f.brought
        losses = f.marginal_losses(max_evals=forest.DEFAULT_MAX_MARGINAL_EVALS, exact=True)
        if not losses:
            return False
        loss_wood, worst_idx = losses[0]
        if sum(1 for i, w in enumerate(brought) if i != worst_idx and w > 0.0) < 1:
            return False
        granaries = self.stores + self.ordered_at(growth.GRANARY) if self.fields is None else []
        all_tiles = [tile for tile, _rest in self.tree_logs]
        if not all_tiles:
            return False
        worst_door = doors[worst_idx]
        # Never tear down a hut that still has live fellable trees right at its door (within AT_A_TREE).
        if min(layout.distance(worst_door, t) for t in all_tiles) <= layout.AT_A_TREE:
            return False
        cands = [
            t
            for t in layout.for_huts(all_tiles, self.home or stores[0], granaries, self.reach)
            if t not in self.full_trees
        ]
        if not cands:
            return False
        best_sites = f.best(cands, sure=1, max_evals=forest.DEFAULT_MAX_BEST_EVALS)
        if not best_sites:
            return False
        best_wood, best_tree = best_sites[0]
        if best_wood <= 0.0 or loss_wood > 0.25 * best_wood:
            return False
        gain_wood_per_month = (best_wood - loss_wood) / 4.0
        if gain_wood_per_month <= 0.0:
            return False
        # Require verified net economic profitability over 3 months vs replacement cost
        gain_gold = self.wood_gold(gain_wood_per_month, picture) * 3.0
        replace_cost = float(self.price_of(growth.HUT))
        if gain_gold <= max(10.0, replace_cost):
            return False
        worst_corner = hut_corners[worst_idx]
        worst_nr = self.hut_numbers[worst_corner]
        if self.foe_near(view, picture, seen, worst_corner) or self.foe_near(
            view, picture, seen, best_tree
        ):
            return False
        try:
            taken = self.hands.tear_down(worst_nr)
        except hands.NotStamped:
            self.halt(tick, "Der Abriss einer Holzfällerhütte")
            return False
        if not taken:
            return False
        # Record pending demolition ONLY; `self.huts_gone` increments ONLY upon observed removal!
        self._relocating_hut = (worst_corner, worst_nr, tick)
        self._relocate_month = month
        self.note(
            "event",
            tick,
            name="huts_torn_down",
            place=list(best_tree),
            huts=[list(worst_corner)],
        )
        return True

    def tree_with_room(self):
        """The tree her next woodcutter's hut goes to, from the trees she last read; None when no tree in her reach has
        room for one (ai/brain/layout.py, grove). The huts and the granary she has ordered count like the ones that
        stand. Remembered until one of these changes: a go of several buildings asks for it at every one of them."""
        trees = self.trees or []
        depot = self.depot()
        now = (
            # with the places of her farms kept free (divide) a hut may stand near her granary
            self.stores + self.ordered_at(growth.GRANARY) if self.fields is None else [],
            self.huts + self.ordered_at(growth.HUT),
            dict(self.hut_tree),
            set(self.full_trees),
            depot,
        )
        if self.grove_seen is None or self.grove_seen[0] is not trees or self.grove_seen[1] != now:
            stores, huts, ordered, full, depot = now
            tree = layout.grove(trees, self.home, stores, huts, self.reach, ordered, full, depot)
            self.grove_seen = (trees, now, tree)
        return self.grove_seen[2]

    def open_deposits(self, kind):
        """Deposit tiles of `kind` ('stone' or 'iron') in her reach that are not covered by a standing
        quarry or iron-mine footprint (from gebaeude.txt already in memory)."""
        tiles = (self.deposits or {}).get(kind) or ()
        if not tiles:
            return []
        boxes = self._quarry_boxes if kind == "stone" else self._mine_boxes
        if not boxes:
            return list(tiles)
        xs = [t[0] for t in tiles]
        ys = [t[1] for t in tiles]
        min_x, max_x, min_y, max_y = min(xs), max(xs), min(ys), max(ys)
        covered = set()
        for x, y, side in boxes:
            if x + side > min_x and x <= max_x and y + side > min_y and y <= max_y:
                for dy in range(side):
                    for dx in range(side):
                        covered.add((x + dx, y + dy))
        if not covered:
            return list(tiles)
        return [t for t in tiles if t not in covered]

    def has_site(self, code):
        """Whether the map has what this workplace needs: a tree with room, stone, iron ore, a quarry of hers."""
        if code == growth.HUT:
            return (
                self.hut_place() if getattr(self, "tree_logs", None) else self.tree_with_room()
            ) is not None
        if code == works.QUARRY:
            return bool(self.open_deposits("stone"))
        if code == works.IRON_MINE:
            return bool(self.open_deposits("iron"))
        if code == works.PITCH_RIG and "pitch" in (self.deposits or {}):
            return bool(self.open_deposits("pitch"))
        if code == works.OX_TETHER:
            # it goes to the stone pile of a quarry (site): not before the eye shows that one
            return bool(self.quarries) and not self.ordered_at(works.QUARRY)
        return True

    def piles_without_ox(self):
        """The stone piles of her quarries that want a tether (layout.untethered): the ones she has ordered count."""
        tethers = self.tethers + self.ordered_at(works.OX_TETHER)
        return layout.untethered(self.stone_piles, tethers, ground.OX_LOAD, works.OXEN_PER_QUARRY)

    def with_oxen(self, have):
        """Her buildings as her stone chain is to count them (works.stage): with every tether her quarries take while
        no stone pile wants one - the chain goes on with its next quarry - and with one too few while two loads wait
        on a pile that wants one, though she has as many as her quarries take; no more than one a quarry beyond that."""
        quarries = have.get(works.QUARRY, 0)
        if not len(self.stone_piles) >= quarries > 0:
            return have
        wanting, enough = self.piles_without_ox(), works.OXEN_PER_QUARRY * quarries
        if not wanting:
            return dict(have, **{works.OX_TETHER: enough})
        lying = dict(self.stone_piles)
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
        listed = (self.corners or {}).get(self.types.get(code), ())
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
        eco_rules = self._eco_rules()
        chains = self.active_chains()
        works_tbl = self.active_works()
        store_map = self.active_store()
        have, goods = self.with_oxen(s["have"]), picture["goods"]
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
        # OpenSHC processFoodConsumption + UpdateHunter caps:
        # - Cap emergency food-survival bypass so raids/noise never spam 50+ redundant farms
        # - Cap total hungry-forced farms at population/5 + 4 (enough for Double Rations + margin)
        # - Cap Hunter Huts at 4 (finite map deer herds yield 0 marginal meat beyond ~4 huts)
        pop_now = int(picture.get("population", s.get("population", 0)) or 0)
        food_survival_cap = max(4, min(14, pop_now // 8 + 2))
        food_hungry_cap = max(8, pop_now // 5 + 4)
        hungry = self.hungry(picture) and total_food_farms < food_hungry_cap
        live_fight = self._live_fight()
        # OpenSHC UpdateKeep halts peasant arrivals at 24 idle campfire peasants.
        # When peasants pile up (>=16 free) while weapon workshops are scarce (<4) and we are not
        # under active attack, allow high-ROI workshops to build from real treasury cash so eco
        # never stalls behind negative strike-wait budgets.
        standing_shops = sum(have.get(c, 0) for c in WORKSHOPS)
        campfire_shop_unblock = (
            growth.free(s) >= 16
            and standing_shops < 4
            and not any((picture.get("approaching") or {}).values())
            and not army.battle.outmatched_at_home(picture, (), live_fight)
        )
        offers, trying, bare, clear, candidate_dists = {}, [], {}, {}, {}
        for ware, stages in chains.items():
            if self.value(ware) is None and any(have.get(code) for code in stages):
                trying.append(ware)  # begun, and no number yet
            if ware in without or ware not in self.prices:
                continue
            dist = self._estimate_chain_distance(ware)
            code = works.stage(
                ware,
                have,
                goods,
                self.piled,
                rules=eco_rules,
                dist=dist if eco_rules is not None else None,
            )
            if code not in self.price:
                continue
            if code == works.HUNTER and have.get(works.HUNTER, 0) >= 4:
                continue
            price = self.price[code]
            if code in self.no_place or not self.has_site(code):
                continue
            # Survival override for food chains on balances where farms cost gold (e.g. Ascension):
            # an empty or starving granary cannot wait behind military chest reservations, up to cap.
            food_survival = (
                ware in works.FOOD
                and total_food_farms < food_survival_cap
                and (hungry or not has_food_farm)
            )
            shop_unblock = (
                campfire_shop_unblock
                and ware in WORKSHOPS.values()
                and self.comes_back(code, ware)
                and (picture["gold"] - army.GOLD_RESERVE) >= price["gold"]
            )
            if price["gold"] and not food_survival and not self.comes_back(code, ware):
                continue
            if food_survival and price["gold"]:
                floor = 0 if (not has_food_farm or picture["food"] <= 10) else army.GOLD_RESERVE
                if picture["gold"] - floor < price["gold"]:
                    continue
            elif not shop_unblock and not self.affords(code, ware, picture):
                continue
            if not self.can_cover_materials(picture, price):
                continue
            # a carrier is asked for only while a workplace it serves has too few: every one of them is wanted
            new = not have.get(code) or "serves" in works_tbl[code]
            store, shop = store_map.get(code), code
            if store and not have.get(store):  # the store its ware lies in comes first
                if store in self.no_place or store not in self.price:
                    continue
                code, new = store, True
            if ware in WORKSHOPS.values():
                if not shop_unblock and not self.affords(
                    shop, ware, picture, self.growth_gold(picture)
                ):
                    continue
                # a workshop and its armoury stand on the ground laid out for them (lay_out), or not at all
                place, best = self.shop_place(code, ware)
                if self.next_shop(ware) is None or place is None and best is None:
                    continue
                if best is not None:
                    bare[ware], clear[ware] = place, best
            offers[ware] = {"code": code, "wood": self.price[code]["wood"], "new": new}
            if dist is not None:
                candidate_dists[ware] = dist
        distance_sensitive = (
            works.WOOD,
            works.FRUIT,
            works.CHEESE,
            works.MEAT,
            works.STONE,
            works.IRON,
            works.PITCH,
            works.BREAD,
            works.ALE,
        )
        use_dist_val = self.home is not None and (
            getattr(self, "_use_physics_priors", False) or self._is_non_vanilla()
        )
        worths = {}
        for ware in chains:
            if use_dist_val and ware in distance_sensitive and ware in candidate_dists:
                months_hist = self.sums.get(ware)
                if months_hist and sum(months_hist[-RECENT:]) <= 0.0:
                    worths[ware] = 0.0
                else:
                    worths[ware] = self.value(ware, way=candidate_dists[ware])
            else:
                worths[ware] = self.value(ware)
        # the price of a workshop is gold and has to come back: what is left of its worth beside that counts against
        # the others
        payback_m = self._effective_payback_months()
        share = {
            ware: self.price_of(code) / payback_m
            for code, ware in WORKSHOPS.items()
            if code in self.price
        }
        # Wire Mind `economy_intent.action` & `supply_mode` into live workplace selection priorities
        choice_directives = self._mind_directives()
        mind_econ = (
            self.mind_decision.economy_intent
            if self.mind_decision is not None and self.mind_decision.economy_intent is not None
            else None
        )
        mind_econ_action = mind_econ.action if mind_econ is not None else None
        mind_supply_mode = str(
            choice_directives.get("supply_mode")
            or (mind_econ.params.get("supply_mode", "") if mind_econ is not None else "")
            or ""
        )
        if mind_econ_action == "expand_food_production" and total_food_farms < food_hungry_cap:
            hungry = True
        for ware in share:
            if worths.get(ware) is not None and ware in offers:
                worths[ware] -= share[ware]
                if self.mind_pack is not None:
                    wp_bias = float(self.mind_pack.economy.weapon_prod_vs_merc_bias)
                    worths[ware] *= 0.70 + 0.60 * wp_bias
                if (
                    mind_econ_action == "build_weapon_workshops"
                    or mind_supply_mode == "weapon_workshops"
                ):
                    worths[ware] *= 1.25
                elif (
                    mind_econ_action in ("bank_gold_for_mercs", "consolidate_treasury")
                    or mind_supply_mode == "mercenary_gold"
                ):
                    worths[ware] *= 0.65
        if mind_econ_action == "expand_woodcutters" and works.WOOD in offers:
            cur_w = worths.get(works.WOOD)
            if cur_w is not None:
                top_non_food = max(
                    (
                        v
                        for w, v in worths.items()
                        if v is not None and w in offers and w not in works.FOOD and w != works.WOOD
                    ),
                    default=0.0,
                )
                worths[works.WOOD] = max(cur_w * 1.35, top_non_food + 1.0)
        if mind_econ_action == "consolidate_treasury":
            # Tighten discretionary gold building offers while preserving zero-gold food/wood/raw chains
            for ware in list(offers):
                code = offers[ware]["code"]
                if (
                    (ware not in works.FOOD or not hungry)
                    and ware != works.WOOD
                    and (self.price.get(code) or {}).get("gold", 0) > 0
                ):
                    del offers[ware]
        # hungry computed above before food-survival affordability check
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

    def comes_back(self, code, ware):
        """Whether the price of a workplace that costs gold comes back: what its crew brings in DURABLE_MONTHS by
        her books is at least its gold and its wood at what the market takes for wood. True for a chain she has no
        number for - its first workplace is a trial, and what it brings she counts.
        Daniel 25.12.2026, watching her castle, asked what all the poleturners were for: 31 on one place, 140 gold
        each, for 1 to 3 gold
        a worker and month by her own month ends."""
        value = self.value(ware)
        if value is None:
            return True
        return value * works.ALL_WORKS[code][
            "crew"
        ] * self._effective_payback_months() >= self.price_of(code)

    def wood_price(self):
        """What a piece of wood costs her at the market."""
        return (self.buying or {}).get(works.WOOD) or self.prices.get(works.WOOD, 0)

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
        """Deduct spent materials consistently from both top-level `picture` keys and `picture["goods"]`."""
        parts = (
            ("wood", works.WOOD, wood),
            ("stone", works.STONE, stone),
            ("iron", works.IRON, iron),
            ("pitch", works.PITCH, pitch),
            ("gold", corpus.schema.RT_GOLD, gold),
        )
        if "_observed_goods" not in picture and isinstance(picture.get("goods"), dict):
            picture["_observed_goods"] = dict(picture["goods"])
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
        """Whether `stone`, `iron`, and `pitch` building costs are covered by stock or buyable with spare gold."""
        stone_need = price.get("stone", 0)
        iron_need = price.get("iron", 0)
        pitch_need = price.get("pitch", 0)
        if not stone_need and not iron_need and not pitch_need:
            return True
        have_stone = self._material_stock(picture, "stone", works.STONE)
        have_iron = self._material_stock(picture, "iron", works.IRON)
        have_pitch = self._material_stock(picture, "pitch", works.PITCH)
        short_stone = max(0, stone_need - have_stone)
        short_iron = max(0, iron_need - have_iron)
        short_pitch = max(0, pitch_need - have_pitch)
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
        """Buy missing stone, iron, or pitch required to place `code` and wait for confirmation.

        Returns:
          - `False`: no non-wood materials are missing (caller may place immediately).
          - `True`: a market BUY order was issued (or is already awaiting confirmation);
            caller must wait for confirmation before issuing placement.
          - `None`: missing materials cannot be purchased right now (caller must NOT place).
        """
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
            self._record_pending_market(ware, "buy", pieces, stock_now, tick)
            self.pays(tick, pieces * unit_price, deducted=True)
            self._deduct_materials(picture, gold=pieces * unit_price)
            self._sync_ledger_observed_deduction(gold=pieces * unit_price)
            if ware in WARES:
                self.say(
                    "Takt %d: kauft %d %s am Markt (%g Gold das Stück) für %s."
                    % (tick, pieces, WARES[ware][0], unit_price, self.name(code))
                )
        return True if purchased_any else None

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
        this match, and either Mind's `retool_crossbows` directive or live margin says crossbows beat bows."""
        if not self.retool or self.retool_off or not self.prices:
            return False
        directives = self._mind_directives()
        if "retool_crossbows" in directives and directives["retool_crossbows"] is not None:
            return bool(directives["retool_crossbows"])
        return self.round_gold(works.CROSSBOWS) > self.round_gold(works.BOWS)

    def round_gold(self, ware):
        """The gold a round with this ware leaves, its wood/iron at live opportunity cost (works.a_round)."""
        return works.a_round(
            ware,
            self.prices.get(ware, 0),
            self.wood_price(),
            iron=self._iron_price(),
            rules=self.rules,
        )

    def made_of(self, ware):
        """What the workshops of this chain make: her fletchers crossbows where that pays (crossbows_pay)."""
        return works.CROSSBOWS if ware == works.BOWS and self.crossbows_pay() else ware

    def shop_gold(self, ware, place):
        """The gold a month the worker of a workshop at this place of her plan brings (works.by_place),
        using live iron opportunity cost & active `self.rules`, as far as `delivered()` bears it out."""
        made = self.made_of(ware)
        wood = self.wood_price() if self.wood_cost is None else self.wood_cost
        iron = self._iron_price()
        ways = self.shop_plan.ways[place]
        gold = works.by_place(
            made,
            ways,
            self.prices.get(made, 0),
            wood,
            economy.MONTH_TICKS,
            iron=iron,
            rules=self.rules,
        )
        return gold * self.delivered(ware)

    def delivered(self, ware):
        """The share of the pieces she reckoned of her workshops of this chain that did come in, in her last
        DELIVERED_RECENT (12) months - at most 1, and 1 until they should have brought TOLD_BY pieces: an enemy who
        kills their men, or a way her map does not know, shows here."""
        months = self.shop_months.get(ware, ())[-DELIVERED_RECENT:]
        reckoned = sum(pieces for _came, pieces in months)
        if reckoned < TOLD_BY:
            return 1
        return min(1, sum(came for came, _pieces in months) / reckoned)

    def shop_pieces(self, code, since):
        """The pieces her workshops of this type should bring in a game month under live `self.rules`:
        the ones that had finished their first round by the tick `since`."""
        ware = WORKSHOPS.get(code)
        if ware is None:
            work = works.ALL_WORKS.get(code)
            ware = work["makes"] if work is not None else None
        if ware is None or code not in self.types:
            return 0.0
        made, pieces = self.made_of(ware), 0.0
        deliv = (
            works.A_ROUND
            if self.rules is None
            else float(corpus.effective_delivery(self.rules, made, 0))
        )
        rt_has_rules = _accepts_kwarg(works.round_ticks, "rules")
        for at in (self.corners or {}).get(self.types[code], ()):
            if at not in self.shop_ways:
                continue
            ticks = (
                works.round_ticks(made, self.shop_ways[at], rules=self.rules)
                if rt_has_rules
                else works.round_ticks(made, self.shop_ways[at])
            )
            if self.shop_since.get(at, since) + ticks <= since:
                pieces += deliv * economy.MONTH_TICKS / ticks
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

    def _local_areas_from_roads(self, middle, reach):
        """Compute (area, walked) around `middle` via ONE directed multi-source BFS on `self.roads.lay()`
        (<1 ms, zero bridge calls), keyed strictly by `(map_rev, tuple(sorted(seeds)))` so one-way
        directed reachability (`Ways._link()`) is ALWAYS preserved without undirected assumptions."""
        m = self.roads.lay()
        if m is None or not hasattr(m, "link"):
            return None
        square = self.hands.square(middle, reach)
        x0, y0, x1, y1 = square["x0"], square["y0"], square["x1"], square["y1"]
        cell, on_map, clockwise, link = (
            roads.ways.cell,
            roads.ways.on_map,
            roads.ways.CLOCKWISE,
            m.link,
        )
        seeds = tuple(sorted({tuple(t) for t in self.wood_at if on_map(t) and link[cell(t)]}))
        if not seeds:
            return None
        map_rev = (id(m), getattr(self.roads, "rev", 0), getattr(m, "_rev", 0))
        if getattr(self, "_road_reach_rev", None) != map_rev:
            self._road_reach_cache = {}
            self._road_reach_rev = map_rev
        cache = self._road_reach_cache
        cache_key = (map_rev, seeds)
        visited = cache.get(cache_key)
        if visited is None:
            seed_cells = [cell(seed) for seed in seeds]
            visited = set(seed_cells)
            queue = collections.deque(seed_cells)
            while queue:
                cur = queue.popleft()
                for off in clockwise[link[cur]]:
                    nxt = cur + off
                    if nxt not in visited:
                        visited.add(nxt)
                        queue.append(nxt)
            if len(cache) >= 32:
                cache.clear()
            cache[cache_key] = visited
        walked = set()
        area = {}
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                if on_map((x, y)) and cell((x, y)) in visited:
                    area[(x, y)] = 1
                    walked.add((x, y))
                else:
                    area[(x, y)] = 0
        return area, walked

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
        opening_now = (
            self.next_of_opening(
                economy.counted(picture, view, self.slot, self.types), tick, picture=picture
            )
            is not None
            if ("units" in view and "buildings" in view)
            else False
        )
        ready = (
            built.get(economy.MARKET_TYPE)
            and built.get(economy.POST_TYPE)
            and not opening_now
            and (self.settled or not self.opening)
        )
        if not (ready and self.piles and self.wood_at and self.prices and self.deposits):
            return
        if self.shop_month == month:
            return
        stand = [at for code in WORKSHOPS for at in self.corners.get(self.types[code], ())]
        wanted = shops.WANTED - len(stand)
        if wanted <= 0:
            return
        road_map = getattr(self.roads, "map", None)
        map_rev = (
            getattr(self.roads, "rev", 0),
            getattr(road_map, "_rev", 0) if road_map is not None else 0,
        )
        laid_sig = (
            tuple(sorted(stand)),
            tuple(sorted(self.shop_refused)),
            tuple(sorted(self.piles)),
            map_rev,
        )
        if (
            self.shop_plan is not None
            and len(self.shop_plan.ways) >= wanted
            and laid_sig == self._shop_laid_sig
            and (tick - self._shop_laid_tick) < 6 * economy.MONTH_TICKS
        ):
            self.shop_month = month
            return
        self.shop_month = month
        self._shop_laid_tick = tick
        self._shop_laid_sig = laid_sig
        middle = tuple(sum(at[k] for at in self.piles) // len(self.piles) + 1 for k in (0, 1))
        reach = shops.FAR + shops.BLOCK + ground.STOCKPILE_SIDE
        maker = self.table[works.POLETURNER]
        try:
            low, signs = self.hands.free_ground(self.read_file, maker, 1, middle, reach)
            local = self._local_areas_from_roads(middle, reach)
            if local is not None:
                area, walked = local
            else:
                corner, areas = self.hands.areas(self.read_file, middle, reach)
                area = {
                    (corner[0] + i, corner[1] + j): n
                    for j, row in enumerate(areas)
                    for i, n in enumerate(row)
                }
                hers = {area.get(tile) for tile in self.wood_at} - {0, None}
                walked = {tile for tile, n in area.items() if n in hers}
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
        return {works.WOOD: worth * buying / sale}

    def evaluate_fear(self, picture):
        """Evaluate optimal fear factor level (-5..+5) under active `self.rules` & Mind fear targets."""
        base_prod = max(
            self.income() * economy.MONTH_TICKS,
            float(picture.get("population", 0)) * 2.5,
        )
        hostiles = sum(
            int(count or 0) for count in (picture.get("approaching") or {}).values()
        ) + len(picture.get("hostile") or ())
        own_assault_units = len(getattr(self.council, "campaign_out", ())) + len(
            getattr(self.council.strikes, "out", ())
        )
        mind_mil = (
            self.mind_decision.military_intent
            if self.mind_decision is not None and self.mind_decision.military_intent is not None
            else None
        )
        mind_commit = bool(mind_mil is not None and mind_mil.params.get("commit_attack", False))
        mind_striking = bool(
            mind_mil is not None
            and (
                mind_mil.action in ("defend_home", "emergency_home_defense", "launch_strike")
                or str(mind_mil.action).startswith(("focused_strike:", "multi_front_strike:"))
            )
        )
        assault_active = own_assault_units >= 4 or mind_commit or mind_striking
        combat_weight = (
            float(hostiles) * 80.0
            + float(own_assault_units) * 60.0
            + (400.0 if (mind_commit or mind_striking) else 0.0)
        )
        current_level = int(picture.get("fear_level", 0) or 0)
        current_pop_fear = float(picture.get("pop_fear", 0.0) or 0.0)
        weekly_without_fear = (
            float(picture.get("weekly_change_without_tax", 0.0) or 0.0) - current_pop_fear
        )
        available = {
            corpus.schema.BUILDING_ID_BY_CODE[code]
            for code in self.table
            if code in corpus.schema.BUILDING_ID_BY_CODE
            and code not in self.no_place
            and (not self.price or code in self.price)
        }
        payback_m = self._effective_payback_months()
        plan = fear.target_fear_level(
            population=picture["population"],
            base_production_gold=base_prod,
            popularity=picture["popularity"],
            weekly_change_without_fear=weekly_without_fear,
            growing=self.growing,
            combat_weight=combat_weight,
            current_level=current_level,
            rules=self.rules,
            resource_prices=self.buying,
            payback_months=payback_m,
            available=available or None,
        )
        directives = self._mind_directives()
        mind_fear_target = directives.get("fear_target")
        if mind_fear_target is not None or self.mind_pack is not None:
            if mind_fear_target is not None:
                # Mind's `fear_target` is the single source of truth when Mind is active!
                if self.mind_pack is not None and not self.mind_pack.has_ability(
                    "eco.fear_factor_dial"
                ):
                    desired = 0
                else:
                    desired = int(mind_fear_target)
                eco_int = getattr(self.mind_decision, "economy_intent", None)
                in_war_flag = bool(
                    (getattr(eco_int, "params", None) or {}).get(
                        "in_combat_fear_phase", hostiles >= 3 or assault_active
                    )
                )
            else:
                econ = self.mind_pack.economy
                if not self.mind_pack.has_ability("eco.fear_factor_dial"):
                    desired = 0
                else:
                    peace_target = int(
                        getattr(econ, "peace_fear_target", econ.fear_factor_eco_target)
                    )
                    war_target = int(
                        getattr(econ, "war_fear_target", econ.fear_factor_combat_target)
                    )
                    in_war = bool(hostiles >= 3 or assault_active)
                    desired = war_target if in_war else peace_target
                in_war_flag = bool(hostiles >= 3 or assault_active)
            desired = max(-5, min(5, desired))
            eval_kw = {
                "population": picture["population"],
                "base_production_gold": base_prod,
                "popularity": picture["popularity"],
                "weekly_change_without_fear": weekly_without_fear,
                "growing": self.growing,
                "combat_weight": combat_weight,
                "current_level": current_level,
                "rules": self.rules,
                "resource_prices": self.buying,
                "payback_months": payback_m,
                "available": available or None,
            }
            chosen_ev = fear.evaluate_level(desired, **eval_kw)
            if chosen_ev.get("blocks_arrivals") and desired < 0:
                # Respect arrival-speed safety guard: walk back toward 0 until safe!
                for cand_lvl in range(desired + 1, 1):
                    cand_ev = fear.evaluate_level(cand_lvl, **eval_kw)
                    if not cand_ev.get("blocks_arrivals"):
                        chosen_ev = cand_ev
                        break
            plan = dict(chosen_ev, mind_target=desired, in_war=in_war_flag)
        self.fear_plan = plan
        return plan

    def comforts(self, picture, s, idle):
        """The building she builds for popularity now, or None (Daniel 24.12.2026, 23:42: "bierwirtschaft und
        religion"; 10.11.2026: "Brauerei, wenn Hopfen im Lager ist, Schenke, wenn Bier im Lager ist").
        An inn: as many as leave most gold by her household reckoning (economy.inns_that_pay: the best rations and
        tax her popularity then carries, less what her innkeepers would bring elsewhere and what their ale costs
        her) - each of them once ale lies in her store. The ale she buys at her market (supply) unless a barrel of
        her own costs her less by her books (ale_source, economy.brews): then a hop farm and, with hops in her
        store, a brewery - one of each, and a further brewery while her hops pile up.
        Under non-vanilla rulesets (e.g. Ascension), also evaluates Chapel ROI (`economy.chapels_that_pay`)
        and dynamic fear factor planning (`fear.target_fear_level`)."""
        self.inns_due, self.own_ale = 0, False
        inn = economy.INN
        chapel = economy.CHAPEL
        if self.prices is None:
            return None
        have, gold = s["have"], self.gold_to_spare(picture)
        chains = self.active_chains()
        worths = [self.value(ware) for ware in chains]
        best = max((worth for worth in worths if worth is not None), default=0)
        worker = 0 if idle and growth.free(s) > 0 else best

        more = 0
        inn_price = float("inf")
        if inn in self.price:
            standing = have.get(inn, 0)
            barrel, self.own_ale = self.ale_source(picture, best)
            inn_price = self.price_of(inn)
            more = economy.inns_that_pay(
                picture,
                standing,
                self.growing,
                self.food_price(picture),
                worker,
                barrel,
                made=self.food_brought,
                price=inn_price,
                months=DURABLE_MONTHS,
                buy=self.food_cost(picture),
                gold=max(0, picture["gold"] - army.GOLD_RESERVE),
                rules=self.rules,
            )
            self.inns_due = more
            self.keep[works.ALE] = standing + more + 1  # the ale her inns need she does not sell

        if (
            (self._is_non_vanilla() or self.mind_decision is not None)
            and chapel in self.price
            and chapel not in self.no_place
        ):
            chapel_price = self.price_of(chapel)
            standing_chapels = have.get(chapel, 0)
            chapels_more = economy.chapels_that_pay(
                picture,
                standing_chapels,
                self.growing,
                self.food_price(picture),
                worker,
                made=self.food_brought,
                price=chapel_price,
                months=DURABLE_MONTHS,
                buy=self.food_cost(picture),
                gold=max(0, picture["gold"] - army.GOLD_RESERVE),
                rules=self.rules,
                has_inn=have.get(inn, 0) > 0,
            )
            if (
                chapels_more > 0
                and (more == 0 or chapel_price <= inn_price)
                and self.price[chapel]["gold"] <= gold
                and self.can_cover_materials(picture, self.price[chapel])
            ):
                return chapel

        if inn in self.price:
            standing = have.get(inn, 0)
            ale = picture["goods"].get(works.ALE, 0)
            if (
                more
                and ale >= 1
                and inn not in self.no_place
                and self.price[inn]["gold"] <= gold
                and self.can_cover_materials(picture, self.price[inn])
            ):
                return inn
            if self.own_ale and (more or standing) and ale < 1:
                stage = works.stage(
                    works.ALE, have, picture["goods"], self.piled, rules=self._eco_rules()
                )
                source = chains[works.ALE][0]
                if stage not in self.no_place and (stage != source or not have.get(source)):
                    return stage

        # Build European Barracks once Armoury + weapon workshop stand so forged crossbows/swords train real troops!
        barracks = economy.BARRACKS
        merc_only_pack = (
            self.mind_pack is not None
            and float(self.mind_pack.economy.weapon_prod_vs_merc_bias) < 0.20
            and not any(
                corpus.schema.goods_get(picture.get("goods") or {}, w, 0) > 0
                for w in (
                    works.CROSSBOWS,
                    works.BOWS,
                    works.SWORDS,
                    works.SPEARS,
                    works.MACES,
                    works.PIKES,
                )
            )
        )
        if (
            not merc_only_pack
            and barracks in self.price
            and barracks not in self.no_place
            and have.get(works.ARMOURY, 0) >= 1
            and have.get(barracks, 0) == 0
            and (
                have.get(works.FLETCHER, 0) >= 1
                or have.get(works.BLACKSMITH, 0) >= 1
                or have.get(works.POLETURNER, 0) >= 1
                or have.get(works.ARMOURER, 0) >= 1
            )
            and (self.price[barracks]["gold"] == 0 or self.price[barracks]["gold"] <= gold)
            and self.can_cover_materials(picture, self.price[barracks])
        ):
            return barracks

        if self._is_non_vanilla() or self.mind_decision is not None:
            fear_codes = {
                corpus.schema.BUILDING_CODE_BY_ID[bid]
                for bid in (*corpus.schema.BAD_FEAR_BUILDINGS, *corpus.schema.GOOD_FEAR_BUILDINGS)
                if bid in corpus.schema.BUILDING_CODE_BY_ID
            }
            pending_fear = int(picture.get("_planned_fear_objs", 0)) + sum(
                1 for o in getattr(self, "orders", ()) if o.get("code") in fear_codes
            )
            if pending_fear == 0:
                fplan = self.evaluate_fear(picture)
                fcode = fplan.get("building_code")
                if (
                    fcode
                    and fplan.get("delta_objects", 0) > 0
                    and fcode in self.price
                    and fcode not in self.no_place
                    and (self.price[fcode]["gold"] == 0 or self.price[fcode]["gold"] <= gold)
                    and self.can_cover_materials(picture, self.price[fcode])
                ):
                    return fcode
        return None

    def ale_source(self, picture, worker):
        """(what a barrel of ale costs her, whether she brews it herself): the market's price to buy one - or, when
        a barrel of her own costs her less by her books (economy.brews), the work that goes into it: what a worker
        of her best chain (`worker`) brings in the time her ale chain takes for a barrel."""
        buy = (self.buying or {}).get(works.ALE)
        sale, value = self.prices.get(works.ALE), self.value(works.ALE)
        covers = max(1, self.rules.ale.coverage_per_inn // 100)
        full = -(-picture["population"] // covers)
        chain = len(self.active_chains()[works.ALE])
        own = economy.brews(
            value, sale, buy, worker, full * economy.drunk_a_month(rules=self.rules), chain
        )
        if buy and self.ale_dry >= RECENT:
            own = False  # so many months of brewing brought no barrel: she buys
        if own and value and sale:
            return worker * sale / value, True
        return buy or 0, own

    def hungry(self, picture):
        """Whether her farms feed her people too little: in the month that ended they brought less than her people
        eat at the ration level her household would take if food were no limit - then her best chain of food comes
        first (works.choose). Before a whole month lies behind her her stock tells: food that does not last until a
        new farm bears (economy.HARVEST_MONTHS).
        Until 25.12.2026 the stock told always; since she sells her food down to economy.FOOD_KEPT pieces it would
        read "hungry" at every view."""
        if (
            self.mind_pack is not None
            and picture.get("buildings", {}).get(
                self.types.get(growth.GRANARY, siege.facts.GRANARY_TYPE), 0
            )
            and picture.get("food", 0) < int(self.mind_pack.economy.food_reserve_units)
        ):
            return True
        level = max(picture.get("rations", economy.NORMAL), economy.NORMAL)
        pop = picture.get("population", 0)
        food_qty = picture.get("food", 0)
        if self.food_brought is None:
            lasting = economy.eaten_a_month(pop, level, rules=self.rules) * economy.HARVEST_MONTHS
            return food_qty < lasting
        every = float("inf")
        wanted = economy.household(
            picture, self.growing, self.food_price(picture), made=every, rules=self.rules
        )[0]
        eaten = economy.eaten_a_month(
            pop, max(wanted, level), economy.HELD_FOOD_PERCENT, rules=self.rules
        )
        if food_qty >= max(200, eaten * 4):
            return False
        return self.food_brought < eaten

    def food_cost(self, picture):
        """What the market takes for a piece of its cheapest food; 0 without a market or its prices - then she
        cannot buy any."""
        if not self.buying or not picture["buildings"].get(economy.MARKET_TYPE):
            return 0
        kind = economy.cheapest_food(self.buying)
        return self.buying[kind] if kind is not None else 0

    def food_lots(self, picture):
        """How many lots of food she buys now: one when her granary stands empty; and while her farms bring less
        than her people eat at the ration level she has settled on (books: `food_short`), as many as bring her
        stock to what they eat in a game week. None while she has settled on no rations."""
        level = picture["rations"] if self.rations is None else self.rations
        if level <= 0:
            return 0
        if self.food_short > 0:
            weeks = economy.MONTH_TICKS // economy.WEEK_TICKS
            gap = (
                economy.eaten_a_month(picture["population"], level, rules=self.rules) / weeks
                - picture["food"]
            )
            if gap > 0:
                return int(-(-gap // economy.LOT))
        if picture["food"] <= 0:
            if picture["population"] >= 35 and picture.get("gold", 0) >= 200:
                weeks = economy.MONTH_TICKS // economy.WEEK_TICKS
                week_need = (
                    economy.eaten_a_month(picture["population"], level, rules=self.rules) / weeks
                )
                return max(1, min(6, int(-(-week_need // economy.LOT))))
            return 1
        return 0

    def arrived(self, tick, goods):
        """Her purchases that have not shown in her store yet: one that shows now has arrived; one whose time is
        over has not. A lot of ale is five barrels, and an innkeeper fetches one at a time: a lot that does not show
        in her store at any view of that time did not arrive - it leaves her books of the month, and after
        PURCHASE_TRIES of them in a row she leaves ale for this game month. Food her people eat between two of her
        views: of a lot of food that does not show she cannot tell, and it stays in her books."""
        self._settle_pending_market(tick, goods)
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
        Ale: while inns of hers stand or pay (comforts) and none lies in her store - also while she tries her own
        ale chain without a number for it (ale_source), until a barrel of her own has come. Daniel 25.12.2026: in the base game players buy ale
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
        goods = picture["goods"]
        self.arrived(tick, goods)
        self._recover_woodcutter_collapse(view, picture, allow_sell=False, allow_buy=True)
        if self.stopped:
            return
        snap_sup = self._refresh_resource_ledger(picture, tick, men=True, chest=True)
        spare = snap_sup.raw_available["gold"]
        wanted = []  # (ware, purpose, lots, her inns)
        lots, kind = self.food_lots(picture), economy.cheapest_food(self.buying)
        # only for a granary the eye's picture shows. One that has come to stand within this view (look_again) reads as
        # empty there, and what she started with is on its way into it: a piece every four ticks (matches of 25.12.2026)
        if lots and kind is not None and self.count(view, growth.GRANARY):
            wanted.append((kind, "food", lots, 0))
        self._ensure_opening_strategy(picture)
        op_strat = getattr(self, "opening_strategy", None)
        op_buy_variety = bool(
            op_strat is not None
            and op_strat.get("buy_variety_foods", False)
            and not getattr(self, "settled", False)
            and picture.get("gold", 0) >= 1500
            and picture.get("population", 0)
            <= max(growth.OPENING_PEOPLE, int(op_strat.get("housing", 42)))
        )
        if (
            (self._is_non_vanilla() or op_buy_variety)
            and self.count(view, growth.GRANARY)
            and spare > 0
        ):
            vplan = economy.variety_plan(
                picture,
                self.growing,
                self.food_price(picture),
                self.buying,
                made=self.food_brought,
                gold=spare,
                rules=self.rules,
                food_stocks=goods,
            )
            self.variety_target = vplan
            already = {w for w, *_ in wanted}
            wares_to_buy = list(vplan.get("wares_to_buy", ()))
            # High-gold opening instant popularity ramp: when `opening_plan` sets `buy_variety_foods`,
            # immediately stock missing food types while popularity is still climbing to `target_popularity`.
            if (
                op_buy_variety
                and not wares_to_buy
                and self.growing
                and spare >= 400
                and picture.get("popularity", 0)
                < float(self.opening_strategy.get("target_popularity", 100))
            ):
                missing_foods = sorted(
                    (
                        (self.buying[fw], fw)
                        for fw in works.FOOD
                        if fw in self.buying
                        and self.buying[fw] > 0
                        and corpus.schema.goods_get(goods, fw, 0) < economy.LOT
                    ),
                    key=lambda item: (item[0], item[1]),
                )
                wares_to_buy = [fw for _, fw in missing_foods[:3]]
            for vware in wares_to_buy:
                if vware not in already:
                    wanted.append((vware, "popularity", 1, 0))
                    already.add(vware)
        if economy.INN in self.types:
            standing = picture["buildings"].get(self.types[economy.INN], 0)
            # she brews, and a barrel of her own has come or her books know what her ale chain brings: then her
            # brewery fills her inns. While she only tries the chain she buys beside it (the sixth checker's T6)
            brewed = self.own_ale and (self.ale_seen or self.value(works.ALE) is not None)
            if (
                (standing or self.inns_due)
                and corpus.schema.goods_get(goods, works.ALE, 0) < 1
                and not brewed
            ):
                wanted.append((works.ALE, "popularity", 1, standing))
        if (
            picture["buildings"].get(siege.facts.BARRACKS_TYPE)
            and picture["buildings"].get(siege.facts.ARMOURY_TYPE)
            and picture.get("enemies")
            and corpus.schema.goods_get(goods, works.CROSSBOWS, 0) >= 5
            and corpus.schema.goods_get(goods, works.LEATHER, 0) < 5
            and self.buying.get(works.LEATHER)
            and self.ledger.available(
                "gold",
                exclude_purpose="offense",
                exclude_shared_claim_id="defense_coverage",
                include_defense_floor=False,
            )
            >= self.buying[works.LEATHER] * economy.LOT + 100
            and not army.battle.outmatched_at_home(picture, (), self._live_fight())
        ):
            wanted.append((works.LEATHER, "recruiting", 1, 0))
        siege_stone_short = self._siege_reload_stone_deficit(picture)
        if (
            siege_stone_short > 0
            and self.buying.get(works.STONE)
            and self.ledger.available("gold") >= self.buying[works.STONE] * economy.LOT
        ):
            stone_lots = math.ceil(siege_stone_short / economy.LOT)
            room_stone = (
                layout.room(self.slots, works.STONE, STONE_IN_A_PART)
                if self.slots is not None
                else None
            )
            if room_stone is not None:
                stone_lots = min(stone_lots, room_stone // economy.LOT)
            if stone_lots > 0:
                wanted.append((works.STONE, "siege", stone_lots, 0))
        for ware, purpose, lots, standing in wanted:
            price = self.buying.get(ware)
            stock = corpus.schema.goods_get(goods, ware, 0)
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
            # All purchases check `self.ledger` (respecting `defense_chest_floor` + `lord_guard` +
            # unsettled spends); ONLY documented survival starvation (`food == 0`) or converting
            # stockpiled Crossbows into Crossbowmen defenders (`recruiting`, still strictly
            # enforcing `lord_guard`, `unsettled`, and physical gold) may dip below defense chest.
            is_starvation = purpose == "food" and int(picture.get("food", 0)) <= 0
            is_crossbow_pair = purpose == "recruiting" and ware == works.LEATHER
            allow_below = is_starvation or is_crossbow_pair
            lot_cost = float(price * economy.LOT)
            cat_map = {
                "siege": "siege",
                "recruiting": "offense",
                "food": "economy",
                "popularity": "economy",
            }
            ledger_cat = cat_map.get(purpose, "economy")
            if is_starvation:
                # Documented survival exception (`food == 0`): allow dipping below defense chest
                # and recruitment wishes up to physical liquid gold (`observed - unsettled - active_tx - GOLD_RESERVE`).
                active_tx_gold = sum(
                    float(t.gold) for t in getattr(self.ledger, "_active_tokens", {}).values()
                )
                free = max(
                    0.0,
                    self.ledger.observed("gold")
                    - self.ledger.unsettled("gold")
                    - active_tx_gold
                    - float(army.GOLD_RESERVE),
                )
            elif is_crossbow_pair:
                avail_pair = self.ledger.available(
                    "gold",
                    exclude_purpose="offense",
                    exclude_shared_claim_id="defense_coverage",
                    include_defense_floor=False,
                )
                if avail_pair >= lot_cost + 100.0:
                    # Converting stockpiled Crossbows into defenders competes against strike, NEVER lord_guard or physical gold!
                    if (
                        self.ledger.available(
                            "gold",
                            exclude_shared_claim_id="defense_coverage",
                            include_defense_floor=False,
                        )
                        < lot_cost
                    ):
                        self._refresh_resource_ledger(picture, tick, men=False, chest=True)
                    free = self.ledger.available(
                        "gold",
                        exclude_shared_claim_id="defense_coverage",
                        include_defense_floor=False,
                    )
                else:
                    free = 0.0
            else:
                free = self.ledger.available("gold")
            if ware == works.ALE and not standing:
                # without an inn the first barrels only lie there: she buys them when the inn can be paid, too. In probe 43
                # (27.12.2026) place 2 had paid 100 gold for them at tick 1167 and built its inn at 17501
                free -= self.price[economy.INN]["gold"]
            lots = min(lots, int(free // lot_cost))
            if lots <= 0:
                continue
            tok = self.ledger.reserve(
                ledger_cat,
                gold=float(lots * lot_cost),
                allow_below_defense_chest=allow_below,
                label=f"supply:{ware}",
            )
            if tok is None and not is_starvation:
                continue
            because = {"stock": stock, "gold": picture["gold"]}
            order = {"verb": "buy", "ware": ware, "because": because, "purpose": purpose}
            obs_goods_sup = picture.get("_observed_goods") or goods
            obs_stock = corpus.schema.goods_get(obs_goods_sup, ware, stock)
            bought = 0
            for _lot in range(lots):
                try:
                    taken = self.hands.buy(ware)
                except Exception as exc:
                    is_not_stamped = isinstance(exc, hands.NotStamped) or (
                        type(exc).__name__ == "NotStamped"
                    )
                    if bought > 0:
                        pieces_part = bought * economy.LOT
                        spent_part = price * pieces_part
                        if tok is not None:
                            self.ledger.commit(
                                tok,
                                actual_gold=float(spent_part),
                                balance_already_deducted=False,
                                expires_at=int(tick) + 1,
                            )
                        else:
                            self.ledger.record_spend(
                                self._next_ledger_cmd_id("supply_starvation"),
                                purpose="economy",
                                gold=float(spent_part),
                                balance_already_deducted=False,
                                expires_at=int(tick) + 1,
                            )
                        self._tick_spent = getattr(self, "_tick_spent", 0) + spent_part
                        self._deduct_materials(picture, gold=spent_part)
                        if ware not in works.FOOD and ware != works.ALE:
                            self.paid.append((tick, spent_part))
                        self.awaited[ware] = (obs_stock, tick, pieces_part)
                        self.bought[ware] = self.bought.get(ware, 0) + pieces_part
                        self._record_pending_market(ware, "buy", pieces_part, obs_stock, tick)
                    elif tok is not None:
                        self.ledger.release(tok)
                    if is_not_stamped:
                        self.note(
                            "order",
                            tick,
                            answer="not_stamped",
                            number=bought * economy.LOT,
                            **order,
                        )
                        self.halt(tick, "Ein Kauf am Markt")
                        return
                    self.note(
                        "order",
                        tick,
                        answer="no_answer",
                        number=bought * economy.LOT,
                        **order,
                    )
                    raise
                if not taken:
                    break
                bought += 1
            pieces = bought * economy.LOT
            self.note(
                "order", tick, answer="queued" if bought else "refused", number=pieces, **order
            )
            if not bought:
                if tok is not None:
                    self.ledger.release(tok)
                self.shut[ware] = month
                self.once(
                    "Das Spiel nimmt den Kauf von %s am Markt nicht an. Sie versucht es im nächsten Monat wieder."
                    % WARES[ware][1]
                )
                continue
            spent_gold = price * pieces
            if tok is not None:
                self.ledger.commit(
                    tok,
                    actual_gold=float(spent_gold),
                    balance_already_deducted=False,
                    expires_at=int(tick) + 1,
                )
            else:
                self.ledger.record_spend(
                    self._next_ledger_cmd_id("supply_starvation"),
                    purpose="economy",
                    gold=float(spent_gold),
                    balance_already_deducted=False,
                    expires_at=int(tick) + 1,
                )
            self._tick_spent = getattr(self, "_tick_spent", 0) + spent_gold
            self._deduct_materials(picture, gold=spent_gold)
            if ware not in works.FOOD and ware != works.ALE:
                self.paid.append((tick, spent_gold))
            self.awaited[ware] = (obs_stock, tick, pieces)
            self.bought[ware] = self.bought.get(ware, 0) + pieces
            self._record_pending_market(ware, "buy", pieces, obs_stock, tick)
            spare = self.ledger.raw_available("gold")
            if ware == works.LEATHER:
                self.say(
                    "Takt %d: kauft %d Lederrüstung am Markt (%g Gold das Stück) für ihre Armbrustschützen."
                    % (tick, pieces, price)
                )
                continue
            if ware == works.STONE:
                self.say(
                    "Takt %d: kauft %d Stein am Markt (%g Gold das Stück) zum Nachladen ihrer Belagerungsmaschinen."
                    % (tick, pieces, price)
                )
                continue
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
            own, sale = self.value(works.ALE), self.prices.get(works.ALE)
            brewed = ""
            if own and sale:
                worths = [self.value(chain) for chain in self.active_chains()]
                worker = max((worth for worth in worths if worth is not None), default=0)
                brewed = (
                    " Ein Fass aus eigener Brauerei kostete sie nach ihren Büchern rund %d Gold an Arbeit."
                    % (round(worker * sale / own))
                )
            self.say(
                "Takt %d: kauft Bier am Markt (%g Gold das Fass, %d Fässer): %s. Zweck: %s.%s"
                % (tick, price, pieces, why, PURPOSE_TEXT[purpose], brewed)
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
        home = self.home or picture.get("home")
        if picture["blind"] or coming or home is None:
            return 0
        keeps = picture.get("keeps") or {}
        enemies = [
            one for one in picture.get("enemies", ()) if one in keeps and keeps[one] is not None
        ]
        far = [army.distance(keeps[one], home) for one in enemies]
        return min(far, default=0) * FASTEST

    def gold_to_spare(self, picture, men=True, chest=True):
        """Her gold beyond what her open needs for fighters take, reconciled via `self.ledger`.

        Defense chest (`chest_seen`), open `defence` recruitment, and Mind defence chest share
        `shared_claim_id="defense_coverage"` (taking `max()`, never double-counted); `lord_guard`,
        `keep_guard`, `raid`, `escort`, and `strike` (when `men=True`) are summed cleanly as
        independent claims."""
        snap = self._refresh_resource_ledger(
            picture,
            picture.get("tick", getattr(self, "_tick", 0)),
            men=men,
            chest=chest,
        )
        return snap.raw_available["gold"]

    def affords(self, code, ware, picture, beside=0):
        """Whether she may spend the gold a workplace costs, with so much more left `beside` it: from what is beyond the price of
        the men a strike waits for - or from theirs, when it has come back before the last of them can be here (months_left)."""
        price = self.price[code]["gold"]
        if not price or price + beside <= self.gold_to_spare(picture):
            return True
        if price + beside > self.gold_to_spare(picture, men=False):
            return False
        val = self.value(ware)
        if val is None and self._is_non_vanilla():
            dist = self._estimate_chain_distance(ware) or 12.0
            val = corpus.openshc_physics.worker_cycle_prior(ware, dist, self.rules)
        brings = (val or 0) * works.ALL_WORKS[code]["crew"]
        return self.price_of(code) <= brings * self.months_left(picture, beside=False)

    def _ensure_opening_strategy(self, picture=None):
        """Ensure `self.opening_strategy` is computed via `growth.opening_plan()` on BOTH Vanilla
        and Ascension/modded balances, re-evaluating cleanly if start resources drip higher <400t."""
        if picture is not None:
            eff_gold = int(picture["gold"]) + int(picture.get("pending_start_gold", 0) or 0)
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
                    # Mid-game join / restart / pre-populated castle: never treat accumulated mid-match treasury as start gold.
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
        """True when `growth.opening_plan()` drives step selection (always on non-Vanilla, and on
        fresh high-gold >=3k/10k Vanilla starts while classic 0k/2k Vanilla and mid-game restarts
        keep exact orchard/workshop continuation)."""
        if self._is_non_vanilla():
            return True
        if picture is None:
            return False
        plan = self._ensure_opening_strategy(picture)
        if getattr(self, "_opening_midgame_join", False):
            return False
        start_g = int(getattr(self, "_opening_start_gold", 0) or 0)
        if start_g < 3000 or getattr(self, "settled", False):
            return False
        # Only engage opening_plan on Vanilla when castle is still inside opening population window
        max_open_pop = max(growth.OPENING_PEOPLE, int(plan.get("housing", 42)))
        return s["population"] <= max_open_pop

    def _opening_plan_next(self, s, held, picture=None):
        """Next missing building from `growth.opening_plan(self.rules, ...)` for Vanilla & modded balances."""
        self._ensure_opening_strategy(picture)
        have = s["have"]
        # Always keep housing headroom ahead during opening ramp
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
        """The next building of her opening (growth.opening_plan on Ascension & high-gold Vanilla,
        classic growth.opening with seasoning on 0k/2k Vanilla), or None when it stands."""
        held, s = self.passed_over(), self.owing(s)
        if picture is not None:
            self._ensure_opening_strategy(picture)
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

    def _zero_hut_collapse_active(self, s, tick, *, wood_available=None):
        """True when the castle is in post-bootstrap zero-woodcutter collapse and must rebuild
        `BT_WOODCUTTERSHUT` ahead of hovels, comforts, wells, or secondary workplaces."""
        if s["have"].get(growth.HUT, 0) != 0:
            return False
        if s["have"].get(growth.GRANARY, 0) < 1:
            return False
        if growth.HUT not in self.cost or growth.HUT in self.passed_over():
            return False
        if s["peasants"] <= s.get("open_jobs", 0):
            return False
        hut_wood = max(1, int(self.cost[growth.HUT]))
        wood_check = int(s["wood"] if wood_available is None else wood_available)
        if tick >= economy.MONTH_TICKS:
            return True
        if getattr(self, "_seen_huts", False):
            return True
        if (
            getattr(self, "settled", False) or not getattr(self, "opening", True)
        ) and wood_check < max(20, 4 * hut_wood):
            return True
        return False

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
        pile = STOCKPILE in self.price and STOCKPILE not in self.no_place
        if pile and self.pile_due():
            return STOCKPILE, None, False
        # Zero-woodcutter collapse recovery takes strict precedence BEFORE `next_of_opening()`
        # (which returns `BT_HOVEL` whenever `housing - population < 5` even late in a match!),
        # comforts, wells, or `grows()`. Never spend our last wood on a hop farm or other building
        # while waiting to rebuild the first woodcutter hut!
        if self._zero_hut_collapse_active(s, tick, wood_available=own):
            hut_gold = (self.price.get(growth.HUT) or {}).get("gold", 0)
            if s["wood"] >= self.cost[growth.HUT] and hut_gold <= picture.get("gold", 0):
                return growth.HUT, None, False
            return None, None, False
        work = self.choice(picture, s, own=own)
        opening = self.next_of_opening(s, tick, picture=picture) is not None
        if opening:
            self.inns_due, self.own_ale, comfort = 0, False, None
        else:
            comfort = self.comforts(picture, s, work is None)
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
        held, opening = self.passed_over(), self.next_of_opening(s, tick, picture=picture)
        # Keep housing ahead of open workplace demand during heavy 10k recruitment so population
        # does not stall at 48/58 while Press repeatedly drafts campfire peasants.
        if (
            opening is None
            and s.get("open_jobs", 0) >= 4
            and s["housing"] < 120
            and s["housing"] - s["population"] < max(growth.ROOM_AHEAD, min(24, s["open_jobs"] + 8))
            and growth.HOVEL not in held
            and growth.HOVEL in self.cost
            and s["have"].get(growth.GRANARY, 0) >= 1
            and s["have"].get(growth.MARKET, 0) >= 1
            and s["wood"] >= self.cost[growth.HOVEL]
        ):
            return growth.HOVEL, None, False
        if self._uses_opening_plan(s, picture):
            alarmed = any((picture.get("approaching") or {}).values())
            imminent_attack = alarmed or bool((picture.get("threats") or {}).get(self.slot))
            raises = (
                s["have"].get(economy.MARKET) and (picture.get("means") or {}).get("gold", 0) > 0
            )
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
            # 0k Ascension stall fix: gate Mercenary Post on live `gold >= post_gold_cost` AND put
            # initial food farms ahead of Mercenary Post when `farms < 2` and not under home attack!
            if (
                (imminent_attack or (raises and food_farms >= 2))
                and picture["gold"] >= post_gold_cost
                and economy.POST not in held
                and economy.POST in self.cost
                and not s["have"].get(economy.POST)
                and picture["wood"] >= self.cost[economy.POST]
            ):
                return economy.POST, None, False
            # Skip opening buildings that require more gold than currently on hand (e.g. 0k Ascension before stone sale)
            # or a premature Mercenary Post before 2 food farms when not under imminent attack.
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
                work = self.choice(picture, s, without=(works.FRUIT,), own=own)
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
        if beside or not missing:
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
        price, before = self.buying[works.WOOD], (self.inns_due, self.own_ale, self.well_at)
        plan, state, wanted, lots = dict(picture, _hypothetical=True), s, [], 0
        fear_codes = {
            corpus.schema.BUILDING_CODE_BY_ID[bid]
            for bid in (*corpus.schema.BAD_FEAR_BUILDINGS, *corpus.schema.GOOD_FEAR_BUILDINGS)
            if bid in corpus.schema.BUILDING_CODE_BY_ID
        }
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
                added_wood = more * economy.LOT
                plan["wood"] += added_wood
                if plan.get("goods") is not None:
                    plan_goods = dict(plan["goods"])
                    if works.WOOD in plan_goods:
                        plan_goods[works.WOOD] += added_wood
                    if "wood" in plan_goods:
                        plan_goods["wood"] += added_wood
                    plan["goods"] = plan_goods
                self._deduct_materials(plan, gold=added_wood * price)
            wanted.append((code, chosen))
            if code in fear_codes:
                plan["_planned_fear_objs"] = int(plan.get("_planned_fear_objs", 0)) + 1
            state = self.count_in(plan, state, code)
            if (
                code == economy.WELL
                or code == economy.BARRACKS
                or code in fear_codes
                or (chosen and chosen[2] == "trial")
                or len(wanted) >= 24
            ):
                break
        self.inns_due, self.own_ale, self.well_at = (
            before  # they speak of what stands, not of a plan
        )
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
        self._settle_pending_market(
            tick, picture.get("goods") or {}, wood_stock=picture.get("wood")
        )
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
        self._keep_known = True
        self.bought[works.WOOD] = self.bought.get(works.WOOD, 0) + bought * economy.LOT
        self._record_pending_market(
            works.WOOD, "buy", bought * economy.LOT, picture["wood"] + self.held_back, tick
        )
        self.pays(tick, bought * economy.LOT * price, deducted=True)
        self._deduct_materials(picture, gold=bought * economy.LOT * price)
        self._sync_ledger_observed_deduction(gold=bought * economy.LOT * price)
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
            room = self.rules.building_housing.get(corpus.schema.BT_HOVEL, growth.HOVEL_HOLDS)
            return room * economy.tax_gold(picture["tax_level"], 1, rules=self.rules)
        first = {
            growth.HUT: works.WOOD,
            growth.APPLE_FARM: works.FRUIT,
            works.DAIRY_FARM: works.CHEESE,
            works.HUNTER: works.MEAT,
        }
        ware = chosen[1] if chosen else first.get(code)
        works_tbl = self.active_works()
        if ware is None or code not in works_tbl:
            return 0.0
        worths = {ware: max(self.value(ware) or 0.0, self.known.get(ware) or 0.0)}
        worths.update(self.dear(picture, worths))
        return worths[ware] * works_tbl[code]["crew"]

    def held_up(self, picture, s, tick):
        """Within how many ticks the gold comes back that her next building takes, when it is gold her fighters hold back: her men
        have to bring in theirs as fast (aims.back). None when nothing waits for gold. In probe 31 of 27.12.2026 raiders had
        left place 3 four huts and two farms: for 2000 ticks she had 200 gold and more, 3 wood and 25 idle people."""
        if not (self.buying or {}).get(works.WOOD):
            return None
        before = self.inns_due, self.own_ale, self.well_at
        budget = self.wood_budget(picture, *POTS[-1])
        code, chosen, _begins = self.wish(
            dict(picture, wood=budget), dict(s, wood=budget), tick, picture["wood"]
        )
        self.inns_due, self.own_ale, self.well_at = before
        if code is None or self.cost[code] <= picture["wood"] or self.pot(code, picture) == POTS[0]:
            return None
        earns = self.earns(code, chosen, picture)
        return economy.MONTH_TICKS * self.price_of(code) / earns if earns > 0 else None

    def pot(self, code, picture):
        """The one of POTS the gold for the wood this building lacks comes from: the first that holds it."""
        lots = -(-max(0, self.cost[code] - picture["wood"]) // economy.LOT)
        price = lots * economy.LOT * self.buying[works.WOOD]
        return next((pot for pot in POTS if price <= self.gold_to_spare(picture, *pot)), POTS[-1])

    def pays_back(self, code, chosen, picture):
        """How many game months are left until the gold for this building has to be back (months_left), when it is worth buying wood
        for; else None. A workplace her reckoning named for its worth: what its workers bring in that time against what its
        wood costs at the market. Everything else she cannot go on without, or wants to know: a hovel, the granary, the post,
        the market, her first hut, food while she is hungry, a woodcutter, and the trial of a chain she has no number for (her
        reckoning begins one only with wood to spare, works.py) - a trial not with the gold of men she waits for."""
        beside, chest = self.pot(code, picture)
        months = self.months_left(picture, beside, chest)
        if months <= 0:
            return None
        works_tbl = self.active_works()
        if not chosen or chosen[2] != "worth" or code not in works_tbl:
            # also the armoury her reckoning names before the first workshop of a chain she knows to pay: nobody
            # works in it, and without it the workshop cannot come (team probe 21, 25.12.2026: KeyError here)
            return months if beside and chest or not chosen or chosen[2] != "trial" else None
        value = self.value(chosen[1])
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

    def allowed(self, code):
        """The test a place for this building has to pass: it covers no ground she has ordered another building for;
        it keeps off the tiles of the wall around her granary; it leaves every door free, the building's own too (a
        farm's door lies inside its own field); and a farm keeps off the stone and the iron ore - the game turns the
        free ground around a new farm into scrub, and what lay there is gone (shc-lexicon map_rules.json) - and off the
        ground that lies nearer to an enemy's keep than to hers. None while
        she has no list of the buildings of this view, no order open and no deposit to look after - then she takes
        the place the game offers, as before."""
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
        walled = bool(getattr(self.mason, "begun", False) or getattr(self.mason, "small", False))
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
                if order.get("ledger_cmd_id") and getattr(self, "ledger", None) is not None:
                    self.ledger.settle(order["ledger_cmd_id"])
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
        """An order she gives up: it took no wood. A hut that never came counts at no tree (grove goes by the huts that
        stand and those on order), and a first farm that never came begins no group (orchard)."""
        if order.get("ledger_cmd_id") and getattr(self, "ledger", None) is not None:
            self.ledger.cancel(order["ledger_cmd_id"])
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
        if self.stopped:
            return []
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
        if "_observed_goods" not in picture and isinstance(picture.get("goods"), dict):
            picture["_observed_goods"] = dict(picture["goods"])
        for order in self.orders:
            s = self.count_in(picture, s, order["code"])
        self.opening = self.next_of_opening(s, tick, picture=picture) is not None
        self.back = self.held_up(picture, s, tick)
        led = getattr(self, "ledger", None)
        if led is not None and (
            led.tick != tick
            or led.observed("wood") < float(picture.get("wood", 0) or 0)
            or led.observed("stone") < float(picture.get("stone", 0) or 0)
            or led.observed("gold") < float(picture.get("gold", 0) or 0)
        ):
            self._refresh_resource_ledger(picture, tick, men=False, chest=True)
        go, searches = [], 0  # [(order, her numbers at that moment, the spot, the choice)]
        saved_trial_month = self.trial_month
        saved_group_first = self.group_first
        saved_hut_tree = dict(self.hut_tree)
        saved_fed = set(self.fed)
        saved_piled = set(self.piled)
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
                # Buy missing stone, iron, or pitch via market and confirm before issuing placement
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
                c_iron = float(p_info.get("iron", 0) or 0)
                c_pitch = float(p_info.get("pitch", 0) or 0)
                c_gold = float(p_info.get("gold", 0) or 0)
                order_obj["_deducted_cost"] = (c_wood, c_stone, c_iron, c_pitch, c_gold)
                if led is not None and (c_gold > 0.0 or c_wood > 0.0 or c_stone > 0.0):
                    tok_b = led.reserve(
                        "economy",
                        gold=c_gold,
                        wood=c_wood,
                        stone=c_stone,
                        allow_below_defense_chest=(c_gold <= 0.0 or self.opening),
                        label=f"build:{code}",
                    )
                    if (
                        tok_b is None
                        and c_gold > 0.0
                        and led.available("gold", exclude_purpose="offense") >= c_gold
                    ):
                        # Payback-funded workplace approved by `affords()` against offensive strike gold
                        self._refresh_resource_ledger(picture, tick, men=False, chest=True)
                        tok_b = led.reserve(
                            "economy",
                            gold=c_gold,
                            wood=c_wood,
                            stone=c_stone,
                            allow_below_defense_chest=False,
                            label=f"build:{code}",
                        )
                    if tok_b is None:
                        self.forget(order_obj)
                        break
                    order_obj["_ledger_token"] = tok_b
                go.append(found)
                s = self.count_in(picture, s, code)
        except hands.NoAnswer:
            # the channel is silent, and nothing of this go has been sent
            for order, *_rest in go:
                tok_b = order.pop("_ledger_token", None)
                if tok_b is not None and led is not None:
                    led.release(tok_b)
                dc = order.pop("_deducted_cost", None)
                if dc is not None:
                    self._restore_materials(picture, *dc)
                self.forget(order)
            self.trial_month = saved_trial_month
            self.group_first = saved_group_first
            self.hut_tree = saved_hut_tree
            self.fed = saved_fed
            self.piled = saved_piled
            raise
        if self.bought_at is None:
            self._keep_known = False
        return self.send_off(tick, go, picture=picture)

    @staticmethod
    def _restore_materials(picture, wood=0, stone=0, iron=0, pitch=0, gold=0):
        """Refund previously deducted materials back into `picture` when a build order is refused."""
        if picture is None:
            return
        goods = picture.get("goods")
        if wood:
            picture["wood"] = picture.get("wood", 0) + wood
            if isinstance(goods, dict) and works.WOOD in goods:
                goods[works.WOOD] = goods[works.WOOD] + wood
        if stone:
            picture["stone"] = picture.get("stone", 0) + stone
            if isinstance(goods, dict) and works.STONE in goods:
                goods[works.STONE] = goods[works.STONE] + stone
        if iron and isinstance(goods, dict) and works.IRON in goods:
            goods[works.IRON] = goods[works.IRON] + iron
        if pitch and isinstance(goods, dict) and works.PITCH in goods:
            goods[works.PITCH] = goods[works.PITCH] + pitch
        if gold:
            picture["gold"] = picture.get("gold", 0) + gold
            if isinstance(goods, dict) and siege.facts.WARE_RT["GOLD"] in goods:
                goods[siege.facts.WARE_RT["GOLD"]] = goods[siege.facts.WARE_RT["GOLD"]] + gold

    def placed(self, tick, code, s, chosen, begins):
        """The next building of a go with its place: (order, `s`, the spot it was looked for around, `chosen`), the order
        noted as open - or None when the game has no place for it."""
        found = self.place_for(tick, code, s, chosen)
        if found is None:
            return None
        place, around, at_tree = found
        # the order is noted before it is sent: if the channel fails after the game took the command, no second one
        # goes out - and the next building of this go keeps off its ground
        order = {"code": code, "place": place, "tick": tick, "count": s["have"].get(code, 0) + 1}
        self.orders.append(order)
        self.wood_built += self.cost[
            code
        ]  # also when the bridge does not say whether the game took it
        if at_tree:
            self.hut_tree[place] = around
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
        """(the place the game has for this building, the spot it was looked for around, whether that is a tree), or None
        when there is none: then she passes it over - the building, the tree or the well's spot."""
        if code in IN_BLOCKS and chosen:
            return self.block_place(tick, code, s, chosen)
        around, at_tree = self.home, False
        try:
            around = self.site(code)
            # a hut stands at its tree or not at all: the search ends where the tree's surroundings end
            at_tree = code == growth.HUT and around != self.home
            reach = layout.AT_A_TREE if at_tree else self.reach
            if code == economy.WELL:
                # a well farther from its building than its reach covers nothing there: the next one was
                # ordered at once, 20 wells in one game month for one hut (the sixth checker's T8)
                reach = min(reach, layout.WELL_REACH)
            if code in (works.QUARRY, works.IRON_MINE):
                reach = min(reach, DEPOSIT_REACH)
            if code == STOCKPILE:
                reach = self.pile_reach(around)
            fits = self.allowed(code)
            place = None
            # When targeting a tile already validated by divide() (granary_at, depot_at, or self.fields),
            # try reach=0 first (single-tile check) before widening to `reach`.
            if (
                code == growth.GRANARY and self.granary_at is not None and around == self.granary_at
            ) or (
                code == STOCKPILE
                and not self.piles
                and self.depot_at is not None
                and around == self.depot_at
            ):
                place = self.hands.place(
                    self.table[code], around, self.bad, 0, fits, self.known_places
                )
            elif code in (growth.APPLE_FARM, works.DAIRY_FARM) and self.fields:
                dairy_corners = (
                    set((self.corners or {}).get(self.types[works.DAIRY_FARM], ()))
                    if works.DAIRY_FARM in self.types
                    else set()
                )
                taken_fields = (
                    set(self.farms or ())
                    | dairy_corners
                    | set(self.ordered_at(growth.APPLE_FARM))
                    | set(self.ordered_at(works.DAIRY_FARM))
                    | self.bad
                )
                for field in self.fields:
                    if field in taken_fields:
                        continue
                    if fits is not None and not fits(field):
                        continue
                    place = self.hands.place(
                        self.table[code], field, self.bad, 0, fits, self.known_places
                    )
                    if place is not None:
                        break
            if place is None:
                place = self.hands.place(
                    self.table[code], around, self.bad, reach, fits, self.known_places
                )
            if place is None and code in (works.QUARRY, works.IRON_MINE) and reach < self.reach:
                # If the nearest uncovered ore tile was an unusable scrap, try distinct farther
                # deposit clusters at DEPOSIT_REACH before falling back to full self.reach.
                dep_kind = "stone" if code == works.QUARRY else "iron"
                tried = [around]
                candidates = sorted(
                    self.open_deposits(dep_kind),
                    key=lambda tile: hands.distance(tile, self.home),
                )
                for cand in candidates:
                    if any(hands.distance(cand, prev) <= DEPOSIT_REACH for prev in tried):
                        continue
                    tried.append(cand)
                    place = self.hands.place(
                        self.table[code], cand, self.bad, reach, fits, self.known_places
                    )
                    if place is not None:
                        around = cand
                        break
                    if len(tried) >= 6:
                        break
                if place is None:
                    place = self.hands.place(
                        self.table[code], around, self.bad, self.reach, fits, self.known_places
                    )
            if place is None and code == growth.APPLE_FARM:
                place = self.far_field(tick, around, fits)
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
        if place is None and at_tree:
            # no place is left at this tree: her next hut goes to another one
            self.full_trees.add(around)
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
        return place, around, at_tree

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
            place = self.outlying.pop(0)
            if place in self.bad or fits is not None and not fits(place):
                continue
            if self.hands.place(farm, place, (), 0, known=self.known_places) == place:
                return place
        return None

    def block_place(self, tick, code, s, chosen):
        """The place of a workshop or of the armoury: the one her blocks name (shop_place), when the game agrees - else
        that place is left out until the next game month. No door rule: her blocks keep the lanes (ai/brain/shops.py)."""
        ware = chosen[1]
        place, _clear = self.shop_place(code, ware)
        if place is None:
            return None
        if self.hands.place(self.table[code], place, (), 0, known=self.known_places) is None:
            self.shop_refused.add(place)
            self.decided(tick, code, s, place, None, "no_place", chosen)
            return None
        if code in WORKSHOPS:
            self.place_gold[place] = self.shop_gold(ware, place)
        return place, place, False

    def send_off(self, tick, go, picture=None):
        """The orders of a go into the game, in one list. The code names of those it took.
        Commits transactional `self.ledger` holds ONLY for accepted orders and releases/refunds
        refused orders cleanly so rejected buildings never permanently drain working budget."""
        led = getattr(self, "ledger", None)
        if self.stopped or not go:
            for order, *_rest in go:
                tok_b = order.pop("_ledger_token", None)
                if tok_b is not None and led is not None:
                    led.release(tok_b)
                dc = order.pop("_deducted_cost", None)
                if dc is not None and picture is not None:
                    self._restore_materials(picture, *dc)
                self.forget(order)
            return []
        codes = [order["code"] for order, *_rest in go]
        try:
            answers = self.hands.build_all(
                [(self.table[o["code"]], o["place"]) for o, *_rest in go]
            )
        except hands.NotStamped:
            for order, s, around, chosen in go:
                tok_b = order.pop("_ledger_token", None)
                if tok_b is not None and led is not None:
                    led.release(tok_b)
                dc = order.pop("_deducted_cost", None)
                if dc is not None and picture is not None:
                    self._restore_materials(picture, *dc)
                self.decided(tick, order["code"], s, around, order["place"], "not_stamped", chosen)
            self.halt(tick, "Der Bauauftrag für %s" % self.named(codes))
            return []
        built, given = [], self.given(tick)
        for (order, s, around, chosen), taken in zip(go, answers, strict=True):
            code, place = order["code"], order["place"]
            order["given"] = given
            tok_b = order.pop("_ledger_token", None)
            dc = order.pop("_deducted_cost", None)
            if not taken:
                if tok_b is not None and led is not None:
                    led.release(tok_b)
                if dc is not None and picture is not None:
                    self._restore_materials(picture, *dc)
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
            if tok_b is not None and led is not None:
                c_w, c_st, _c_ir, _c_pi, c_g = dc if dc is not None else (0.0, 0.0, 0.0, 0.0, 0.0)
                led.commit(
                    tok_b,
                    actual_gold=float(c_g),
                    actual_wood=float(c_w),
                    actual_stone=float(c_st),
                    balance_already_deducted=True,
                )
                self._sync_ledger_observed_deduction(
                    gold=float(c_g), wood=float(c_w), stone=float(c_st)
                )
            self.decided(tick, code, s, around, place, "queued", chosen)
            cost, wood = self.price[code], (self.prices or {}).get(works.WOOD, 0)
            cmd_id = self.pays(
                tick,
                cost["gold"] + cost["wood"] * wood,
                deducted=True,
                purpose="economy",
            )
            if cmd_id:
                order["ledger_cmd_id"] = cmd_id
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
        self,
        make,
        say,
        slot=None,
        also=(),
        fresh=None,
        clock=time.perf_counter,
        press=None,
        engine_config=None,
        seat_manifest=None,
        seat_profiles=None,
    ):
        self.make, self.say, self.slot, self.also = make, say, slot, tuple(also)
        self.engine_config = engine_config
        self.seat_manifest = seat_manifest
        self.seat_profiles = dict(seat_profiles or {})
        self._ai_ids_cache = None
        self.press = press  # her quick hand
        self.press_said = None  # what last went wrong with it
        self.fresh, self.clock, self.glancing, self.next_glance = fresh, clock, False, {}
        self.castle_until = (
            None  # shared cooldown reserving castle work time even if seats drift out of phase
        )
        self._team_of = {}  # place -> team id from latest view, for strict per-team glance cadence
        self._next_seat = (
            None  # round-robin cursor so interrupted fresh() checks never starve trailing seats
        )
        # place -> Player; None: the one that looks for her place. One stands ready from the start: for the place Daniel
        # named, else the one that looks for her place - until a match shows where SamurAI sits
        self.players = {}
        # place -> the enemy buildings its slaves go at: scoped per team ID in team_boards so opposing
        # SamurAI seats never leak house claims or assassin fronts across teams in 1v1/FFA mirrors.
        # `self.board` and `self.fronts` remain the fallback bucket before team IDs are seen.
        self.board = {}
        self.fronts = {}  # place -> what the others have to know of its assassins (strike.Front)
        self.campaigns = {}  # place -> active campaign target/size/mode (2v2 shared target)
        self.team_boards = {}
        self.team_fronts = {}
        self.team_campaigns = {}
        self.roads = roads.Roads()  # and one map of ways for all of them (ai/brain/roads.py)
        self.cache = MatchCache()  # shared static invariants + tick-stamped dumps across all seats
        self.seat(slot, "told")
        self.named = None  # the match for which she has said which places she plays
        self.trouble = {}  # place -> the trouble last said for it, so that the same line does not come at every view

    def seat(self, place, how):
        """A Player for a place, with its own isolated copy of `learnt` and team-scoped board/fronts."""
        player = self.make(place, how, self.voice(place))
        if getattr(player, "learnt", None) is not None:
            isolated = list(player.learnt)
            player.learnt = isolated
            council = getattr(player, "council", None)
            strikes = getattr(council, "strikes", None)
            aims_obj = getattr(strikes, "aims", None)
            if aims_obj is not None:
                aims_obj.learnt = isolated
        self.players[place] = player
        self.players[place].board, self.players[place].roads = self.board, self.roads
        self.players[place].fronts = self.fronts
        if not hasattr(self, "campaigns"):
            self.campaigns = {}
        self.players[place].campaigns = self.campaigns
        self.players[place].match_cache = getattr(self, "cache", None)
        self.players[place].between = self.glance
        self.players[place].press = self.press

    @staticmethod
    def _team_key(view, place):
        """Return the isolation bucket key for `place` from `view`, or None when teams are absent."""
        if place is None:
            return None
        for entry in view.get("players") or ():
            if entry.get("slot") == place and "team" in entry:
                team = entry["team"]
                if team is None:
                    return None
                return ("solo", place) if team == 0 else team
        return None

    def _bind_team(self, view, place):
        """Bind `player.board` and `player.fronts` strictly to this seat's team bucket."""
        player = self.players.get(place)
        if player is None:
            return
        team_key = self._team_key(view, place)
        if not hasattr(self, "campaigns"):
            self.campaigns = {}
        if not hasattr(self, "team_campaigns"):
            self.team_campaigns = {}
        if team_key is None:
            board, fronts, campaigns = self.board, self.fronts, self.campaigns
        else:
            board = self.team_boards.setdefault(team_key, {})
            fronts = self.team_fronts.setdefault(team_key, {})
            campaigns = self.team_campaigns.setdefault(team_key, {})
        if player.board is not board:
            if place is not None and place in player.board:
                player.board.pop(place, None)
            player.board = board
        if player.fronts is not fronts:
            if place is not None and place in player.fronts:
                player.fronts.pop(place, None)
            player.fronts = fronts
        if getattr(player, "campaigns", None) is not campaigns:
            if place is not None and getattr(player, "campaigns", None) is not None:
                player.campaigns.pop(place, None)
            player.campaigns = campaigns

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
        led long enough ago are looked at again (Player.glance). Times the whole round once so castle work always gets at
        least as much time as all looks combined (~50% share), while computing each seat's cooldown from its own team's
        storms only (never opposing seats). When one of her places has stopped, the one at work sends nothing more (step)."""
        began = self.clock()
        if (
            self.glancing
            or not self.fresh
            or (self.castle_until is not None and self.castle_until > began)
        ):
            return
        due_places = [
            (place, player)
            for place, player in self.players.items()
            if self.next_glance.get(place, began) <= began
        ]
        if not due_places:
            return
        self.glancing = True
        looked = []
        try:
            for place, player in due_places:
                view = self.fresh()
                if view is None:
                    return
                looked.append(place)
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
            round_time = now - began
            share = 1
            for place in looked:
                my_team = self._team_of.get(place)
                team_front_map = getattr(self.players.get(place), "fronts", self.fronts)
                storms = any(
                    front.storms
                    for bucket in (team_front_map, self.fronts)
                    for other, front in bucket.items()
                    if other == place
                    or (my_team is not None and my_team > 0 and self._team_of.get(other) == my_team)
                )
                factor = IN_A_STORM if storms else 1
                if factor < share:
                    share = factor
                self.next_glance[place] = now + round_time * factor
            if looked:
                self.castle_until = now + round_time * share

    def troubled(self, place, view, error):
        """One place's trouble must not stop the others: said once, not at every view."""
        text = "%s: %s" % (type(error).__name__, error)
        if self.trouble.get(place) != text:
            self.trouble[place] = text
            self.voice(place)(
                "Takt %s: Das ging nicht (%s). SamurAI versucht es mit den nächsten Ansichten wieder."
                % (view.get("tick"), text)
            )
            tb = traceback.format_exc()
            if tb and tb.strip() != "NoneType: None":
                _log_traceback(tb)

    def places(self, view):
        """The places she plays in the match this view shows.

        Precedence:
        1. Explicit `--slot`: `[self.slot]`.
        2. Authoritative `--seat-manifest` (`selfaware-seat-manifest.v1`): ONLY the exact
           scheduled `(slot, ai_id)` pairs in `manifest["slot_ai_map"]` (+ `self.also`),
           never grabbing unrelated native AI opponents even if they share an AI ID.
        3. Standard discovery + explicit `--seat-profile` slots (`self.seat_profiles` keys):
           acquires configured AI IDs plus any explicitly profiled slot without touching
           unrelated native AI slots.
        """
        if self.slot is not None:
            return [self.slot]
        players = view.get("players") or []
        manifest = getattr(self, "seat_manifest", None)
        if manifest is not None:
            slot_ai_map = manifest.get("slot_ai_map") or {}
            scheduled = set()
            for p in players:
                sl = p.get("slot")
                if sl is None or int(sl) not in slot_ai_map:
                    continue
                cur_ai = p.get("current_ai")
                if cur_ai is None or int(cur_ai) == int(slot_ai_map[int(sl)]):
                    scheduled.add(int(sl))
            return sorted(scheduled | set(self.also)) or [None]
        cfg = getattr(self, "engine_config", None)
        if cfg is not None and hasattr(cfg, "configured_ai_ids"):
            cfg_key = (
                id(cfg),
                getattr(cfg, "source_path", None),
                getattr(cfg, "personalities", None),
            )
            cached = getattr(self, "_ai_ids_cache", None)
            if cached is not None and cached[0] == cfg_key:
                ai_ids = cached[1]
            else:
                from pathlib import Path

                ai_ids = frozenset({HER_COMPUTER, *cfg.configured_ai_ids(repo_root=Path(REPO))})
                self._ai_ids_cache = (cfg_key, ai_ids)
        else:
            ai_ids = (HER_COMPUTER,)
        shown = {p["slot"] for p in players if p.get("current_ai") in ai_ids}
        profile_slots = {
            int(p["slot"])
            for p in players
            if p.get("slot") is not None and int(p["slot"]) in (self.seat_profiles or {})
        }
        return sorted(shown | profile_slots | set(self.also)) or [None]

    def voice(self, place):
        """What a Player says goes out with her place in front as soon as she plays more than one."""

        def say(text):
            several = place is not None and len(self.players) > 1
            self.say("Platz %d: %s" % (place, text) if several else text)

        return say

    def step(self, view):
        self.hear_press(view)
        cache = getattr(self, "cache", None)
        if (
            view.get("view") != MATCH_VIEW
        ):  # a menu, the lobby, or an eye that does not name the screen
            if cache is not None:
                cache.note_outside(view)
            for player in self.players.values():
                player.step(view)
            return
        reloaded = any(
            getattr(player, "load_seen", lambda _v: False)(view) for player in self.players.values()
        )
        if cache is not None and cache.sync(view, reloaded=reloaded):
            self.board.clear()
            self.fronts.clear()
            self.campaigns.clear()
            self.team_boards.clear()
            self.team_fronts.clear()
            self.team_campaigns.clear()
            self.next_glance.clear()
            self.castle_until = None
            self._next_seat = None
            if self.press is not None and hasattr(self.press, "reset_epoch"):
                self.press.reset_epoch()
            prev_rev = getattr(self.roads, "rev", None)
            self.roads.__init__()
            if prev_rev is not None and hasattr(self.roads, "rev"):
                self.roads.rev = prev_rev + 1
        self._team_of = {p["slot"]: p.get("team") for p in view.get("players") or ()}
        wanted = self.places(view)
        for place in [place for place in self.players if place not in wanted]:
            self.players.pop(place).leave()
        for place in wanted:
            if place not in self.players:
                how = "told" if self.slot is not None or place in self.also else "shown"
                self.seat(place, how)
            self._bind_team(view, place)
        self.name_places(view, wanted)
        order = list(wanted)
        if self._next_seat in order:
            idx = order.index(self._next_seat)
            order = order[idx:] + order[:idx]
        for turn, place in enumerate(order):
            if turn and self.fresh:
                # the game has run on while she was at work for the place before
                now = self.fresh()
                if (
                    now is None
                    or any(now.get(n) != view.get(n) for n in ("view", "seed", "map"))
                    or now.get("tick", 0) < view.get("tick", 0)
                    or now.get("seats_kept") != view.get("seats_kept")
                ):
                    break  # resume from `place` on the next step instead of starving trailing seats
                view = now
            self._next_seat = order[(turn + 1) % len(order)] if order else None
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

    def leave(self):
        for player in list(self.players.values()):
            try:
                player.leave()
            except Exception:
                journal = getattr(player, "journal", None)
                if journal is not None:
                    try:
                        journal.close()
                    except Exception:
                        pass

    def closing(self, reason="game_closed"):
        for player in list(self.players.values()):
            try:
                if reason == "game_closed":
                    player.closing()
                else:
                    try:
                        player.closing(reason=reason)
                    except TypeError:
                        player.closing()
            except Exception:
                journal = getattr(player, "journal", None)
                if journal is not None:
                    try:
                        journal.close()
                    except Exception:
                        pass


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
        place: sorted(
            p for p in teams if p != place and team is not None and team > 0 and teams[p] == team
        )
        for place, team in teams.items()
    }


A_SECOND = 1000  # milliseconds
STOP_POLL_MS = 250  # bounded wait slice so --stop-file / stop signals flush gzip archives cleanly
WAIT_OBJECT_0 = (
    0  # source: WinBase.h WAIT_OBJECT_0 - what a wait answers for a process that has ended
)
WAIT_TIMEOUT = 258  # source: WinError.h WAIT_TIMEOUT
WAIT_FAILED = 0xFFFFFFFF  # source: WinBase.h WAIT_FAILED
THREAD_JOIN_S = 2.0  # bounded join timeout for the quick-hand daemon thread on shutdown


def ended(k32, process):
    """True when the game's process has ended. Asked before every command of hers: a command into a game that is gone
    waits for its answer as long as the command channel allows. Measured 24.12.2026 (team probe 5): the game was
    closed while she played three places, and her program went on for minutes - every command of every place waited
    20 seconds and was said to have failed."""
    if not process:
        return False
    return k32.WaitForSingleObject(process, 0) == WAIT_OBJECT_0


def only_one(name):
    """A named lock of Windows. None when another SamurAI already holds it - two of them would both build for her place."""
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateMutexW.restype = wintypes.HANDLE
    k32.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
    k32.CloseHandle.argtypes = [wintypes.HANDLE]
    handle = k32.CreateMutexW(None, False, name)
    if not handle:
        return None
    if ctypes.get_last_error() == ALREADY_EXISTS:
        k32.CloseHandle(handle)
        return None
    return handle


def read_eye(path):
    """(view, written): the eye's view and the moment its file was written - the file's own time stamp in nanoseconds,
    taken from the very handle the view is read from. (None, None) while the eye is just swapping the file in."""
    try:
        with open_shared(path) as file:
            written = os.fstat(file.fileno()).st_mtime_ns
            view = json.loads(file.read().decode("utf-8"))
    except (OSError, ValueError):
        return None, None
    if not isinstance(view, dict):
        return None, None
    # the eye writes an empty table as a list (Lua knows one kind of table): on 24.12.2026 a view of tick 23 with four
    # castles and no unit counted yet stopped her for that view ("'list' object has no attribute 'get'")
    for table in ("units", "buildings"):
        if not isinstance(view.get(table), dict):
            view[table] = {}
    return view, written


class Eye:
    """The eye's file, read once for her brain and her quick hand together: opening a file the game has just written takes about
    8 ms (belege/2026-12-26_raubzug/datei_dauer.txt), and between two questions her brain looks at it for every place of hers."""

    def __init__(self, path):
        self.path, self.reading, self.known, self.shown = path, threading.Lock(), None, (None, None)

    def look(self):
        """(view, written) as read_eye gives it. Every view the eye writes is a new file, so its number, its time and its size tell
        whether it has been read already."""
        with self.reading:
            try:
                now = os.stat(self.path)
            except OSError:  # just being swapped in
                return None, None
            file = now.st_ino, now.st_mtime_ns, now.st_size
            if self.known != file:
                self.shown = read_eye(self.path)
                # another one may have been swapped in since: then this one is read again
                self.known = file if self.shown[1] == now.st_mtime_ns else None
            return self.shown


def watch_eye(k32, handle, look, stop=None):
    """A call for her quick hand: it sleeps until something has been written in the folder `handle` watches - a second at most, so that it
    sees when it is over -, and gives what the eye shows then, or None. `look` is Eye.look."""

    def shown():
        res = k32.WaitForSingleObject(handle, A_SECOND)
        if res == WAIT_FAILED:
            if stop is not None:
                stop()
            return None
        if res != WAIT_TIMEOUT and not k32.FindNextChangeNotification(handle):
            if stop is not None:
                stop()
            return None
        return look()[0]

    return shown


def mark(view, written):
    """What tells one view of the eye from another: the moment its file was written, and its tick, map and screen.

    A view is new when the eye wrote its file again - also with the same tick, map and screen. That is a saved game
    loaded at the tick the last view stood at. Measured on the laptop on 23.12.2026 (pruefe_probelauf_laptop.txt, steps 8
    and 9): she had attached to a match held at tick 318, the save was loaded twice, the eye wrote tick 318 on the match
    screen again each time, and she took it for the view she already knew and said nothing. Tick, map and screen stay in
    the mark for a file system that keeps time too coarsely to tell two writes apart."""
    return (written, view["tick"], view.get("map"), view.get("view"))


def refresh_eye(bridge):
    """Put the repo's eye.lua next to the bridge if the one there differs. True when it was replaced. The game loads the
    file once, so this helps only before the game starts."""
    source = os.path.join(HERE, "eye", "eye.lua")
    target = os.path.join(bridge, "eye.lua")
    with io.open(source, "rb") as f:
        new = f.read()
    try:
        with io.open(target, "rb") as f:
            old = f.read()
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
_YIELD_MEM_LOCK = threading.Lock()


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


_SAY = say


def _log_traceback(tb_text):
    """Write a full traceback into LOG without printing it to stdout."""
    if say is not _SAY and LOG == _DEFAULT_LOG:
        return
    with SAYING:
        try:
            os.makedirs(os.path.dirname(LOG), exist_ok=True)
            with io.open(LOG, "a", encoding="utf-8") as f:
                f.write(tb_text)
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


SEAT_MANIFEST_SCHEMA = "selfaware-seat-manifest.v1"
SEAT_MANIFEST_ENV = "SELFAWARE_SEAT_MANIFEST"


def parse_seat_manifest_path(argv, env=None):
    """Parse optional `--seat-manifest PATH` (or `--seat-manifest=PATH`), falling back to
    `SELFAWARE_SEAT_MANIFEST` environment variable."""
    for at, word in enumerate(argv or ()):
        if word == "--seat-manifest":
            if at + 1 >= len(argv) or not argv[at + 1]:
                raise ValueError("--seat-manifest expects a file path")
            return argv[at + 1]
        if word.startswith("--seat-manifest="):
            path = word.split("=", 1)[1]
            if not path:
                raise ValueError("--seat-manifest expects a file path")
            return path
    env_map = os.environ if env is None else env
    raw_env = env_map.get(SEAT_MANIFEST_ENV)
    return raw_env.strip() if isinstance(raw_env, str) and raw_env.strip() else None


def load_seat_acquisition_manifest(path):
    """Load and strictly validate a `selfaware-seat-manifest.v1` JSON manifest.

    Returns normalized dict with:
      - `schema`: `"selfaware-seat-manifest.v1"`
      - `seats_txt`: slot-scoped `slot:ai_id` tokens (NEVER wildcard `*:ai_id` or `*:*`!)
      - `slot_ai_map`: `{int(slot): int(ai_id)}`
      - `pack_paths`: `{int(slot): str(pack_path)}`
      - `freeze_learning`: `bool`
      - `seats`: validated list of seat dicts
    """
    if not path:
        return None
    with io.open(path, encoding="utf-8") as fh:
        raw = json.load(fh)
    if not isinstance(raw, dict):
        raise ValueError(f"Seat acquisition manifest at {path} must be a JSON object")
    if raw.get("schema") != SEAT_MANIFEST_SCHEMA:
        raise ValueError(
            f"Unsupported seat acquisition manifest schema {raw.get('schema')!r}; "
            f"expected {SEAT_MANIFEST_SCHEMA!r}"
        )
    raw_seats = raw.get("seats")
    if not isinstance(raw_seats, list):
        raise ValueError("Seat acquisition manifest 'seats' must be a list")

    slot_ai_map = {}
    pack_paths = {}
    seats = []
    for entry in raw_seats:
        if not isinstance(entry, dict):
            raise ValueError(f"Invalid seat entry in manifest: {entry!r}")
        sl = int(entry["slot"])
        ai = int(entry["ai_id"])
        if not (1 <= sl <= 8 and 1 <= ai <= 16):
            raise ValueError(f"Out-of-range seat/ai_id in manifest: ({sl}, {ai})")
        if sl in slot_ai_map and slot_ai_map[sl] != ai:
            raise ValueError(
                f"Conflicting ai_id for slot {sl} in manifest: {slot_ai_map[sl]} vs {ai}"
            )
        slot_ai_map[sl] = ai
        pp = entry.get("pack_path")
        if isinstance(pp, str) and pp.strip():
            pack_paths[sl] = pp.strip()
        seats.append(dict(entry, slot=sl, ai_id=ai))

    expected_tokens = {f"{int(s['slot'])}:{int(s['ai_id'])}" for s in seats}
    raw_seats_txt = str(raw.get("seats_txt") or "").strip()
    parsed_tokens = []
    if raw_seats_txt:
        for tok in raw_seats_txt.split():
            if ":" not in tok:
                raise ValueError(f"Invalid seats_txt token {tok!r} in manifest")
            p_s, k_s = tok.split(":", 1)
            if p_s == "*" or k_s == "*" or not p_s.isdigit() or not k_s.isdigit():
                raise ValueError(
                    f"Seat acquisition manifest requires slot-scoped S:AI tokens (never wildcards), got {tok!r}"
                )
            sl_t, ai_t = int(p_s), int(k_s)
            if not (1 <= sl_t <= 8 and 1 <= ai_t <= 16):
                raise ValueError(f"Out-of-range seats_txt token {tok!r} in manifest")
            norm_tok = f"{sl_t}:{ai_t}"
            if norm_tok not in expected_tokens:
                raise ValueError(
                    f"Unauthorized seats_txt token {norm_tok!r} not derived from manifest 'seats' "
                    f"({sorted(expected_tokens)})"
                )
            if norm_tok not in parsed_tokens:
                parsed_tokens.append(norm_tok)
        seats_txt = " ".join(parsed_tokens)
    else:
        seats_txt = " ".join(f"{sl}:{ai}" for sl, ai in sorted(slot_ai_map.items()))

    return {
        "schema": SEAT_MANIFEST_SCHEMA,
        "seats_txt": seats_txt,
        "slot_ai_map": slot_ai_map,
        "pack_paths": pack_paths,
        "freeze_learning": bool(raw.get("freeze_learning", False)),
        "seats": seats,
        "source_path": str(path),
    }


def seat_order(slot, also=(), engine_config=None, seat_manifest=None, seat_profiles=None):
    """Which seats the eye in the game keeps hers (ai/eye/eye.lua, keep_seats):
    - explicit `--slot`: `"%d:*" % slot`
    - authoritative `seat_manifest`: exact slot-scoped `S:AI` tokens from `seat_manifest["seats_txt"]`
      (NEVER wildcard `*:ai_id`!) plus any explicit `also` slots not already named
    - standard mode: every place of her own kind (plus validated UCP3 personalities), plus any
      explicit `--seat-profile` slots and `--also` slots (slot-scoped `S:*`)."""
    if slot is not None:
        return "%d:*" % slot
    if seat_manifest is not None:
        base_tokens = [tok for tok in str(seat_manifest.get("seats_txt") or "").split() if tok]
        covered_slots = set((seat_manifest.get("slot_ai_map") or {}).keys())
        for place in also:
            if int(place) not in covered_slots:
                base_tokens.append("%d:*" % int(place))
        return " ".join(base_tokens)
    from pathlib import Path

    ai_ids = {HER_COMPUTER}
    if engine_config is not None and hasattr(engine_config, "configured_ai_ids"):
        ai_ids |= set(engine_config.configured_ai_ids(repo_root=Path(REPO)))
    explicit_slots = list(also)
    for sp_slot in sorted(int(k) for k in (seat_profiles or ())):
        if sp_slot not in explicit_slots:
            explicit_slots.append(sp_slot)
    return " ".join(
        ["*:%d" % ai_id for ai_id in sorted(ai_ids)] + ["%d:*" % place for place in explicit_slots]
    )


def refresh_held_seats(
    held, slot, also=(), engine_config=None, seat_manifest=None, seat_profiles=None
):
    """Atomically rewrite the already-held `seats.txt` file descriptor in-place (without releasing the
    Windows exclusive lock) once UCP3 `selfaware-engine/init.lua` writes the current session's config."""
    if not held:
        return
    data = seat_order(
        slot,
        also,
        engine_config=engine_config,
        seat_manifest=seat_manifest,
        seat_profiles=seat_profiles,
    ).encode("ascii")
    os.lseek(held[0], 0, os.SEEK_SET)
    os.write(held[0], data)
    os.ftruncate(held[0], len(data))


def hold_seats(bridge, slot, also=(), engine_config=None, seat_manifest=None, seat_profiles=None):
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
    try:
        number = msvcrt.open_osfhandle(handle, 0)
    except Exception:
        k32.CloseHandle(handle)
        raise
    try:
        os.write(
            number,
            seat_order(
                slot,
                also,
                engine_config=engine_config,
                seat_manifest=seat_manifest,
                seat_profiles=seat_profiles,
            ).encode("ascii"),
        )
    except Exception:
        os.close(number)
        raise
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
    data = " ".join("%d:*" % place for place in sorted(others)).encode("ascii")
    os.lseek(held[0], 0, os.SEEK_SET)
    os.write(held[0], data)
    os.ftruncate(held[0], len(data))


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
        # Non-vanilla/modded query: require exact balance fingerprint (never mix with Vanilla!).
        if row_fp is not None:
            return str(row_fp) == target_fp
        return isinstance(row_game, str) and (
            row_game == game or row_game == target_key or row_game.endswith(f":{target_fp}")
        )

    # Reject rows explicitly tagged with a non-vanilla balance fingerprint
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
        with io.open(path, encoding="utf-8") as f:
            return json.load(f).get("retool_fletchers") is True
    except (OSError, ValueError, AttributeError):
        return False


def load_bridge_engine_config(bridge_dir, *, prev_mtime_ns=None):
    """Load optional UCP3 `selfaware_engine_config.json` from `bridge_dir` when present.

    When `prev_mtime_ns` is provided (cold launch where a prior config file already existed
    before the game started), ignores the file unless the newly launched game rewrote it
    (`st_mtime_ns > prev_mtime_ns`) so uninstalled UCP3 personalities never hijack vanilla seats.
    """
    cfg_path = os.path.join(bridge_dir, ENGINE_CONFIG_NAME)
    if not os.path.isfile(cfg_path):
        return None
    if prev_mtime_ns is not None:
        try:
            if os.stat(cfg_path).st_mtime_ns <= int(prev_mtime_ns):
                return None
        except OSError:
            return None
    from ai.mind.decision import load_engine_config

    return load_engine_config(cfg_path)


def told(path, game, *, rules=None):
    """{ware: the gold a worker of its chain brings in a month} as measured for this game/balance before
    (ai/catalog/worths.json). Unifies all Vanilla 1.41 aliases (`hillclimb-vanilla:8376320`, `steam:8376320`,
    `vanilla:8383664`) via `economy.resolve_prior_entry` while isolating Ascension/modded balances."""
    try:
        with io.open(path, encoding="utf-8") as f:
            data = json.load(f)
            entries = data["measured"]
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


def parse_seat_profiles(argv):
    """Parse repeatable `--seat-profile slot=path.json` arguments into `{slot: path}`."""
    profiles = {}
    for at, word in enumerate(argv):
        if word == "--seat-profile" and at + 1 < len(argv):
            raw = argv[at + 1]
            if "=" not in raw:
                raise ValueError("--seat-profile expects slot=path.json, got %r" % raw)
            slot_text, path = raw.split("=", 1)
            profiles[int(slot_text)] = path
    return profiles


def parse_stop_file(argv):
    """Parse optional `--stop-file PATH` (or `--stop-file=PATH`) graceful shutdown flag."""
    for at, word in enumerate(argv):
        if word == "--stop-file":
            if at + 1 >= len(argv) or not argv[at + 1]:
                raise ValueError("--stop-file expects a file path")
            return argv[at + 1]
        if word.startswith("--stop-file="):
            path = word.split("=", 1)[1]
            if not path:
                raise ValueError("--stop-file expects a file path")
            return path
    return None


def parse_frozen_prior_path(argv):
    """Parse optional `--frozen-prior PATH` (or `--frozen-prior=PATH`) immutable prior file."""
    for at, word in enumerate(argv or ()):
        if word == "--frozen-prior":
            if at + 1 >= len(argv) or not argv[at + 1]:
                raise ValueError("--frozen-prior expects a file path")
            return argv[at + 1]
        if word.startswith("--frozen-prior="):
            path = word.split("=", 1)[1]
            if not path:
                raise ValueError("--frozen-prior expects a file path")
            return path
    return None


def load_frozen_prior(spec):
    """Load an immutable `frozen_prior` dict (from a dict or JSON file path), or return None."""
    if spec is None:
        return None
    if isinstance(spec, dict):
        return copy.deepcopy(spec)
    with io.open(str(spec), encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data, dict):
        raise ValueError(f"Frozen prior at {spec} must be a JSON object")
    return data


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
    frozen = "--frozen" in argv
    frozen_prior_path = parse_frozen_prior_path(argv)
    match_uid = argv[argv.index("--match-id") + 1] if "--match-id" in argv else None
    stop_on_gameover = "--stop-on-gameover" in argv
    stop_file = parse_stop_file(argv)
    seat_manifest_path = parse_seat_manifest_path(argv)
    seat_manifest = (
        load_seat_acquisition_manifest(seat_manifest_path) if seat_manifest_path else None
    )
    if seat_manifest is not None and seat_manifest.get("freeze_learning"):
        frozen = True
    base_frozen_prior = None
    if frozen_prior_path:
        base_frozen_prior = load_frozen_prior(frozen_prior_path)
        frozen = True
    elif seat_manifest is not None and seat_manifest.get("frozen_prior") is not None:
        base_frozen_prior = load_frozen_prior(seat_manifest["frozen_prior"])
        frozen = True
    seat_profiles = parse_seat_profiles(argv)
    if seat_manifest is not None and seat_manifest.get("pack_paths"):
        seat_profiles = {**seat_manifest["pack_paths"], **seat_profiles}
    match_dir = argv[argv.index("--match-dir") + 1] if "--match-dir" in argv else MATCHES
    if "--snapshot-ticks" in argv:
        snap_val = int(argv[argv.index("--snapshot-ticks") + 1])
        snapshot_ticks = None if snap_val <= 0 else snap_val
    else:
        snapshot_ticks = getattr(limits, "SNAPSHOT_TICKS", None)
    lock = only_one(shc.starter_lock_name())
    if lock is None:
        say("SamurAI läuft für dieses Spiel schon. Dieses Fenster kann zu.")
        try:  # keep the window open so that the line can be read; without a keyboard there is nothing to keep open
            if sys.stdin and sys.stdin.isatty():
                input("Eingabetaste schließt dieses Fenster. ")
        except EOFError:
            pass
        return 1
    held, proc, lists, channel, press, player = [], None, None, None, None, None
    change, beside, quick_thread = None, None, None
    closed_player, released_seats = False, False
    stop_requested = {"flag": False, "signal": None}
    prev_signals = []
    if threading.current_thread() is threading.main_thread():

        def _on_stop_signal(signum, _frame):
            stop_requested["flag"] = True
            stop_requested["signal"] = signum

        for sig_name in ("SIGINT", "SIGTERM", "SIGBREAK"):
            sig = getattr(signal, sig_name, None)
            if sig is None:
                continue
            try:
                prev = signal.getsignal(sig)
                signal.signal(sig, _on_stop_signal)
                prev_signals.append((sig, prev))
            except (OSError, ValueError):
                pass
    try:
        say("SamurAI startet (Spielordner %s)." % base)
        unfit = game_trouble(bridge)
        if unfit:
            for line in unfit:
                say(line)
            return 1
        pid, proc = check.game_process(base)
        running = {"process": proc}  # the game's process as the loop below knows it, for send()
        cold_launch = not proc and "--attach" not in argv
        cfg_file = os.path.join(bridge, ENGINE_CONFIG_NAME)
        prev_cfg_mtime_ns = None
        if cold_launch and os.path.isfile(cfg_file):
            try:
                prev_cfg_mtime_ns = os.stat(cfg_file).st_mtime_ns
            except OSError:
                prev_cfg_mtime_ns = None
        # On attach to an already-running game, honor its current session's bridge config immediately;
        # on cold launch, hold only base seats first so stale uninstalled configs never hijack vanilla seats,
        # then reconcile the held file once the launched game's Lua module writes the fresh session config.
        pre_engine_config = None if cold_launch else load_bridge_engine_config(bridge)
        # before the game is started: the eye keeps her seat from the first tick of the first match, also a loaded one
        try:
            hold_kw = {}
            if pre_engine_config is not None and _accepts_kwarg(hold_seats, "engine_config"):
                hold_kw["engine_config"] = pre_engine_config
            if seat_manifest is not None and _accepts_kwarg(hold_seats, "seat_manifest"):
                hold_kw["seat_manifest"] = seat_manifest
            if seat_profiles and slot is None and _accepts_kwarg(hold_seats, "seat_profiles"):
                hold_kw["seat_profiles"] = seat_profiles
            held, seat_kept = hold_seats(bridge, slot, also, **hold_kw), True
        except OSError as error:
            held, seat_kept = [], False
            say(
                "Ich kann dem Auge im Spiel meine Plätze nicht nennen (%s). Es gäbe jeden Platz eines Computerspielers, den "
                "ich übernehme, sofort an ihn zurück. Ich spiele darum nur Plätze, auf denen kein Computerspieler sitzt."
                % error
            )
        atexit.register(release_seats, held, bridge)
        if cold_launch:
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
        exp_path = os.path.join(match_dir, EXPERIENCE)
        base_learnt = [] if frozen else lessons(exp_path, game_key)
        fills = fills_moats(bridge)
        engine_config = load_bridge_engine_config(bridge, prev_mtime_ns=prev_cfg_mtime_ns)
        if held and engine_config != pre_engine_config:
            try:
                ref_kw = {}
                if _accepts_kwarg(refresh_held_seats, "engine_config"):
                    ref_kw["engine_config"] = engine_config
                if seat_manifest is not None and _accepts_kwarg(
                    refresh_held_seats, "seat_manifest"
                ):
                    ref_kw["seat_manifest"] = seat_manifest
                if (
                    seat_profiles
                    and slot is None
                    and _accepts_kwarg(refresh_held_seats, "seat_profiles")
                ):
                    ref_kw["seat_profiles"] = seat_profiles
                refresh_held_seats(held, slot, also, **ref_kw)
            except OSError:
                pass

        def send(commands):
            """Through the command channel - but nothing into a game that has ended (ended() says why)."""
            if ended(k32, running["process"]):
                raise hands.NoAnswer("the game has ended")
            return shc.senden(commands)

        # as a partner: a look with shc beside her (pruefe, zustand) must not lock her out of the command channel
        channel = shc.share_channel()
        atexit.register(channel.freigeben)
        try:
            cmd_dir = os.path.dirname(COMMAND_LOG)
            if cmd_dir:
                os.makedirs(cmd_dir, exist_ok=True)
            channel.OUT = io.open(
                COMMAND_LOG, "a", encoding="utf-8"
            )  # what it notes about her commands
        except OSError:
            channel.OUT = None
        asks = wire.Line(send)  # one line to the game for her brain and her quick hand

        def lord_lock(tick, units, place):
            """Daniel's rule of 11.10.2026 sits in the command channel (selfaware.execution.lordschutz): her own lord is taken out of
            every attack on another one. The lock acts only on lords it knows; the older controller told it every round, and so
            does she."""
            from selfaware.execution import lordschutz

            known = {u["nr"]: {"typ": u["type"], "besitzer": u["owner"]} for u in units}
            lordschutz.aktualisieren(tick, known, place)

        def make(place, how, speak, *, frozen_prior=None):
            """A Player for one place of the match, with the record of that place."""
            from pathlib import Path

            profile_path = seat_profiles.get(place, SELECTION)
            explicit_profile = profile_path if place in seat_profiles else None
            if explicit_profile is None and engine_config is not None:
                resolved_pack = engine_config.resolve_personality_pack(place, repo_root=Path(REPO))
                if resolved_pack is not None:
                    explicit_profile = str(resolved_pack)
            eff_frozen_prior = (
                load_frozen_prior(frozen_prior)
                if frozen_prior is not None
                else (copy.deepcopy(base_frozen_prior) if base_frozen_prior is not None else None)
            )
            eff_frozen = bool(frozen or eff_frozen_prior is not None)
            return Player(
                asks.ask,
                table,
                read_file,
                speak,
                names,
                getattr(limits, "BUILD_ORDER_TICKS", None),
                place,
                journal=record.Journal(
                    match_dir,
                    game,
                    utc_now,
                    new_id,
                    speak,
                    head,
                    seat=place,
                    match_uid=match_uid,
                    frozen_runtime=eff_frozen,
                ),
                since=since,
                snapshot_ticks=snapshot_ticks,
                release=lambda: drop_seat(
                    held, bridge, [p for p in player.players if p not in (None, place)]
                ),
                how=how,
                lock=lord_lock,
                seat_kept=seat_kept,
                experience=None if eff_frozen else exp_path,
                game_key=game_key,
                known=None
                if (eff_frozen and eff_frozen_prior is not None)
                else told(PRIOR, game_key),
                learnt=[] if eff_frozen else list(base_learnt),
                retool=retools(profile_path),
                aside=aside,
                fills=fills,
                ring_plans=mason.aside,
                frozen=eff_frozen,
                frozen_prior=eff_frozen_prior,
                physics_priors=True,
                match_uid=match_uid,
                match_uid_file=os.path.join(bridge, "match_uid.txt"),
                profile=explicit_profile,
                probe_rules=(
                    bool(engine_config.balance_auto_probe)
                    if (engine_config is not None and getattr(engine_config, "enabled", False))
                    else True
                ),
                yield_memory_path=(
                    None if eff_frozen else os.path.join(match_dir, "yield_memory.json")
                ),
                engine_config=engine_config,
            )

        press, eye = hands.Press(asks.ride), Eye(eye_file)
        player = Seats(
            make,
            say,
            slot,
            also,
            fresh=lambda: eye.look()[0],
            press=press,
            engine_config=engine_config,
            seat_manifest=seat_manifest,
            seat_profiles=seat_profiles,
        )
        stale, written = eye.look()
        # what lies in the file when she starts is not new: it can be the last view of an earlier game run. Everything the
        # eye writes from now on is new (mark) - also a view with the same tick, map and screen as this one. That holds for
        # a place Daniel named too: on 24.12.2026 she took such a view for the running match when started with --slot, and
        # sent her take-over into a game that was just starting (SAI_2026-12-24_probe_uebernahme-neu.txt, step 11).
        seen = mark(stale, written) if stale else None
        # Watch only the bridge folder (non-recursive) so ucp3.log writes in `base` do not wake the main loop
        change = k32.FindFirstChangeNotificationW(bridge, False, check.FILE_NOTIFY)
        if change in (None, check.BAD_HANDLE):
            say("Ich kann den Spielordner nicht beobachten (Fehler %d)." % ctypes.get_last_error())
            return 1
        # her quick hand works beside this loop and sleeps on the eye's folder by itself (hands.Press)
        beside = k32.FindFirstChangeNotificationW(bridge, False, check.FILE_NOTIFY)
        if beside not in (None, check.BAD_HANDLE):
            shown = watch_eye(k32, beside, eye.look, press.close)
            quick_thread = threading.Thread(
                target=press.work, args=(shown,), name="quick hand", daemon=True
            )
            quick_thread.start()
        if slot is None:
            say(
                "SamurAI wartet auf ein Gefecht, in dem sie gewählt ist - als Gegner oder als Verbündete (letzter Kopf in "
                "der Auswahl)." + ("".join(" Platz %d spielt sie auch." % place for place in also))
            )
        else:
            say("SamurAI wartet auf ein Gefecht und spielt dort Platz %d." % slot)

        def _stop_reason():
            if stop_file and os.path.exists(stop_file):
                return "Stopp-Datei erkannt (%s)" % stop_file
            if stop_requested["flag"]:
                return "Stoppsignal empfangen (%s)" % stop_requested["signal"]
            return None

        trouble = None
        while True:
            stop_msg = _stop_reason()
            if stop_msg is not None:
                say("%s. SamurAI hört sauber auf." % stop_msg)
                break
            if not proc:
                pid, proc = check.game_process(base)
                running["process"] = proc
                if proc:
                    say("Das Spiel läuft (Prozess %d)." % pid)
            handles = [change] + ([proc] if proc else [])
            arr = (check.H * len(handles))(*handles)
            wait_ms = STOP_POLL_MS if (stop_file or prev_signals) else check.INFINITE
            woke = u32.MsgWaitForMultipleObjects(len(handles), arr, False, wait_ms, NO_MESSAGES)
            stop_msg = _stop_reason()
            if stop_msg is not None:
                say("%s. SamurAI hört sauber auf." % stop_msg)
                break
            if woke == WAIT_TIMEOUT:
                continue
            if woke == WAIT_FAILED:
                say(
                    "Warten auf das Spiel ist fehlgeschlagen (Fehler %d)."
                    % getattr(ctypes, "get_last_error", lambda: 0)()
                )
                return 1
            if woke == len(handles) - 1 and proc:
                press.close()
                asks.quiet(shc.empty_command_file)  # her last command must not run in the next game
                player.closing()
                closed_player = True
                release_seats(held, bridge)
                released_seats = True
                say("Das Spiel ist beendet. SamurAI hört auf.")
                return 0
            if not k32.FindNextChangeNotification(change):
                say(
                    "Ich kann den Spielordner nicht mehr beobachten (Fehler %d)."
                    % getattr(ctypes, "get_last_error", lambda: 0)()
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
                    _log_traceback(traceback.format_exc())
            stop_msg = _stop_reason()
            if stop_msg is not None:
                say("%s. SamurAI hört sauber auf." % stop_msg)
                break
            if stop_on_gameover and view.get("game_over"):
                press.close()
                player.closing()
                closed_player = True
                release_seats(held, bridge)
                released_seats = True
                say("Partie beendet (game_over). SamurAI hört auf.")
                return 0
        return 0
    finally:
        for sig, prev in prev_signals:
            try:
                signal.signal(sig, prev)
            except (OSError, ValueError):
                pass
        if press is not None:
            press.close()
        if quick_thread is not None and quick_thread.is_alive():
            quick_thread.join(THREAD_JOIN_S)
        if player is not None and not closed_player:
            player.closing(reason="starter_stopped")
        if not released_seats and held:
            release_seats(held, bridge)
        if lists is not None and hasattr(lists, "close"):
            lists.close()
        if channel is not None and getattr(channel, "OUT", None) is not None:
            try:
                channel.OUT.close()
            except OSError:
                pass
            channel.OUT = None
        find_close = getattr(k32, "FindCloseChangeNotification", None)
        if find_close is not None:
            for handle in (change, beside):
                if handle not in (None, check.BAD_HANDLE):
                    find_close(handle)
        close_handle = getattr(k32, "CloseHandle", None)
        if close_handle is not None:
            for handle in (proc, lock):
                if handle not in (None, check.BAD_HANDLE):
                    close_handle(handle)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
