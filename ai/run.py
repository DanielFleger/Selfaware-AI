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
import ctypes
import datetime
import importlib.util
import io
import json
import os
import subprocess
import sys
import time
import uuid
from ctypes import wintypes

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
os.environ.setdefault("SHC_INSTANZ", "vanilla")
sys.path.insert(0, os.path.join(REPO, "src"))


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
    spec = importlib.util.spec_from_file_location(name, os.path.join(REPO, *parts))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


hands = load("samurai_hands", "ai", "hands", "hands.py")
economy = load("samurai_economy", "ai", "brain", "economy.py")
growth = economy.growth
situation = load("samurai_situation", "ai", "brain", "situation.py")
army = load("samurai_army", "ai", "brain", "army.py")
layout = load("samurai_layout", "ai", "brain", "layout.py")
castle = load("samurai_castle", "ai", "brain", "castle.py")
works = load("samurai_works", "ai", "brain", "works.py")
watch = situation.watch
record = load("samurai_record", "ai", "record", "record.py")

MATCHES = os.path.join(
    REPO, "data", "research", "matches"
)  # one record per match (ai/record/record.py)
SAMURAI = 17  # source: measured 22.12.2026, probe 1 - the eye shows aiType 17 on the abbot's place, which is SamurAI's
HER_COMPUTER = (
    SAMURAI - 1
)  # source: measured 24.12.2026 - the Rat read aiType 2 and computer player (currentAI) 1; hers by the same rule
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
    works.ARMOURY,
)  # what is worked up from her stockpile, or carried into it: the shorter the way, the more of it
PURPOSE_OF = {
    "worth": "income",
    "trial": "trial",
    "food": "food",
    "wood": "wood",
}  # why her reckoning named a workplace (ai/brain/works.py, choose) -> the purpose in her record
RECENT = 3  # source: own choice SAI 25.12.2026, not measured - Daniel's to decide: the month ends of a chain her
# reckoning looks back on
COMFORTS = (
    economy.INN,
    economy.CHAPEL,
)  # what she builds for popularity, where the game's table has it
SAFETY = (economy.WELL,)  # what she builds against fire, where the game's table has it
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
DURABLE_MONTHS = 24  # source: own choice SAI 25.12.2026, not measured - Daniel's to decide: the game months within
# which the price of a building that costs gold has to come back - an inn, a workshop. Such a building stands for
# the rest of the match. By the base game's prices an inn that covers 30 people brings 9 to 16 gold a month beyond
# its ale and costs 180 (100 gold, 20 wood at 4): back in 11 to 20 months - with the 9 to 12 months she allows gold
# turned into wood (months_left) no inn would ever pay. A poleturner costs 140 and brought 1 to 3 gold a month in
# Daniel's match of 25.12.2026: back in 47 to 140 months - she built 31 of them on one place
BOOKS = 2  # the version of her books. A month end she wrote down with other books says nothing to her now
# (experience): until 25.12.2026 her stockpile kept its four parts, and a chain whose ware found no part - ale,
# flour, hops, often iron - brought nothing she could count. 1820 such month ends lie in her file
WELL_TRIES = 2  # source: own choice SAI 25.12.2026, not measured - Daniel's to decide: after so many wells in a row
# that did not come about, or so many stockpile blocks, she leaves that building for this game month. One that never
# comes about would hold every other one back: she gives one building order at a time
EXPERIENCE = "worths.jsonl"  # next to her records: one line for every month end she has counted (close_month)
PRIOR = os.path.join(
    HERE, "catalog", "worths.json"
)  # what she is told before she has month ends of her own
SELECTION = os.path.join(HERE, "samurai", "ai.json")  # her selection: among other things her stance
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
}  # her lines name them in German: "5 Äpfel", "an Äpfeln"
# what her slaves light: the buildings of an enemy's economy (ai/brain/army.py, unguarded)
RAIDED = tuple(works.WORKS) + (growth.GRANARY, growth.HOVEL, economy.MARKET)
RECRUITS = {  # her lines name them in German; the numbers are the game's unit types (ai/brain/army.py)
    army.ARAB_ARCHER: "arabische Bogenschützen",
    army.ARAB_SWORDSMAN: "arabische Schwertkämpfer",
    army.SLAVE: "Sklaven",
}
LEVELS = {"tax": "die Steuer", "rations": "die Rationen"}
PURPOSE_TEXT = {  # what a purpose is called in her lines (ai/record/record.py PURPOSES)
    "keep_guard": "Wache am Bergfried",
    "defence": "Abwehr gegen Platz %d (sein Heer auf dem Weg zu ihr oder seine Brandstifter an ihren Gebäuden)",
    "host": "Heer gegen Platz %d",
    "raid": "Feuer an unbewachten Gebäuden von Platz %d",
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
LOG = os.path.join(
    os.path.expanduser("~"), "Documents", "DD-Berichte", "SAI", "SAI_samurai_lauf.txt"
)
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
    place she takes back to its computer player at once, and she takes none."""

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
        stance="conquer",
        retool=False,
        board=None,
    ):
        self.send, self.table, self.read_file, self.say = self.watched(send), table, read_file, say
        self.seat_kept = seat_kept
        # whether she goes for the lords ("conquer") or defends and raids only ("defend"): ai/samurai/ai.json, read
        # by her starter; ai/brain/army.py says what each means
        self.stance = stance
        # whether she sets her fletchers to crossbows (ai/samurai/ai.json, "retool_fletchers"): off until Daniel has
        # seen the command - it is read from the PC's notes and has not been tried on a fletcher or in the base game
        self.retool = retool
        # place of hers -> the buildings its slaves go to light: shared by all her places of a match, so that no two
        # of them send slaves at the same building. A Player of its own has a board of its own
        self.board = {} if board is None else board
        # the file her month ends are written to (her experience for later matches) and what tells this game and
        # its balance from another one in it
        self.experience, self.game_key = experience, game_key
        # what she is told a worker of each chain brings before she has a month end of her own: ware -> gold
        self.told_worth = dict(known or {})
        self.snapshot_ticks = snapshot_ticks
        self.release = release or (lambda: None)
        self.lock = lock or (lambda tick, units, place: None)
        self.names = names or {}
        self.order_ticks = order_ticks
        self.types = {name: table[name]["laufzeit"] for name in PLAN}
        self.types.update(
            {name: table[name]["laufzeit"] for name in COMFORTS + SAFETY + STORES if name in table}
        )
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

    def watched(self, send):
        """`send` with a look at every answer. The bridge stamps an order for units only when it works its queue off,
        a tick or more after it answered the command - so the warning that a command went in without her place as its
        sender can stand in the answer to ANY later command, also another place's (the checker's finding R8 of
        24.12.2026). Whatever she had asked: NotStamped."""

        def sent(commands):
            lines = send(commands)
            if any(hands.UNSTAMPED in line for line in lines):
                raise hands.NotStamped(" ".join(lines))
            return lines

        return sent

    def new_match(self):
        self.unclaim()
        self.slot = self.how = self.hands = self.home = self.trees = self.order = None
        self.reach = hands.MAP_TILES
        self.stopped = self.watching = self.leaving = self.taking = self.sat = self.costs_noted = (
            False
        )
        self.came, self.memory, self.snapped = "fresh", [], None
        self.lists_failed = self.views_to_wait = 0
        self.cost, self.no_place, self.bad, self.told = {}, set(), set(), set()
        # everything a building costs, by its code name; what a piece of each ware sells for; where stone and iron
        # ore lie in her reach - asked of the game once per match (supplied)
        self.price, self.prices, self.deposits = {}, None, None
        # what a piece of each ware costs at the market; the pieces she bought in the month that runs; her wood and
        # her gold when the game took her last purchase (no second one before the eye shows the first)
        self.buying, self.bought, self.bought_at = None, {}, None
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
        # market took no purchase of hers; the gold set aside for her host at her last view with the lists
        self.barren, self.shut, self.chest_seen = {}, {}, 0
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
        # enemy -> the kinds of the largest army he has had in the field in this match (army.watch_chest)
        self.field_most = {}
        # where every unit stood at her view before (how they move), and the armies she has said are coming:
        # (enemy, game month) each
        self.watch, self.sightings = watch.Watch(), set()
        self.quarter_at = (
            None  # the middle of her living quarter, once she knows where her stockpile lies
        )
        self.food_low = None  # the least food in her store at her views of the game month that runs
        self.no_place_said = set()  # the buildings she has said "no free place" of in this match
        self.pit_tiles, self.pit_asked, self.pit_bad = None, {}, set()
        self.full = (
            set()
        )  # the buildings the map had no place for in this game month (a part of no_place)
        # the enemies she does not raise her host against now (-> the fighters at his castle when she stopped),
        # and (enemy, size) of the host she last raised
        self.held, self.raising = {}, None
        self.raised = {}  # enemy -> the size her host stood at when she had raised it against him
        self.hold_said = {}  # ("held" or "released", enemy) -> the game month she last said it in
        self.kept_said = None  # (enemy, game month) of her last line "her host stays at home"
        self.defending = (
            0,
            0,
        )  # at this view: her men sent at enemies at her keep, and at how many of them
        self.raiding = (0, 0)
        # hut of hers -> the tree she ordered it for; trees no place is left at; her stockpiles and her quarries
        # in the list of this view; ware -> the pieces she keeps of it
        self.hut_tree, self.full_trees, self.piles, self.quarries, self.keep = {}, set(), [], [], {}
        self.said_for = {}  # what a line was last said for, by the kind of line (once_for)
        self.castles = {}  # place -> the tile of its keep, asked of the game once per match
        # of this view, from the list of every building: the tile in front of every door, every building's footprint,
        # and where her granaries and her woodcutters' huts stand
        self.doors, self.built, self.stores, self.huts = None, [], [], []
        # what her fighters were last told; what she last said of each thing they do - mode -> (reason, place,
        # building) -; what her council played first of all at her last view; the tick of her last line about her guard
        self.council, self.said_of, self.top, self.guard_said = army.Council(), {}, None, None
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
        # her apple farms (eco.seasoning): the first farm of the group she is planting; what she last found - (week
        # and number of farms, may she plant, does that begin a group) -; and what she last said about it
        self.group_first, self.season, self.season_said = None, None, None
        # what she sold: ware -> her stock when the game took her last lot (no second lot before the eye shows the
        # first one gone), the pieces of food and of every ware sold in the month that runs, and the wares she has
        # said she sells
        self.sold, self.sold_food, self.sales, self.selling = {}, 0, {}, set()
        # the wood her builds of the month that runs took, and of the month before (None: no month behind her)
        self.wood_built, self.wood_before = 0, None
        self.ended = None  # the month that ended with this view (books)
        self.asked = (
            None  # her last recruit order until her next view tells what the game took of it
        )
        # unit type -> recruits the game took that the eye does not show yet / the eye's count at her last view
        self.coming, self.shown = {}, {}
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

    def closing(self):
        """The game has ended: the last line of the record of the match she was in, and the end of its snapshots."""
        if self.last is not None:
            self.note("event", self.last["tick"], name="game_closed")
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
        seen, trouble = self.look(view)
        self.snapshot(seen)
        built = self.play(view, seen)
        if trouble is not None:
            raise trouble  # said like any other trouble of a view - after she has played what needs no list
        return built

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
            units, buildings = self.hands.everything(self.read_file, self.home)
            taken, units = record.tables.table(units, record.tables.UNIT_COLUMNS)
            buildings = record.tables.table(buildings, record.tables.BUILDING_COLUMNS)[1]
        except (hands.NoAnswer, ValueError) as error:
            self.lists_failed += 1
            self.views_to_wait = BACK_OFF**self.lists_failed
            return None, error
        self.lists_failed = 0
        at = tick if taken is None else taken
        return {"tick": at, "units": units, "buildings": buildings, "due": due}, None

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
                self.order, self.bad, self.no_place = None, set(), set()
                self.say(
                    "Die Aufzeichnung dieser Partie kann ich nicht ganz lesen (%s: %s). Ich fange mit dem an, was "
                    "dasteht." % (type(error).__name__, error)
                )
        return True

    def recall(self, lines):
        """What the record tells her of the match as it stands now: the places that did not work, the buildings the map
        had no place for, and an order the eye had not confirmed yet - of the time she held THIS place. A record can tell
        of several places (she was started with one, later with another); what she decided for one says nothing about
        the other."""
        waiting, holding = None, None
        for line in lines:
            if line.get("name") == "place_taken":
                holding = line["place"]
            if line["kind"] not in ("decision", "outcome"):
                continue
            if holding != self.slot:
                continue
            spot = tuple(line["place"]) if line.get("place") else None
            if line["kind"] == "decision":
                if line["answer"] == "queued":
                    waiting = line
                    if line["wanted"] == growth.HUT and spot and line.get("around"):
                        self.hut_tree[spot] = tuple(line["around"])  # the tree she ordered it for
                elif line["answer"] == "refused":
                    self.bad.add(spot)
                elif line["answer"] in ("no_place", "no_answer") and line["wanted"] in self.types:
                    self.no_place.add(line["wanted"])
                    if line["answer"] == "no_place":
                        # asked again the next month, as in the match itself (the third checker's P13: after
                        # a restart or a load "no place" held for the rest of the match)
                        self.full.add(line["wanted"])
            elif (
                line["kind"] == "outcome" and "wanted" in line
            ):  # of a build; a recruit order's names no building
                if waiting and waiting["tick"] == line["order_tick"]:
                    waiting = None
                if line["result"] == "not_built":
                    self.bad.add(spot)
        if waiting and waiting["wanted"] in self.types:
            code = waiting["wanted"]
            count = waiting["because"]["have"].get(code, 0)
            before = {"buildings": {"%d:%d" % (self.slot, self.types[code]): count}}
            self.order = {
                "code": code,
                "place": tuple(waiting["place"]),
                "tick": waiting["tick"],
                "before": before,
            }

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
        tick = view["tick"]
        if self.trees is None:
            self.trees = self.hands.tree_list(self.read_file)
            self.say("%d Bäume auf der Karte gelesen." % len(self.trees))
            self.note("event", tick, name="trees_read", trees=len(self.trees))
        for code in PLAN + tuple(c for c in COMFORTS + SAFETY + STORES if c in self.types):
            if code not in self.price:
                price = self.hands.price(self.types[code])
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
        counted, months = experience(self.experience, self.game_key)
        self.known = {**self.told_worth, **counted}
        told = {works.NAMES[ware]: round(gold, 1) for ware, gold in self.known.items()}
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

    def value(self, ware):
        """The gold a worker of the chain that ends in this ware brings in a month: the mean of her last months
        counted in this match - RECENT of them, because a chain's first workplaces say little about its next one: a
        forest thins, and the farms near her granary are taken first. Before her first month, what her earlier
        matches say; None when she has no number."""
        months = self.sums.get(ware)
        if months:
            recent = months[-RECENT:]
            return sum(recent) / len(recent)
        return self.known.get(ware)

    def decided(self, tick, code, numbers, around, place, answer, chosen=None):
        """Into the record: what her brain asked for and what for, the numbers it looked at, where, and what the game
        answered. `chosen` is (code, ware, why) when the building is the workplace her reckoning named."""
        because, purpose = dict(numbers), None
        if chosen:
            ware, why = chosen[1:]
            purpose = PURPOSE_OF[why]
            because.update(chain=works.NAMES[ware], why=why)
            if self.value(ware) is not None:
                because["worth"] = round(self.value(ware), 1)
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

    def what_for(self, code, chosen):
        """The purpose of a build in her line for Daniel."""
        if not chosen:
            return PURPOSE_TEXT[economy.purpose(code, self.selling)]
        ware, why = chosen[1:]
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
        (located); which of them still stand the eye shows at every view."""
        return {place: tile for place, tile in self.castles.items() if self.keep_types(view, place)}

    def play(self, view, seen=None):
        """One view of the match as her place: the picture of it, then what she builds, the tax and the rations, whom
        she recruits and what her fighters do. `seen` are the lists of this view (look), or None - then she is blind
        for the units and her fighters keep the orders they have."""
        tick = view["tick"]
        if self.stopped:
            return None
        if not self.keep_types(view, self.slot):
            if self.once("SamurAIs Bergfried steht nicht mehr. Sie baut nicht weiter."):
                self.note("event", tick, name="keep_lost", place=self.slot)
            self.unclaim()
            return None
        # the list is looked at for her play only while there is somebody to lead or to wait for
        leading = seen is not None and self.leads(view)
        units = situation.units_seen(seen["units"], self.slot) if leading else None
        # how everybody has moved since her view before: only a view with the list of units tells
        # - by the list's own tick: it is read some ticks after the view (the seventh checker's U16)
        moves = self.watch.look(seen["tick"], units) if units else None
        picture = situation.read(view, units, self.standing(view), self.slot, moves)
        self.sighted(tick, picture)
        picture["stance"] = self.stance
        # the army of each enemy that would have taken most of her men, of all he has had in the field in this
        # match, by kind: what her defence reckons with while she only defends (army.watch_need)
        for place, kinds in picture["field_kinds"].items():
            if army.harder(kinds, self.field_most.get(place)):
                self.field_most[place] = dict(kinds)
        picture["field_most"] = self.field_most
        if self.stance == "defend":
            self.once(
                "Vorgabe für diese Partie: Sie verteidigt und raidet nur. Sie stellt kein Heer auf und zieht gegen "
                "keinen Lord. Gold hält sie nur so viel zurück, wie die Abwehr gegen das stärkste Heer kostet, "
                "das sie bei einem Gegner sieht."
            )
        if units:
            self.lock(tick, units, self.slot)
        self.doors, self.built, self.stores, self.huts, self.farms = None, [], [], [], None
        self.wells, self.own_tiles = [], None
        self.piles, self.quarries, self.slots = [], [], None
        self.fletchers = []
        if seen:
            listed = seen["buildings"]
            self.doors = layout.doors(listed)
            self.built = layout.footprints(listed, self.sizes)
            self.stores = layout.owned(listed, self.slot, self.types[growth.GRANARY])
            self.huts = layout.owned(listed, self.slot, self.types[growth.HUT])
            self.farms = layout.by_age(listed, self.slot, self.types[growth.APPLE_FARM])
            self.piles = layout.owned(listed, self.slot, self.pile_type)
            self.quarries = layout.by_age(listed, self.slot, self.types[works.QUARRY])
            self.own_tiles = layout.tiles_of(listed, self.slot)
            self.slots = layout.parts(listed, self.slot, self.pile_type)
            self.fletchers = layout.marked(listed, self.slot, self.types[works.FLETCHER])
            if layout.burning(listed, self.slot):
                self.burned = True
            if economy.WELL in self.types:
                self.wells = layout.owned(listed, self.slot, self.types[economy.WELL])
            pit = self.table.get(castle.PIT)
            self.pit_tiles = layout.owned(listed, self.slot, pit["laufzeit"]) if pit else None
            if picture["home"] is not None:
                granary = self.types[growth.GRANARY]
                picture["stores"] = {
                    enemy: layout.numbered(listed, enemy, granary, picture["home"])
                    for enemy in picture["enemies"]
                }
                raided = {self.table[code]["laufzeit"] for code in RAIDED if code in self.table}
                theirs = layout.of_places(listed, picture["enemies"], raided)
                picture["raided"] = {number: (owner, tile) for number, owner, tile in theirs}
                picture["unguarded"] = army.unguarded(
                    theirs,
                    picture["home"],
                    picture["hostile"],
                    picture["shooters"],
                )
                mine = layout.tiles_of(listed, self.slot)
                picture["torches"] = army.torches(units or (), picture["enemies"], mine)
                picture["estate"] = mine
        # the buildings her other places' slaves go at are theirs (Daniel 25.12.2026: "[his words, kept local]")
        picture["claimed"] = set().union(
            *(taken for place, taken in self.board.items() if place != self.slot)
        )
        self.books(view, picture)
        self.open_needs, self.mustered = [], 0
        self.muster(view, picture)
        built = self.build(view, picture)
        self.tools(view, picture)
        self.fortify(view, picture, built)
        self.provide(view, picture)
        self.supply(view, picture)
        self.trade(view, picture)
        self.lead(view, picture)
        return built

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
        if self.bought_at is not None and goods.get(works.WOOD, 0) > self.bought_at[0]:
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
            self.full = set()
            self.dry = set()
            # her own ale: a barrel that came beyond the ones she bought was brewed; RECENT months in a row
            # of brewing without one end the try (ale_source) - until 25.12.2026 a brewery that could not
            # run kept her from buying ale for good, and her inns stood dry (the sixth checker's T6)
            if brewed > 0:
                self.ale_seen, self.ale_dry = True, 0
            elif self.own_ale:
                self.ale_dry += 1
            self.wood_built, self.wood_before = 0, self.wood_built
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
                eaten = economy.eaten_a_month(people, picture["rations"])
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
            )
            # only a level she reckoned from a month of her own names its gold
            self.gold_left = None if made is None else gold
            fill = economy.eaten_a_month(picture["population"], self.rations)
            self.food_short = 0 if made is None else max(0, fill - made)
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
            if goods.get(ware, 0) <= before
            and (self.order_ticks is None or tick - since <= self.order_ticks)
        }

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
        staff = {ware: works.staffed(ware, have, workers) for ware in works.CHAINS}
        worth, people, made = {}, {}, {}
        if whole and self.staff is not None and self.prices:
            # the wood a workshop took from her stockpile, at what wood costs her: what she pays at the market in
            # a month in which she bought wood, else what the market would have paid her for it
            wood_price = self.prices.get(works.WOOD, 0)
            if self.bought.get(works.WOOD) and self.buying:
                wood_price = self.buying.get(works.WOOD, wood_price)
            food = self.food_made(picture, ended, workers)
            for ware in works.CHAINS:
                # what she bought came into her store too: it is no harvest
                pieces = max(0, self.made.get(ware, 0) - self.bought.get(ware, 0))
                if ware == works.WOOD:
                    pieces = max(pieces, self.wood_made(picture))
                pieces = max(pieces, food.get(ware, 0))
                if not self.staff[ware] or ware not in self.prices:
                    continue
                if not pieces and not works.complete(ware, workers):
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
                wood = pieces * works.WOOD_TAKEN.get(ware, 0)
                for other in works.ALSO_MADE.get(ware, ()):
                    # the other ware a workshop of this chain makes: her fletchers' crossbows count for their chain
                    more = max(0, self.made.get(other, 0) - self.bought.get(other, 0))
                    income += more * self.prices.get(other, 0)
                    wood += more * works.WOOD_TAKEN.get(other, 0)
                    pieces += more
                gold = works.worth(1, income, crew, wood * wood_price)
                self.sums.setdefault(ware, []).append(gold)
                name = works.NAMES[ware]
                worth[name], people[name], made[name] = round(gold, 1), crew, pieces
        if worth:
            index = tick // economy.MONTH_TICKS
            self.note("month", tick, index=index, made=made, people=people, worth=worth)
            row = {"game": self.game_key, "map": view.get("map"), "tick": tick}
            remember(self.experience, dict(row, worth=worth, people=people, books=BOOKS))
            best = sorted(
                (ware for ware in works.CHAINS if works.NAMES[ware] in worth), key=self.value
            )
            self.say(
                "Takt %d: Monatsabschluss. Ein Arbeiter brachte im letzten Monat: %s."
                % (
                    tick,
                    ", ".join(
                        "%s %d Gold" % (WARES[w][0], round(worth[works.NAMES[w]]))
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
        out = self.wood_built + self.sales.get(works.WOOD, 0)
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
                self.ring_asked = (side, tick)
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

    def pits(self, tick, picture, granary, size, built):
        """A killing pit at each open corner of her granary's ring, one a view and only when no building of hers was
        ordered at this view: they wait for wood she has no better use for at that moment."""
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
        if built or self.order or picture["wood"] < castle.PIT_WOOD:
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
        self.pit_asked[tile] = tick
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
        rules = (
            ("tax", hands.TAX, picture["tax_level"], economy.tax_level(picture, growing), taxed),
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
        goods = picture["goods"]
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
            and any(picture["approaching"].values())
            and need["missing"] * army.PRICE[need["unit_type"]]
            > picture["gold"] - army.GOLD_RESERVE
        ]
        kept_wares, built_with = ({}, 0) if short else (self.keep, self.wood_before)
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
        tick = view["tick"]
        if picture["blind"] or self.stopped:
            return
        have, gold = picture["units"], picture["gold"]
        s = economy.counted(picture, view, self.slot, self.types)
        fire = s["peasants"]
        free = fire - s["open_jobs"]  # peasants at the fire no workplace waits for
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
                self.turned_down = (kind, free, have.get(kind, 0))
                if not self.doubt:
                    known = have.get(kind, 0) + self.coming.get(kind, 0)
                    self.doubt = dict(asked, known=known)
        away = picture["busy_peasants"]
        for kind in sorted(self.coming):
            came = max(0, have.get(kind, 0) - self.shown.get(kind, 0))
            self.coming[kind] = min(max(0, self.coming[kind] - came), away)
            away -= self.coming[kind]
        self.shown = dict(have)
        self.settle(tick, have)
        reckoned = dict(picture, idle_peasants=free, units=dict(have), coming=dict(self.coming))
        for kind, number in self.coming.items():
            reckoned["units"][kind] = have.get(kind, 0) + number
        reckoned["walled"] = tuple(
            self.council.walled
        )  # enemies whose lord her men could not get at
        reckoned["held"] = self.hold(tick, reckoned)
        self.open_needs = army.needs(reckoned)
        host = next((need for need in self.open_needs if need["purpose"] == "host"), None)
        if host and (not self.raising or self.raising[0] != host["against"]):
            self.raising = (
                host["against"],
                host["size"],
            )  # the size she sets out for; hold() looks at it
        wanted = army.recruit(reckoned)
        if wanted is None:
            return
        kind, number, need = wanted
        if self.turned_down == (kind, free, have.get(kind, 0)):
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
        try:
            taken = self.hands.recruit(kind, number)
        except hands.NotStamped:
            self.note("order", tick, answer="not_stamped", **order)
            self.halt(tick, "Der Befehl zum Anwerben")
            return
        self.note("order", tick, answer="queued" if taken else "refused", **order)
        if not taken:
            self.turned_down = (kind, free, have.get(kind, 0))
            self.say(
                "Takt %d: Das Spiel hat den Befehl zum Anwerben (%d %s) nicht angenommen."
                % (tick, number, RECRUITS[kind])
            )
            return
        self.asked = {"type": kind, "number": taken, "tick": tick, "gold": gold, "fire": fire}
        self.mustered = taken
        self.say(
            "Takt %d: wirbt %d %s an. Zweck: %s (es fehlen %d von %d). Gold %d, freie Bauern %d."
            % (tick, taken, RECRUITS[kind], what_for, need["missing"], need["size"], gold, free)
        )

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

    def held_at(self):
        """enemy -> the size she raised her host to, for the enemies she holds against: up to there she fills it
        again (army.needs)."""
        return {place: self.raised.get(place, 0) for place in self.held}

    def hold(self, tick, s):
        """The enemies she does not raise her host against now. She raises it to what stands at his castle. When
        her host stands at that size and more stands at his castle than she raised it to, he answers her man for
        man, and raising on is a race nobody wins: two players of her kind brought each other to 90 swordsmen who
        stood at home, and all their gold with them (team probe 17, 25.12.2026). So she holds - she fills her host up
        to that size again and goes no further -
        until his castle is no stronger than what she raised her host to (his army has left it, or has fallen), or
        until her gold pays, at once and beside her reserve, for the whole host his castle takes now and once more
        for as many as he answered with: then she can out-pay his next answer too. What she has sets off as soon as
        it is enough (army.py, Council).
        The third checker's P3 and P4 (25.12.2026): she held before the host she had begun stood at all - one more
        man at his castle, and she never raised one for the rest of the match, with 50000 gold -, and a hold against
        one enemy stayed for good once another had been her target in between. So what she raised to is kept for
        each enemy, counts only once her host stands at it, and what is no enemy any more is forgotten."""
        enemies = set(s["enemies"])
        self.held = {place: size for place, size in self.held.items() if place in enemies}
        self.raised = {place: size for place, size in self.raised.items() if place in enemies}
        enemy = None if army.defends_only(s) else army.target(s)
        if enemy is None:
            return self.held_at()
        kind = army.ARAB_SWORDSMAN
        have = len(s["army"]["melee"]) + s.get("coming", {}).get(kind, 0)
        if self.raising and self.raising[0] == enemy and have >= self.raising[1]:
            self.raised[enemy] = self.raising[1]  # her host stands at the size she set out for
            self.raising = None
        raised = self.raised.get(enemy)
        if raised is None:
            return self.held_at()
        size = army.strike_size(s, enemy)
        # what he answered with, and the men she is short of against his castle now. With none short there is
        # nothing to hold: in the final probe of the night (team probe 25) she "held" and "raised again" seven
        # times within 500 ticks while she had more men than his castle took
        answer, short = size - raised, size - have
        month = tick // economy.MONTH_TICKS
        if enemy in self.held:
            pays = (short + answer) * army.PRICE[kind] <= s["gold"] - army.GOLD_RESERVE
            if size <= raised or short <= 0 or pays:
                before = self.held.pop(enemy)
                self.note(
                    "event", tick, name="host_released", place=enemy, castle=size, before=before
                )
                if size <= raised:
                    line = (
                        "Takt %d: Gegen die Burg von Platz %d braucht sie nach ihrer Rechnung nur noch %d "
                        "Schwertkämpfer (vorher %d). Sie stellt ihr Heer wieder auf."
                        % (tick, enemy, size, before)
                    )
                elif short <= 0:
                    line = (
                        "Takt %d: Gegen die Burg von Platz %d braucht sie %d Schwertkämpfer, und so viele hat sie "
                        "(%d). Sie hält nicht mehr inne." % (tick, enemy, size, have)
                    )
                else:
                    # she raises anew: the new size counts once her host stands at it - and it is the size she sets
                    # out for now: with the old one left in "raising" she was held again at once after a loss (the
                    # fifth checker's S4)
                    del self.raised[enemy]
                    if self.raising and self.raising[0] == enemy:
                        self.raising = None
                    line = (
                        "Takt %d: Gegen die Burg von Platz %d braucht sie %d Schwertkämpfer. Ihr Gold (%d) zahlt "
                        "jetzt das ganze Heer und noch einmal so viele, wie er nachgezogen hat (%d): Sie rüstet "
                        "wieder auf." % (tick, enemy, size, s["gold"], answer)
                    )
                if (
                    self.hold_said.get(("released", enemy)) != month
                ):  # her window: once a game month
                    self.hold_said[("released", enemy)] = month
                    self.say(line)
        elif size > raised and short > 0:
            self.held[enemy] = size
            self.note("event", tick, name="host_held", place=enemy, castle=size, before=raised)
            if self.hold_said.get(("held", enemy)) != month:
                self.hold_said[("held", enemy)] = month
                self.say(
                    "Takt %d: Gegen die Burg von Platz %d braucht sie nach ihrer Rechnung jetzt %d Schwertkämpfer "
                    "- mehr als die %d, auf die sie ihr Heer aufgestellt hat: Er zieht mit. Sie rüstet nicht "
                    "weiter auf und füllt ihr Heer nur wieder bis dahin auf, bis seine Burg schwächer ist oder "
                    "ihr Gold für das ganze Heer und seinen Nachzug reicht."
                    % (tick, enemy, size, raised)
                )
        return self.held_at()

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
        """Her fighters: what her council decides for this picture (ai/brain/army.py), handed to the game order by
        order. An order goes out once; one that could not be handed over is taken back, so that the next picture
        brings it again. She says how she plays when that changes."""
        if self.stopped:
            return
        tick = view["tick"]
        orders = self.council.decide(picture)
        kept = self.council.kept_home
        if kept and self.kept_said != (kept[0], tick // economy.MONTH_TICKS):
            # once a game month for each enemy: why her host, that could set off, stays
            self.kept_said = (kept[0], tick // economy.MONTH_TICKS)
            self.say(
                "Takt %d: Ihr Heer bleibt zu Hause: Auf sie kommt ein Heer von Platz %d zu (%d Kämpfer), das ihre "
                "Burg ohne ihr Heer nähme. Sie zieht erst los, wenn es fort ist."
                % (tick, kept[0], kept[1])
            )
        at_home = [
            order
            for order in orders
            if order["mode"] == "defend" and order["because"]["reason"] == "threat_at_home"
        ]
        self.defending = (sum(len(order["units"]) for order in at_home), len(at_home))
        # her slaves who go to light a building at this view, and how many buildings: for her line about a raid
        fires = [o for o in self.council.plan_raids()]
        self.raiding = (sum(len(units) for units in fires), len(fires))
        self.board[self.slot] = set(self.council.lit.values())
        # what her fighters no longer do she has no word about any more: the next raid or threat is said again
        self.said_of = {m: at for m, at in self.said_of.items() if m in self.council.playing}
        back_on_guard = self.council.mode == "guard" and self.top != "guard"
        if orders:  # a view without an order tells nothing: before her first fighters there is nothing to say
            self.top = self.council.mode
        for done, order in enumerate(orders):
            self.announce(tick, order, picture, back_on_guard)
            try:
                self.hand_on(tick, order["mode"], order, picture["positions"])
            except hands.NoAnswer:
                for missed in orders[done:]:
                    self.council.forget(missed["units"])
                raise
            if self.stopped:
                return

    def announce(self, tick, order, picture, back_on_guard):
        """Her line for Daniel about an order - once for each thing her fighters do: not again while the next
        orders of that kind have the same reason and lead to the same place. Of her guard at home she speaks
        when guarding is all her fighters do again (`back_on_guard`), once. That a host turns back is said
        every time."""
        mode, because = order["mode"], order["because"]
        if because["reason"] in ("outnumbered", "lord_out_of_reach"):
            pass
        elif mode == "guard":
            if not back_on_guard or self.guard_said == tick:
                return
            self.guard_said = tick
        else:
            # her slaves go at a building each: one line for the raid on a place, not one for every building
            spread = because["reason"] == "unguarded_building"
            about = (because["reason"], because["place"], None if spread else order.get("building"))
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
        if mode == "defend" and because["reason"] == "torch_at_home":
            return (
                "Takt %d: %d Sklaven von Platz %d sind an ihren Gebäuden. %d von %d Nahkämpfern greifen sie an."
                % (tick, len(picture["torches"]), because["place"], sent, melee)
            )
        if mode == "defend" and because["reason"] == "raid_at_home" and order["verb"] == "move":
            return (
                "Takt %d: Ihre %d Schützen verlassen den Bergfried und rücken bis auf Schussweite an die Kämpfer von "
                "Platz %d heran, die an ihren Gebäuden stehen. Vom Bergfried aus reichen sie nicht hin."
                % (tick, sent, because["place"])
            )
        if mode == "defend" and because["reason"] == "raid_at_home":
            return (
                "Takt %d: %d Kämpfer von Platz %d sind an ihren Gebäuden, abseits vom Bergfried. %d von %d "
                "Nahkämpfern greifen sie an - so viele, wie nach ihrer Rechnung gegen sie gewinnen."
                % (tick, because["threats"], because["place"], sent, melee)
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
        if mode == "raid" and because["reason"] == "host_at_the_enemy":
            return (
                "Takt %d: Ihr Heer steht vor der Burg von Platz %d. Ihre %d Sklaven ziehen los und greifen dort den "
                "Kornspeicher an, damit er brennt." % (tick, because["place"], sent)
            )
        if mode == "raid" and self.raiding[0] <= 1:
            return (
                "Takt %d: Einer ihrer Sklaven zieht los und zündet ein Gebäude von Platz %d an. Dort steht kein "
                "Kämpfer, und kein Schütze reicht hin - auch nicht auf dem Weg dorthin."
                % (tick, because["place"])
            )
        if mode == "raid":
            slaves, buildings = self.raiding
            return (
                "Takt %d: %d ihrer Sklaven ziehen los, jeder an ein eigenes Gebäude von Platz %d (%d Ziele). An "
                "keinem steht ein Kämpfer, und kein Schütze reicht hin - auch nicht auf dem Weg dorthin."
                % (tick, slaves, because["place"], buildings)
            )
        if because["reason"] == "outnumbered":
            return (
                "Takt %d: An der Burg von Platz %d stehen jetzt %d Kämpfer und sein Lord, ihr Heer hat %d: Nach "
                "ihrer Rechnung gewinnt es dort nicht. Es kehrt um."
                % (tick, because["place"], because["defence"], sent)
            )
        if because["reason"] == "lord_out_of_reach":
            return (
                "Takt %d: Ihr Heer steht vor dem Lord von Platz %d und kommt nicht an ihn heran. Es kehrt um. Gegen "
                "ihn zieht sie erst wieder, wenn er woanders steht." % (tick, because["place"])
            )
        if mode == "march" and because["reason"] == "lord_not_seen":
            return (
                "Takt %d: Vor der Burg von Platz %d ist kein Lord zu sehen. Ihre %d Nahkämpfer gehen an seinen "
                "Bergfried." % (tick, because["place"], sent)
            )
        if mode == "march" and because["reason"] == "with_the_ally":
            return (
                "Takt %d: Ein Verbündeter steht mit %d Kämpfern vor der Burg von Platz %d. Sie zieht mit %d "
                "Nahkämpfern mit." % (tick, because["allies"], because["place"], sent)
            )
        if mode == "march":
            return (
                "Takt %d: Sie zieht mit %d Nahkämpfern gegen Platz %d. An seiner Burg stehen %d Kämpfer."
                % (tick, sent, because["place"], because["defence"])
            )
        if mode == "clash":
            return (
                "Takt %d: Ihr Heer trifft auf dem Weg zu Platz %d auf Gegner. Alle %d greifen gemeinsam einen an."
                % (tick, because["place"], sent)
            )
        if mode == "assault":
            return "Takt %d: Sie greift mit %d Nahkämpfern den Lord von Platz %d an." % (
                tick,
                sent,
                because["place"],
            )
        enemy = army.target(dict(picture, walled=tuple(self.council.walled)))
        if enemy is None or not melee or army.defends_only(picture):
            return (
                "Takt %d: Ihre Kämpfer stehen Wache am Bergfried (%d Nahkämpfer, %d Schützen)."
                % (
                    tick,
                    melee,
                    shooters,
                )
            )
        return (
            "Takt %d: Wache am Bergfried: %d Schützen. Nahkämpfer: %d, sie sammeln sich dort für das Heer gegen "
            "Platz %d (dafür braucht sie %d)."
            % (tick, shooters, melee, enemy, army.strike_size(picture, enemy))
        )

    def hand_on(self, tick, mode, order, positions):
        """One order of her council to the game, and into the record with what the game answered. An order the game
        takes no tile for is taken back from the council, so that it comes again - but the game is asked again only
        when the first of its units is another one or stands elsewhere: the same question would get the same answer."""
        verb, units = order["verb"], order["units"]
        told = {"verb": verb, "mode": mode, "units": units, "because": order["because"]}
        try:
            if verb == "attack":
                told["target"] = order["target"]
                given = self.hands.attack(units, order["target"])
                told["answer"] = "queued" if given else "refused"
                if given:
                    self.council.queued(order["target"], self.hands.queue)
            elif verb == "burn":
                told["building"] = order["building"]
                self.hands.raze(units, order["building"])
                told["answer"] = "queued"
            else:  # to guard at a tile or to move to one: both are a walk there
                around = order[army.AIM[verb]]
                asked, first = (verb, tuple(around)), (units[0], positions.get(units[0]))
                if self.no_way.get(asked) == first:
                    self.council.forget(units)
                    return
                told["around"] = list(around)
                spot = self.hands.move(units, around)
                told["to"] = None if spot is None else list(spot)
                told["answer"] = "queued" if spot else "no_way"
                if spot is None:
                    self.no_way[asked] = first
                    self.council.forget(units)
                else:
                    self.no_way.pop(asked, None)
        except hands.NotStamped:
            self.note("order", tick, answer="not_stamped", **told)
            self.halt(tick, "Ein Befehl an ihre Einheiten")
            return
        self.note("order", tick, **told)
        if told["answer"] == "no_way":
            self.once(
                "Takt %d: Das Spiel nimmt bei (%d,%d) kein Feld als Ziel an. Die Einheiten bleiben, wo sie sind."
                % ((tick,) + tuple(around))
            )
        elif told["answer"] == "refused":
            self.once(
                "Takt %d: Die Lord-Sperre des Befehlskanals hat den Angriff auf Einheit %d verworfen."
                % (tick, order["target"])
            )

    def orchard(self, tick):
        """(may an apple farm be planted now, does it begin a new group) - the catalog's eco.seasoning, layout.py says
        how. The first farm of her newest group is the one she began it with; when she does not know it (she came
        into a match that was under way), her newest farm. Looked at once a game week and whenever the number of her
        farms has changed; without the list of buildings at this view nothing is held back."""
        if self.farms is None:
            return True, False
        if not self.farms:
            return True, True
        key = (tick // economy.WEEK_TICKS, len(self.farms))
        if self.season and self.season[0] == key:
            return self.season[1:]
        first = self.group_first
        if first is not None and first not in self.farms:
            # she comes here only while no order waits for the eye (build): the first farm of the group stood
            # and is gone. Her newest farm speaks for the group now - else this read as "ordered and not built
            # yet" for good, and no farm was held back any more (the second checker's P12)
            first = self.group_first = None
        first = first or self.farms[-1]
        size = self.table[growth.APPLE_FARM]["b"]
        grown = layout.stage(first, size, self.hands.orchards(self.read_file))
        planting, begins = layout.orchard_open(grown)
        self.season = (key, planting, begins)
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
        return planting, begins

    def site(self, code):
        """The tile the search for a building's place starts from (ai/brain/layout.py says why): a woodcutter's hut at
        the nearest tree that can be felled now and has room for another hut, an apple farm at her granary, the
        granary where apple farms can stand, a quarry and an iron mine at the nearest stone and ore, an ox tether at
        her newest quarry, a field, a mill, a workshop and the armoury at her stockpile (that is where their wares lie),
        a further block of her stockpile towards what is carried into it, a hovel, an inn and the market in her living
        quarter, everything else at her keep."""
        if code == economy.WELL and self.well_at is not None:
            return self.well_at
        if code == growth.HUT:
            self.trees = self.hands.tree_list(self.read_file)
            return self.tree_with_room() or self.home
        if code == growth.APPLE_FARM and self.stores:
            return hands.nearest(self.stores, self.home)
        if code == growth.GRANARY and growth.APPLE_FARM not in self.no_place:
            farm, test = self.table[growth.APPLE_FARM], self.allowed(growth.APPLE_FARM)
            try:
                return self.hands.place(farm, self.home, (), self.reach, test) or self.home
            except hands.NoAnswer:
                return (
                    self.home
                )  # no answer about the farms: the granary is not kept waiting for it
        if code == works.QUARRY and self.deposits["stone"]:
            return hands.nearest(self.deposits["stone"], self.home)
        if code == works.IRON_MINE and self.deposits["iron"]:
            return hands.nearest(self.deposits["iron"], self.home)
        if code == works.OX_TETHER and self.quarries:
            return self.quarries[-1]
        if code in AT_THE_STOCKPILE and self.piles:
            return hands.nearest(self.piles, self.home)
        if code == STOCKPILE:
            return self.pile_site()
        if code in QUARTER:
            return self.living_quarter()
        return self.home

    def living_quarter(self):
        """The tile her hovels, her inns and her market are looked for around (layout.quarter). Found once for a match,
        at her first view with her stockpile in the list: a view without the list must not send a house to her keep."""
        if self.quarter_at is None and self.piles:
            self.quarter_at = layout.quarter(self.home, hands.nearest(self.piles, self.home))
        return self.quarter_at or self.home

    def tree_with_room(self):
        """The tree her next woodcutter's hut goes to, from the trees she last read; None when no tree in her reach has
        room for one (ai/brain/layout.py, grove)."""
        return layout.grove(
            self.trees or [],
            self.home,
            self.stores,
            self.huts,
            self.reach,
            self.hut_tree,
            self.full_trees,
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
            return bool(self.quarries)
        return True

    def choice(self, picture, s, without=(), own=None):
        """(code name, ware, why) of the workplace her reckoning names for a free peasant (ai/brain/works.py), or None.
        A chain is offered when the map has the place its next workplace needs and she can pay what that costs
        beside wood: the gold beyond her reserve and beyond what her open needs for fighters take, and the stone.
        She is hungry while her farms bring less than her people eat (hungry).
        `without`: chains she does not add to now (her apple farms while their trees ripen). `own`: her own wood,
        when `picture` counts in the wood her gold can buy."""
        if self.prices is None:
            return None
        have, goods = s["have"], picture["goods"]
        gold = self.gold_to_spare(picture)
        offers, trying = {}, []
        for ware, stages in works.CHAINS.items():
            if self.value(ware) is None and any(have.get(code) for code in stages):
                trying.append(ware)  # begun, and no number yet
            if ware in without or ware not in self.prices:
                continue
            code = works.stage(ware, have, goods, self.piled)
            price = self.price[code]
            if code in self.no_place or not self.has_site(code):
                continue
            if price["gold"] and not self.comes_back(code, ware):
                continue
            if price["gold"] > max(0, gold) or price["stone"] > picture["stone"]:
                continue
            if price["iron"] or price["pitch"]:
                continue
            # a carrier is asked for only while a workplace it serves has too few: every one of them is wanted
            new = not have.get(code) or "serves" in works.WORKS[code]
            store = works.STORE.get(code)
            if store and not have.get(store):  # the store its ware lies in comes first
                if store in self.no_place:
                    continue
                code, new = store, True
            offers[ware] = {"code": code, "wood": self.price[code]["wood"], "new": new}
        worths = {ware: self.value(ware) for ware in works.CHAINS}
        hungry = self.hungry(picture)
        # one new chain a game month: its first workplace takes a peasant and wood that bring nothing yet
        trial = self.trial_month != picture["tick"] // economy.MONTH_TICKS
        dear = self.dear(picture, worths)
        soon = works.feeds_soon(offers, have)
        return works.choose(
            offers, worths, picture["wood"], hungry, trying, own, dear, trial, soon, self.prices
        )

    def comes_back(self, code, ware):
        """Whether the price of a workplace that costs gold comes back: what its crew brings in DURABLE_MONTHS by
        her books is at least its gold and its wood at what the market takes for wood. True for a chain she has no
        number for - its first workplace is a trial, and what it brings she counts.
        Daniel 25.12.2026, watching her castle: "[his words, kept local]" - 31 poleturners on one place, 140 gold each, for 1 to 3 gold
        a worker and month by her own month ends."""
        value = self.value(ware)
        if value is None:
            return True
        price = self.price[code]
        wood = (self.buying or {}).get(works.WOOD) or self.prices.get(works.WOOD, 0)
        cost = price["gold"] + price["wood"] * wood
        return value * works.WORKS[code]["crew"] * DURABLE_MONTHS >= cost

    def tools(self, view, picture):
        """Her fletchers make crossbows where a crossbow leaves more gold than a bow - its price less the wood it
        takes, at what the market takes for wood (Daniel 25.12.2026: "[his words, kept local]"). One command for each fletcher she has not set yet (hands.produce,
        the click on the crossbow in his panel). What that brings her month ends count: his crossbows are the
        ware of his chain like his bows.
        Only when her selection says so (`retool`): the command is read from the PC's notes and has not been tried
        on a fletcher or in the base game. A command the game refuses ends it for this match."""
        if not self.retool or self.retool_off or self.stopped or not self.prices:
            return
        wood = (self.buying or {}).get(works.WOOD) or self.prices.get(works.WOOD, 0)

        def left(ware):
            return self.prices.get(ware, 0) - works.WOOD_TAKEN[ware] * wood

        if left(works.CROSSBOWS) <= left(works.BOWS):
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
                    "Takt %d: stellt ihre Bogenmacher auf Armbrüste um: Eine Armbrust lässt %d Gold (Preis %d, "
                    "%d Holz zu %g), ein Bogen %d. Zweck: %s."
                    % (
                        tick,
                        left(works.CROSSBOWS),
                        self.prices.get(works.CROSSBOWS, 0),
                        works.WOOD_TAKEN[works.CROSSBOWS],
                        wood,
                        left(works.BOWS),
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

    def comforts(self, picture, s, idle):
        """The building she builds for popularity now, or None (Daniel 24.12.2026, 23:42: "bierwirtschaft und
        religion"; 10.11.2026: "Brauerei, wenn Hopfen im Lager ist, Schenke, wenn Bier im Lager ist").
        An inn: as many as leave most gold by her household reckoning (economy.inns_that_pay: the best rations and
        tax her popularity then carries, less what her innkeepers would bring elsewhere and what their ale costs
        her) - each of them once ale lies in her store. The ale she buys at her market (supply) unless a barrel of
        her own costs her less by her books (ale_source, economy.brews): then a hop farm and, with hops in her
        store, a brewery - one of each, and a further brewery while her hops pile up.
        Until 25.12.2026 an inn was reckoned against the tax alone and only once ale lay in her store, and the ale
        chain was built "for sale" when its barrels at the market's price beat every other chain - never, after
        team probe 31 had put 0.6 gold a worker into her file of experience. In that probe three inns of place 3
        had carried her tax from level 7 to 8, and her books credited nobody with it.
        A chapel she does not build: one chapel on each of her places, standing from tick 2600 and 3300 on, gave
        her popularity nothing at tick 19557 with 112 and 113 people (team probe 22, 25.12.2026: the eye's
        pop_religion read 0 - the game's first step is a quarter of her people blessed), for 250 gold each. How
        many chapels a step takes is not measured; `idle` is kept for the day it is."""
        self.inns_due, self.own_ale = 0, False
        inn = economy.INN
        if self.prices is None or inn not in self.price:
            return None
        have, gold = s["have"], self.gold_to_spare(picture)
        standing = have.get(inn, 0)
        worths = [self.value(ware) for ware in works.CHAINS]
        best = max((worth for worth in worths if worth is not None), default=0)
        barrel, self.own_ale = self.ale_source(picture, best)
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
        self.keep[works.ALE] = standing + more + 1  # the ale her inns need she does not sell
        ale = picture["goods"].get(works.ALE, 0)
        if more and ale >= 1 and inn not in self.no_place and self.price[inn]["gold"] <= gold:
            return inn
        if self.own_ale and (more or standing) and ale < 1:
            stage = works.stage(works.ALE, have, picture["goods"], self.piled)
            source = works.CHAINS[works.ALE][0]
            if stage not in self.no_place and (stage != source or not have.get(source)):
                return stage
        return None

    def ale_source(self, picture, worker):
        """(what a barrel of ale costs her, whether she brews it herself): the market's price to buy one - or, when
        a barrel of her own costs her less by her books (economy.brews), the work that goes into it: what a worker
        of her best chain (`worker`) brings in the time her ale chain takes for a barrel."""
        buy = (self.buying or {}).get(works.ALE)
        sale, value = self.prices.get(works.ALE), self.value(works.ALE)
        full = -(-picture["population"] // economy.INN_COVERS)
        chain = len(works.CHAINS[works.ALE])
        own = economy.brews(value, sale, buy, worker, full * economy.drunk_a_month(), chain)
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
        level = max(picture["rations"], economy.NORMAL)
        if self.food_brought is None:
            lasting = economy.eaten_a_month(picture["population"], level) * economy.HARVEST_MONTHS
            return picture["food"] < lasting
        every = float("inf")
        wanted = economy.household(picture, self.growing, self.food_price(picture), made=every)[0]
        eaten = economy.eaten_a_month(
            picture["population"], max(wanted, level), economy.HELD_FOOD_PERCENT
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
        """How many lots of food she buys now: one when her granary stands empty; and while her farms bring less
        than her people eat at the ration level she has settled on (books: `food_short`), as many as bring her
        stock to what they eat in a game week. None while she has settled on no rations."""
        level = picture["rations"] if self.rations is None else self.rations
        if level <= 0:
            return 0
        if self.food_short > 0:
            weeks = economy.MONTH_TICKS // economy.WEEK_TICKS
            gap = economy.eaten_a_month(picture["population"], level) / weeks - picture["food"]
            if gap > 0:
                return int(-(-gap // economy.LOT))
        return 1 if picture["food"] <= 0 else 0

    def arrived(self, tick, goods):
        """Her purchases that have not shown in her store yet: one that shows now has arrived; one whose time is
        over has not. A lot of ale is five barrels, and an innkeeper fetches one at a time: a lot that does not show
        in her store at any view of that time did not arrive - it leaves her books of the month, and after
        PURCHASE_TRIES of them in a row she leaves ale for this game month. Food her people eat between two of her
        views: of a lot of food that does not show she cannot tell, and it stays in her books."""
        waiting = {}
        for ware, (before, since, pieces) in self.awaited.items():
            if goods.get(ware, 0) > before:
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
        living (Daniel 25.12.2026: "im notfall ... Essen kaufen").
        Ale: while inns of hers stand or pay (comforts) and none lies in her store - also while she tries her own
        ale chain without a number for it (ale_source), until a barrel of her own has come. Daniel 25.12.2026: in the base game players buy ale
        instead of a hop farm and a brewery, "[his words, kept local]". A barrel needs room in her stockpile:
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
        if lots and kind is not None:
            wanted.append((kind, "food", lots, 0))
        if economy.INN in self.types:
            standing = picture["buildings"].get(self.types[economy.INN], 0)
            # she brews, and a barrel of her own has come or her books know what her ale chain brings: then her
            # brewery fills her inns. While she only tries the chain she buys beside it (the sixth checker's T6)
            brewed = self.own_ale and (self.ale_seen or self.value(works.ALE) is not None)
            if (standing or self.inns_due) and goods.get(works.ALE, 0) < 1 and not brewed:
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
            own, sale = self.value(works.ALE), self.prices.get(works.ALE)
            brewed = ""
            if own and sale:
                worths = [self.value(chain) for chain in works.CHAINS]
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
        return bool(self.slots) and (self.no_room or free == 0)

    def pile_site(self):
        """Where the search for another stockpile block starts: a block's side beyond the part of her stockpile that
        lies nearest to what is carried into it from afar - her nearest stone, else her nearest iron ore, else the
        tree her next woodcutter goes to -, so that her stockpile grows towards it (Daniel 06.10.2026: a stockpile
        near the resources is worth more than one at the keep). The game takes a further block only where it
        touches one of hers (shc-lexicon buildings/stockpile.json): the nearest place it offers is the one."""
        if not self.piles:
            return self.home
        far = None
        for kind in ("stone", "iron"):
            if far is None and self.deposits and self.deposits[kind]:
                far = hands.nearest(self.deposits[kind], self.home)
        far = far or self.tree_with_room() or self.home
        part = hands.nearest(self.piles, far)
        side = self.table[STOCKPILE]["b"]

        def towards(a, b):
            return a + side * ((b > a) - (b < a))

        return towards(part[0], far[0]), towards(part[1], far[1])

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
        return layout.uncovered(self.own_tiles, self.wells, layout.WELL_REACH, self.home, self.dry)

    def came_to_nothing(self, tick, code):
        """A well or a stockpile block that did not come about: after WELL_TRIES in a row she leaves it for this game
        month. Both go before other buildings, so that one the game never grants would hold back all the others (the
        seventh checker's U11: 40 orders for a block at 40 views, and nothing else)."""
        name = {economy.WELL: "ein Brunnen", STOCKPILE: "ein weiterer Lagerplatz"}.get(code)
        if name is None:
            return
        self.not_come[code] = self.not_come.get(code, 0) + 1
        if self.not_come[code] >= WELL_TRIES:
            del self.not_come[code]
            self.no_place.add(code)
            self.full.add(code)
            self.say(
                "Takt %d: Zum %d. Mal in Folge ist %s nicht entstanden. Sie fragt im nächsten Monat wieder "
                "danach." % (tick, WELL_TRIES, name)
            )

    def gold_to_spare(self, picture):
        """Her gold beyond her reserve, beyond what her open needs for fighters take, and beyond what the host she
        would raise now costs (army.chest): that gold waits for its day. While she only defends that chest holds the
        price of the same swordsmen an open need for her defence names: the larger of the two counts, not both (the
        seventh checker's U6: 2720 gold set aside for 17 men who cost 1360)."""

        def price(purposes):
            return sum(
                need["missing"] * army.PRICE[need["unit_type"]]
                for need in self.open_needs
                if need["purpose"] in purposes
            )

        others = {need["purpose"] for need in self.open_needs} - {"host", "defence"}
        wanted, defence = price(others), price({"defence"})
        if not picture["blind"]:
            # at a view without the lists the chest of her last view with them holds (the third checker's P17: at
            # such a view the gold for her host was free, and she bought wood with it)
            reckoned = dict(picture, coming=self.coming, held=self.held_at())
            reckoned["walled"] = tuple(self.council.walled)
            self.chest_seen = army.chest(reckoned)
        if army.defends_only(picture):
            kept = max(self.chest_seen, defence)
        else:
            kept = self.chest_seen + defence
        return picture["gold"] - army.GOLD_RESERVE - wanted - kept

    def wish(self, picture, s, tick, own=None):
        """(code name, the choice of her reckoning it comes from or None, whether it begins a group of apple farms):
        the building she builds next with the wood `picture` and `s` name; (None, None, False) when there is none.
        `own`: her own wood, when those two count in the wood her gold can buy.
        A stockpile block comes before everything else when her stockpile has no part free (pile_due): it costs
        nothing and takes no peasant, and without it what her people make has nowhere to lie.
        Her first well comes as soon as she can have one. A further well only when nothing else is wanted, or once
        a building of hers has burned: the sixth checker's T8 (25.12.2026) - three to four wells went out one after
        the other ahead of hovels, farms and workplaces, each with a peasant (Daniel's match of that noon: four to
        five wells on each place from tick 644 on)."""
        work = self.choice(picture, s, own=own)
        comfort = self.comforts(picture, s, work is None)
        pile = STOCKPILE in self.price and STOCKPILE not in self.no_place
        if pile and self.pile_due():
            return STOCKPILE, None, False
        if comfort is not None:
            if economy.next_build(picture, s, self.cost, self.no_place, comfort) == comfort:
                return comfort, None, False
        self.well_at = self.fire_watch(picture, s)
        if self.well_at is not None and (not self.wells or self.burned):
            return economy.WELL, None, False
        code = economy.next_build(picture, s, self.cost, self.no_place, work and work[0])
        begins = False
        if code == growth.APPLE_FARM:
            planting, begins = self.orchard(tick)
            if not planting:
                # the trees of her newest group are not ripe yet: what her reckoning names without her apples
                work = self.choice(picture, s, without=(works.FRUIT,), own=own)
                held_back = self.no_place | {growth.APPLE_FARM}
                code = economy.next_build(picture, s, self.cost, held_back, work and work[0])
        if code is None and self.well_at is not None:
            return economy.WELL, None, False
        chosen = work if work and code is not None and work[0] == code else None
        return code, chosen, begins

    def wood_budget(self, picture):
        """Her wood, and what the gold she can spare buys at her market (gold_to_spare). She plans her next building
        with all of it (Daniel 24.12.2026, 23:42: "kostenrechnen"): wood is what holds her economy back - a
        woodcutter 32 tiles from her stockpile brings one load of 18 pieces in about 4000 ticks, and in team probe
        16 (25.12.2026) 2300 gold lay unused at tick 5000 beside 0 to 9 wood."""
        price = (self.buying or {}).get(works.WOOD)
        spare = self.gold_to_spare(picture)
        if not price or spare <= 0 or not picture["buildings"].get(economy.MARKET_TYPE):
            return picture["wood"]
        if self.shut.get(works.WOOD) == picture["tick"] // economy.MONTH_TICKS:
            # the market took no purchase of hers this game month: she plans with the wood she has (the third
            # checker's P17: 57 tries and no building, though her 4 wood paid for a hut)
            return picture["wood"]
        return picture["wood"] + int(spare // (price * economy.LOT)) * economy.LOT

    def months_left(self, picture):
        """The game months her reckoning looks ahead when gold is to be turned into wood: until her host is due - by
        then the gold has to be back. From then on what that host costs is set aside (gold_to_spare), and the rest
        has to be back within economy.PAYBACK_MONTHS."""
        if army.defends_only(picture):
            return (
                economy.PAYBACK_MONTHS
            )  # no host is due: the gold for her defence is set aside all along
        pace = army.ticks_per_peasant(picture["popularity"]) or 0
        due = army.NO_LORD_ATTACK_BEFORE - army.ATTACK_SIZE * pace
        left = (due - picture["tick"]) / economy.MONTH_TICKS
        return left if left > 0 else economy.PAYBACK_MONTHS

    def stock_up(self, view, picture, code, chosen):
        """Buy the wood the building she wants lacks - every lot of it at once, and nothing again before the eye shows
        the wood in her store. Lot by lot, a view apart, the wood never came together: her poleturners took each lot
        from her stockpile before the next one came (team probe 19, 25.12.2026: wood for a mill bought from tick
        18441 on, no mill by tick 20000)."""
        tick = view["tick"]
        if self.stopped:
            return
        if self.bought_at is not None:
            wood, since, _pieces = self.bought_at
            open_still = self.order_ticks is None or tick - since <= self.order_ticks
            if picture["wood"] <= wood and open_still:
                return  # her last purchase has not shown in her store yet (her gold may have changed meanwhile)
            self.bought_at = None
        short, price = self.cost[code] - picture["wood"], self.buying[works.WOOD]
        lots = -(-short // economy.LOT)
        because = {"short": short, "gold": picture["gold"]}
        because["months_left"] = round(self.months_left(picture), 1)
        order = {"verb": "buy", "ware": works.WOOD, "because": because, "purpose": "wood"}
        bought = 0
        for _lot in range(lots):
            try:
                taken = self.hands.buy(works.WOOD)
            except hands.NotStamped:
                self.note("order", tick, answer="not_stamped", number=bought * economy.LOT, **order)
                self.halt(tick, "Ein Kauf am Markt")
                return
            if not taken:
                break
            bought += 1
        answer = "queued" if bought else "refused"
        self.note("order", tick, answer=answer, number=bought * economy.LOT, **order)
        if not bought:
            self.shut[works.WOOD] = tick // economy.MONTH_TICKS
            self.once(
                "Das Spiel nimmt den Kauf von Holz am Markt nicht an. Sie baut diesen Monat mit dem Holz, das sie "
                "hat, und versucht es im nächsten wieder."
            )
            return
        self.bought_at = (picture["wood"], tick, bought * economy.LOT)
        self.bought[works.WOOD] = self.bought.get(works.WOOD, 0) + bought * economy.LOT
        if self.once_for("buying", code):
            self.say(
                "Takt %d: kauft Holz am Markt (%g Gold das Stück): Für %s fehlen ihr %d Holz, und ihr Gold liegt "
                "sonst nur (%d). Zweck: %s."
                % (
                    tick,
                    price,
                    self.name(code),
                    short,
                    picture["gold"],
                    self.what_for(code, chosen),
                )
            )

    def pays_back(self, code, chosen, picture):
        """How many game months are left until her host is due, when wood bought for this building brings its gold
        back within them; else None. A workplace her reckoning named for its worth: what its workers bring in that
        time against what its wood costs at the market. Everything else she cannot go on without, or wants to know:
        a hovel, the granary, the post, the market, her first hut, food while she is hungry, a woodcutter, and the
        trial of a chain she has no number for (her reckoning begins one only with wood to spare, works.py)."""
        months = self.months_left(picture)
        if months <= 0:
            return None
        if not chosen or chosen[2] != "worth" or code not in works.WORKS:
            # also the armoury her reckoning names before the first workshop of a chain she knows to pay: nobody
            # works in it, and without it the workshop cannot come (team probe 21, 25.12.2026: KeyError here)
            return months
        value = self.value(chosen[1])
        if not value or value <= 0:
            return None
        cost = self.cost[code] * self.buying[works.WOOD]
        return months if cost <= value * works.WORKS[code]["crew"] * months else None

    def once_for(self, what, key):
        """True the first time she comes here with this key since it last changed: for a line that is said once for
        each building she buys wood for."""
        if self.said_for.get(what) == key:
            return False
        self.said_for[what] = key
        return True

    def allowed(self, code):
        """The test a place for this building has to pass: it keeps off the tiles of the wall around her granary; it
        leaves every door free, the building's own too (a
        farm's door lies inside its own field); and a farm keeps off the stone and the iron ore - the game turns the
        free ground around a new farm into scrub, and what lay there is gone (shc-lexicon map_rules.json). None while
        she has no list of the buildings of this view and no deposit to look after - then she takes the place the
        game offers, as before."""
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
        granary = self.stores[0] if self.stores else self.ring_at
        if granary is not None and code != growth.GRANARY:
            ring = (granary, self.table[growth.GRANARY]["b"])
        if self.doors is None and not ore and ring is None:
            return None
        size, doors, built = self.table[code]["b"], self.doors, self.built

        def fits(place):
            if ring and castle.reserved(place, size, *ring):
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

    def build(self, view, picture):
        """The next building, if her brain names one and no order waits for the eye; the code name of what she has
        ordered, else None."""
        tick = view["tick"]
        if self.order:
            o = self.order
            if hands.confirmed(o["before"], view, self.slot, self.types[o["code"]]):
                self.say(
                    "Takt %d: %s steht (bestätigt, Befehl war bei Takt %d)."
                    % (tick, self.name(o["code"]), o["tick"])
                )
                self.came_of(tick, o, "confirmed")
                self.not_come.pop(o["code"], None)
                self.order = None
            elif self.order_ticks is not None and tick - o["tick"] > self.order_ticks:
                self.say(
                    "Takt %d: %s bei (%d,%d) ist nicht entstanden. Nächster Platz."
                    % ((tick, self.name(o["code"])) + o["place"])
                )
                self.came_of(tick, o, "not_built")
                self.came_to_nothing(tick, o["code"])
                self.wood_built = max(0, self.wood_built - self.cost[o["code"]])
                self.bad.add(o["place"])
                self.hut_tree.pop(o["place"], None)
                if o["place"] == self.group_first:
                    self.group_first = None
                self.order = None
            else:
                return None
        s = economy.counted(picture, view, self.slot, self.types)
        # a need for fighters that is open comes before a new workplace: the peasants she has just asked the post
        # for are not free (the second checker's P1, team probe 14)
        s["peasants"] = max(0, s["peasants"] - self.mustered)
        # she builds what she would build with all the wood her spare gold can buy at her market; while the wood
        # itself is short she buys it, every lot at once (stock_up)
        budget = self.wood_budget(picture)
        own = picture["wood"]
        code, chosen, begins = self.wish(
            dict(picture, wood=budget), dict(s, wood=budget), tick, own
        )
        if code is not None and self.cost[code] > picture["wood"]:
            if self.pays_back(code, chosen, picture) is not None:
                self.stock_up(view, picture, code, chosen)
                return None
            # not worth buying for: what her own wood allows
            code, chosen, begins = self.wish(picture, s, tick)
        if code is None:
            return None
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
            place = self.hands.place(self.table[code], around, self.bad, reach, self.allowed(code))
        except hands.NoAnswer as error:
            if not error.wide:
                raise
            self.no_place.add(code)
            self.say(
                "Takt %d: Die weite Platzsuche für %s blieb ohne Antwort. Sie lässt %s in diesem Gefecht aus."
                % (tick, self.name(code), self.name(code))
            )
            self.decided(tick, code, s, around, None, "no_answer", chosen)
            return None
        if place is None and at_tree:
            self.full_trees.add(
                around
            )  # no place is left at this tree: her next hut goes to another one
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
                self.say(
                    "Takt %d: Das Spiel bietet im Umkreis von %d Feldern keinen freien Platz für %s. Sie fragt "
                    "jeden Monat wieder danach." % (tick, self.reach, self.name(code))
                )
            self.decided(tick, code, s, around, None, "no_place", chosen)
            return None
        # the order is noted before it is sent: if the channel fails after the game took the command, no second one goes out
        self.order = {"code": code, "place": place, "tick": tick, "before": view}
        try:
            taken = self.hands.build(self.table[code], place)
        except hands.NotStamped:
            self.decided(tick, code, s, around, place, "not_stamped", chosen)
            self.halt(tick, "Der Bauauftrag für %s" % self.name(code))
            return None
        if not taken:
            self.say(
                "Takt %d: Das Spiel hat den Bauauftrag für %s bei (%d,%d) nicht angenommen. Nächster Platz."
                % ((tick, self.name(code)) + place)
            )
            self.decided(tick, code, s, around, place, "refused", chosen)
            self.came_to_nothing(tick, code)
            self.bad.add(place)
            self.order = None
            return None
        self.decided(tick, code, s, around, place, "queued", chosen)
        self.wood_built += self.cost[code]
        if chosen and chosen[2] == "trial":
            self.trial_month = tick // economy.MONTH_TICKS
        source = works.WORKS.get(code, {}).get("from")
        if source is not None:
            # the pile this workshop takes from has one more taker: whether it still grows, her next month end tells
            self.fed.add(source)
            self.piled.discard(source)
        if at_tree:
            self.hut_tree[place] = around
        if begins:
            self.group_first = place
        self.say(
            "Takt %d: baut %s bei (%d,%d). Zweck: %s. Holz %d, Bauern am Feuer %d, unbesetzte Arbeitsplätze %d, "
            "Bevölkerung %d von %d."
            % (
                tick,
                self.name(code),
                place[0],
                place[1],
                self.what_for(code, chosen),
                s["wood"],
                s["peasants"],
                s["open_jobs"],
                s["population"],
                s["housing"],
            )
        )
        return code


class Seats:
    """Every place her program plays in the match that runs (Daniel 24.12.2026: he and SamurAI against a team that
    "hat auch eine samurai"): one Player for each place that shows SamurAI - each deciding for itself, with a record of
    its own - or one Player for the place Daniel named with --slot. Where no place shows SamurAI and none was named,
    one Player looks for her place as before (the match's record, else she says that she finds none).
    `also` are places she plays as well, whoever sits there (--also: the human's place in a probe match).
    `make(place, how, say)` builds a Player; `say` prints a line for Daniel."""

    def __init__(self, make, say, slot=None, also=()):
        self.make, self.say, self.slot, self.also = make, say, slot, tuple(also)
        # place -> Player; None: the one that looks for her place. One stands ready from the start: for the place Daniel
        # named, else the one that looks for her place - until a match shows where SamurAI sits
        self.players = {}
        # place -> the enemy buildings its slaves go at: one list for all of her places, so that no two of them go at
        # the same one (Daniel 25.12.2026: "[his words, kept local]")
        self.board = {}
        self.seat(slot, "told")
        self.named = None  # the match for which she has said which places she plays
        self.trouble = {}  # place -> the trouble last said for it, so that the same line does not come at every view

    def seat(self, place, how):
        """A Player for a place, with the list all her places share."""
        self.players[place] = self.make(place, how, self.voice(place))
        self.players[place].board = self.board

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
        for place in wanted:
            try:
                self.players[place].step(view)
                self.trouble.pop(place, None)
            except Exception as error:  # one place's trouble must not stop the others; said once, not at every view
                text = "%s: %s" % (type(error).__name__, error)
                if self.trouble.get(place) != text:
                    self.trouble[place] = text
                    self.voice(place)(
                        "Takt %s: Das ging nicht (%s). SamurAI versucht es mit den nächsten Ansichten wieder."
                        % (view.get("tick"), text)
                    )
        # a command without her stamp may have been any place's (the bridge stamps an order for units a tick or more
        # after it took it): when one place has stopped for that, they all stop
        if any(player.stopped for player in self.players.values()):
            for player in self.players.values():
                player.halt(view.get("tick", 0), "Ein Befehl eines ihrer Plätze")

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


GENERIC_READ = 0x80000000  # source: WinNT.h GENERIC_READ
SHARE_ALL = (
    0x1 | 0x2 | 0x4
)  # source: WinNT.h FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE
OPEN_EXISTING = 3  # source: fileapi.h OPEN_EXISTING
_kernel = []  # kernel32 with CreateFileW declared, made at the first use


def kernel():
    if not _kernel:
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.CreateFileW.restype = wintypes.HANDLE
        k32.CreateFileW.argtypes = [
            wintypes.LPCWSTR,
            wintypes.DWORD,
            wintypes.DWORD,
            ctypes.c_void_p,
            wintypes.DWORD,
            wintypes.DWORD,
            wintypes.HANDLE,
        ]
        k32.CloseHandle.argtypes = [wintypes.HANDLE]
        _kernel.append(k32)
    return _kernel[0]


def open_shared(path):
    """Open a file for reading without locking it against its writer.

    Python's own open() does not let another program remove or rename the file while it is open. The eye swaps its file
    in by exactly that (remove the old one, rename the side file), so a reader that held eye.json at that moment made the
    swap fail: the side file stayed, and in a menu - where the eye is not called again - that view was lost. Measured on
    the laptop on 23.12.2026: in the game at 19:29:36 with this starter attached, and outside the game with the real
    eye.lua (DD-Berichte/SAI/belege/2026-12-23_shc-befehle/auge_tausch_mit_leser.txt). Opened with FILE_SHARE_DELETE, the
    file can be swapped while this handle is open; the handle then still reads the view from before the swap."""
    if sys.platform != "win32":
        return io.open(path, "rb")
    import msvcrt

    k32 = kernel()
    handle = k32.CreateFileW(path, GENERIC_READ, SHARE_ALL, None, OPEN_EXISTING, 0, None)
    if handle in (None, ctypes.c_void_p(-1).value):  # WinBase.h INVALID_HANDLE_VALUE
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        return io.open(msvcrt.open_osfhandle(handle, os.O_RDONLY), "rb")
    except Exception:
        k32.CloseHandle(handle)
        raise


def read_eye(path):
    """(view, written): the eye's view and the moment its file was written - the file's own time stamp in nanoseconds,
    taken from the very handle the view is read from. (None, None) while the eye is just swapping the file in."""
    try:
        with open_shared(path) as file:
            written = os.fstat(file.fileno()).st_mtime_ns
            view = json.loads(file.read().decode("utf-8"))
    except (OSError, ValueError):
        return None, None
    # the eye writes an empty table as a list (Lua knows one kind of table): on 24.12.2026 a view of tick 23 with four
    # castles and no unit counted yet stopped her for that view ("'list' object has no attribute 'get'")
    for table in ("units", "buildings"):
        if isinstance(view, dict) and not isinstance(view.get(table), dict):
            view[table] = {}
    return view, written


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


def say(text):
    line = "%s  %s" % (datetime.datetime.now().strftime("%d.%m.%Y %H:%M:%S"), text)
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


def experience(path, game):
    """({ware: the gold a worker of its chain brought in a month - the mean of every month end she has written
    down for this game}, how many month ends), from the file of her month ends. Nothing without the file."""
    try:
        lines = io.open(path, encoding="utf-8").read().splitlines()
    except (OSError, TypeError):
        return {}, 0
    wares = {name: ware for ware, name in works.NAMES.items()}
    sums, months = {}, 0
    for line in lines:
        try:
            row = json.loads(line)
        except ValueError:
            continue  # a line a closed program left half written
        if row.get("game") != game or row.get("books") != BOOKS:
            continue  # another game - or other books: a month end from before her stockpile grew (BOOKS)
        months += 1
        for name, gold in row.get("worth", {}).items():
            if name in wares:
                total, counted = sums.get(wares[name], (0, 0))
                sums[wares[name]] = (total + gold, counted + 1)
    return {ware: total / counted for ware, (total, counted) in sums.items()}, months


def remember(path, row):
    """One month end into the file of her month ends. Without a file (a Player in a test) nothing; a file that
    cannot be written costs her the experience of this month, not the match."""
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


def chosen_stance(path):
    """Her stance from her selection file (ai/samurai/ai.json, "stance"): "defend" or "conquer". A file that cannot
    be read or names neither: "conquer", as she played before the file had the word."""
    try:
        stance = json.load(io.open(path, encoding="utf-8")).get("stance")
    except (OSError, ValueError, AttributeError):
        return "conquer"
    return stance if stance in army.STANCES else "conquer"


def retools(path):
    """Whether her selection file switches the crossbows on ("retool_fletchers": true). Off for a file that cannot
    be read or does not say so."""
    try:
        return json.load(io.open(path, encoding="utf-8")).get("retool_fletchers") is True
    except (OSError, ValueError, AttributeError):
        return False


def told(path, game):
    """{ware: the gold a worker of its chain brings in a month} as measured for this game before (ai/catalog/
    worths.json: every entry names the probe matches it was counted in). Nothing for a game that has no entry."""
    try:
        entries = json.load(io.open(path, encoding="utf-8"))["measured"]
    except (OSError, ValueError, KeyError):
        return {}
    wares = {name: ware for ware, name in works.NAMES.items()}
    for entry in entries:
        if entry.get("game") == game:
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
    also = [int(argv[at + 1]) for at, word in enumerate(argv) if word == "--also"]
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
        shc.start_process()  # the one start of the game: empties the bridge's command file, starts the exe
    names = building_names(say)

    def read_file(name):
        return io.open(os.path.join(bridge, "abzug", name), encoding="utf-8").read()

    os.makedirs(os.path.join(bridge, "abzug"), exist_ok=True)
    table, game, head = building_table(), game_description(base), commit()
    stance = chosen_stance(SELECTION)
    if stance == "defend":
        say("Vorgabe aus ai/samurai/ai.json: Sie verteidigt und raidet nur (stance: defend).")
    game_key = "%s:%s" % (game.get("instance"), game.get("exe_bytes"))

    def send(commands):
        """Through the command channel - but nothing into a game that has ended (ended() says why)."""
        if ended(k32, running["process"]):
            raise hands.NoAnswer("the game has ended")
        with (
            io.open(COMMAND_LOG, "a", encoding="utf-8") as lines,
            contextlib.redirect_stdout(lines),
        ):
            return shc.senden(commands)

    def lord_lock(tick, units, place):
        """Daniel's lord rules of 11.10.2026 sit in the command channel (selfaware.execution.lordschutz: no attack
        order on an enemy lord before its tick, her own lord never in one). The lock acts only on lords it knows; the
        older controller told it every round, and so does she."""
        from selfaware.execution import lordschutz

        known = {u["nr"]: {"typ": u["type"], "besitzer": u["owner"]} for u in units}
        lordschutz.aktualisieren(tick, known, place)

    def make(place, how, speak):
        """A Player for one place of the match, with the record of that place."""
        return Player(
            send,
            table,
            read_file,
            speak,
            names,
            getattr(limits, "BUILD_ORDER_TICKS", None),
            place,
            journal=record.Journal(MATCHES, game, utc_now, new_id, speak, head, seat=place),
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
            stance=stance,
            retool=retools(SELECTION),
        )

    player = Seats(make, say, slot, also)
    # as a partner: a look with shc beside her (pruefe, zustand) must not lock her out of the command channel
    atexit.register(shc.share_channel().freigeben)
    stale, written = read_eye(eye_file)
    # what lies in the file when she starts is not new: it can be the last view of an earlier game run. Everything the
    # eye writes from now on is new (mark) - also a view with the same tick, map and screen as this one. That holds for
    # a place Daniel named too: on 24.12.2026 she took such a view for the running match when started with --slot, and
    # sent her take-over into a game that was just starting (SAI_2026-12-24_probe_uebernahme-neu.txt, step 11).
    seen = mark(stale, written) if stale else None
    change = k32.FindFirstChangeNotificationW(base, True, check.FILE_NOTIFY)
    if change in (None, check.BAD_HANDLE):
        say("Ich kann den Spielordner nicht beobachten (Fehler %d)." % ctypes.get_last_error())
        return 1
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
            shc.empty_command_file()  # her last command must not run in the next game
            player.closing()
            release_seats(held, bridge)
            say("Das Spiel ist beendet. SamurAI hört auf.")
            return 0
        if not k32.FindNextChangeNotification(change):
            say(
                "Ich kann den Spielordner nicht mehr beobachten (Fehler %d)."
                % ctypes.get_last_error()
            )
            return 1
        view, written = read_eye(eye_file)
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
