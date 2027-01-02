"""SamurAI's match record: one file per match, English only.

Daniel 24.12.2026: "Sie sollte immer mitschreiben dafür haben wir ja die statstikenseite erstellt" and "Das mitschreiben
soll ausschließlich englisch sein". Plan: Documents/DD-Berichte/SAI/SAI_2026-12-24_plan-mitschreiben-uebernehmen.html,
piece 1 (#369) and piece 2 (#370).

A record is a gzip file of JSON lines in data/research/matches. Every line is a gzip member of its own, appended and
closed at once: a game or a starter that dies leaves the lines before it readable (the older Lageprotokoll does the same).
The text is plain ASCII; what the game itself names (a map) is kept, escaped.

A line has a "kind":
  header    the game, its balance, the map, the mark of the match, the places that hold a keep - the first line
  event     something that happened (EVENTS)
  decision  the building her brain asked for, the numbers it looked at, where, and what the game answered (ANSWERS)
  outcome   whether the eye showed the building of an order, or how many recruits of one the game took (RESULTS)
  order     what she told her units or her castle beyond building (VERBS): recruits, the tax, the rations, and where
            her fighters go or whom they attack - with the way she plays just then (MODES), the numbers the order rests
            on, and what the game answered (ORDER_ANSWERS)
  snapshot  every unit and every building of the map at one tick, as two tables with English column names
            (ai/record/tables.py). It is marked "all_knowing": it holds what no player sees - the other castles'
            stores, every unit's target (Daniel 04.11.2026: she may use only what a human can see).

Snapshots do not stand in the record itself but in files of their own next to it (snapshot_path): she takes one at
every tick she sees (Daniel 24.12.2026: "jeden takt, später wenn man merkt dass es keinen mehrgewinn bietet auch
weniger"), so they are by far the most of what is written, and the record stays small enough to be read whole whenever
she comes into a match. Whoever learns from records for her play reads the records and never opens those files.

One match and one of her places, one record - through saves and loads (Daniel 24.12.2026: "es soll übernehmen können egal welches spiel geladne
wird und dir richtigen befehle lesen können"). A match is known by its "seed": the game's random start value, which the
lobby's start button sets from the clock and a saved game keeps (ai/eye/eye.lua SEED; measured 24.12.2026 in two matches
and four saves: the second the match was started, the same after every load). It is a mark for finding the record, no
knowledge about the match. Where her program plays several places of one match (Daniel 24.12.2026: a team that "hat auch
eine samurai"), each place has a record of its own; the header names the place as "seat".

A record has PARTS. The first begins with the header; every time she comes back into the match an event "resumed" begins
the next (its field "segment" is the part's number). A match that is loaded goes on from an earlier point, so the parts
form a tree and not a row: the part she is in now grew out of one earlier part, at the tick she came back at. Which one
the game does not tell her - it never says which save was loaded. She reckons it when she comes back (coming_back,
grew_out_of) and writes it into the "resumed" line as "parent"; whoever reads the record follows what she wrote. It is
a reckoning and can be wrong: without a sign of a load she takes the match to have gone on from the part she was last
in, and a part tells of its way only as far as its last line (a starter that is closed writes no last line).
coming_back() gives the lines that led to the match as she finds it, snapshots() the lists of the match as its last
part left it - what other ways of the match wrote is left out.
The snapshots of each part lie in a file of their own (…snapshots-<part>.jsonl.gz): a file is written by one starter
from its beginning to its end and never added to later, so a starter that dies harms nothing that follows.

Nothing gets into a record by accident: every kind of line has its list of fields (FIELDS), every field name inside
stands in WORDS, every word she can put into "name", "answer", "result" and "how" in its own list, "wanted" is a name of
the game's own code, and text may stand only in the fields of TEXTS. A line with anything else is refused, so no word
of the bridge's German answers and no field invented in passing ends up in a record.
"""

import gzip
import importlib.util
import io
import json
import os
import re
import sys
import zlib


def _beside(name):
    """A module that lies next to this file. This file is loaded by its path, not as part of a package."""
    mod_name = "samurai_" + name
    if mod_name in sys.modules:
        return sys.modules[mod_name]
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), name + ".py")
    spec = importlib.util.spec_from_file_location(mod_name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = module
    spec.loader.exec_module(module)
    return module


tables = _beside("tables")

FORMAT = 1  # source: own count SAI 24.12.2026 - the first shape of a record; a reader looks at this number first
ID_LETTERS = 8  # source: own choice SAI 24.12.2026 - letters of the match id in the file name; the whole id is in the header
EXE = "Stronghold Crusader.exe"  # the program that runs in every instance (tools/windows/start_check.py, EXE)
ENDING = ".jsonl.gz"  # of a record's file name
# source: measured 27.12.2026 on 120 full lists of team probe 40 (belege/2026-12-26_raubzug/packen_dauer.txt): level 9 takes 3.1 ms
# a list and 285 KB, level 6 takes 0.8 ms and 317 KB
LEVEL = 6
SNAPSHOTS = ".snapshots-%d.jsonl.gz"  # of a file with snapshots: the record's name with this ending and the part's number

KINDS = ("header", "event", "decision", "outcome", "order", "month", "snapshot", "mind")
EVENTS = (
    "place_taking",  # she writes the human entry of a computer place
    "place_taken",  # the eye shows the place as hers
    "place_unknown",  # she cannot tell which place is hers: she only watches
    "place_refused",  # the place she was to take is neither a human's nor a computer player's: she writes nothing
    "place_given_back",  # she does not play in this game: the place the eye had made hers has its computer player again
    "seat_not_kept",  # her order for the eye could not be written: she takes no computer player's place
    "no_keep",  # her place has no keep: she does not build
    "keep_found",  # where her keep stands and how far she looks for building places
    "eye_mismatch",  # the eye shows a keep where the game's own list names none: she does not play in this game
    "trees_read",  # how many trees the map has
    "costs_read",  # what her buildings cost, as the game says it
    "prices_read",  # what a piece of each ware sells for at the market, as the game says it
    "deposits_read",  # how many tiles of stone and of iron ore lie in her reach
    "experience_read",  # what a worker of each chain brought in her earlier matches: "worth", from "months" month ends
    "ground_divided",  # where her stockpile, her granary and her living quarter go; "worth" and "before": the gold a month
    # her stockpile brings there and where the game put it
    "ground_unknown",  # the game did not answer for the free ground: her stockpile stays where it is
    "stockpile_torn_down",  # the one at "stockpile" was torn down, with wares worth "lost" gold in it
    "stockpile_stays",  # it was to move and stays where it is
    "workshops_laid",  # the "blocks" of her workshops around her stockpile, the "armoury"'s place, how many "places" beside it
    "workshops_unknown",  # the game did not answer for the ground around her stockpile: she asks again next month
    "huts_torn_down",  # the "huts" of hers that stood on the "place" her next workshop goes to
    "huts_given_up",  # the "huts" of hers she tore down because their men bring more elsewhere
    "ditch_begun",  # the moat around her granary, the corner tile of which "place" is, is marked: "moat" tiles of it are to dig
    "ditch_closed",  # it is dug all around
    "ways_unknown",  # the game did not give its map of ways: until she asks again nobody sets off on a raid or a strike
    "raid_sent",  # the slaves "units" set off together "against" a place. "goals": the houses they are to light, [number,
    # building type, slaves, chance that one of them lights it] each; as she reckons it that costs him "gold", and
    # "lost" of them fall; they are at the first house after "ticks". "gather": the tile where they wait for each other, None
    # when their way leads under fire at once
    "raids",  # what her raids have come to since the match began: "sent" slaves set off, "lost" fell; "lit": the houses
    # they lit, "spread": those their fire took, [building type, number] each, together "worth" so much gold; she had
    # reckoned with "gold" and with "fall" slaves lost, and believes the next plan as much as "believed" (0 to 1)
    "strike_sent",  # the assassins "units" set off together "against" a place, to the tile "gather" before his castle. "aim": what
    # for (AIMS), which brings "gold" after "ticks" as she reckons it; his lord falls with the "chance" (0 to 1), and "fall" of
    # them with him. "choices": what else there was to go at, that first - [place, 1 for his lord and 0 for his houses, men,
    # gold, ticks with the time she waits for more of them] each
    "sappers_sent",  # the slaves "units" set off with them, to open the castle of the place "against": "gather" is where they
    # wait for them, "lane" are the tiles of his moat they are to fill in, at the water for "ticks", and "fall" of them do
    "sappers_begin",  # they go in, all at once: "lane", "ticks" and "fall" as they are reckoned then
    "sappers_open",  # the lane is through: "units" are left
    "sappers_shut",  # it is not to be had: too few of the slaves are left, or nobody is there any more to go in behind them
    "storm_begins",  # the assassins "units" go at the lord of the place "against", all at once: "gold", "chance", "fall" and
    # "ticks" as above; "health": what the lord has left as far as she can tell
    "storm_turns",  # "units" of them take another way to him from where they are, and gather for it first: he has built a wall across
    # theirs, or has seen the first of them; the numbers are reckoned anew
    "storm_breaks_off",  # they leave him: to go on costs more than it brings
    "storm_wins",  # he has fallen: "units" are left. "luck": so many times the losses she had reckoned did it cost, None when
    # they had not come to him
    "storm_fails",  # all of them have fallen
    "strike_wave",  # the assassins "units" go in "against" a place all at once: "goals" are the houses, [number, type, how
    # many men], which are "worth" so much gold; "gold" is what she expects of it, less what her losses cost
    "strike_hunt",  # the assassins "units" go together at some soldiers of a place who stand away from the others: "goals" are
    # these, [number, type]; "worth" is the gold they have cost him, "gold" what she reckons with after her losses, "fall" how
    # many of hers that costs, "ticks" how long it takes
    "strike_thinks",  # what she weighed for the assassins "units" before the castle of the place "against", gold for 100 ticks each: all
    # of them at his lord "now", or "later" with those who are still coming ("comes": [ticks, men] each); a "wave" at his houses, a
    # "hunt" of his soldiers, or "elsewhere". Of the storm now: the "chance", the "fall" and the "ticks", None when there is
    # no way in, and as many "men" would go in, with those of her other places. "does": what she did then (DOES)
    "strikes",  # what her strikes have come to since the match began: "sent" assassins set off, "lost" fell; "razed": the
    # houses they felled, [building type, number] each, together "worth" so much gold; "killed": [workers, soldiers] who fell beside
    # them. "book": what counts of that for the next man, for each enemy [place, gold they took, gold they lost, ticks they were there]
    "riders",  # what her mounted archers have come to: "killed" [workers, soldiers], "lost" of them, and the "book" as for her strikes
    "halted",  # these "units" were in the middle of something when she had another order for them: she stopped them first, and it took so
    # many "ticks" until they stood (ai/hands/hands.py, Hands.halt)
    "pressed",  # her quick hand (ai/hands/hands.py, Press): since her last look these "units" were held up on their way and heard
    # their order again, "times" times in all
    "slow_look",  # a look took her "seconds": she put so many "questions" to the game and "waited" so many seconds for it.
    # "parts": the seconds of each part of it (ai/run.py, Player.part). "fighters": beside it, the seconds she looked at
    # her fighters meanwhile - the game runs on while she is at work on a castle
    "ring_begun",  # the ring around her castle (ai/brain/mason.py): she orders the first of it. "gate": its tile, the direction it
    # leads out, 1 when it has a bridge; "line" tiles of wall and "moat" tiles to dig. "worth": what it saves her, "gold": what of
    # that is left when it is paid, by her reckoning; "small": 1 for the ring around her keep alone
    "peasant_for",  # what the next peasant is for from now on: "aim", none when it is work, and, for each use, the gold for a tick ("weighs", strike.py)
    "ring_waits",  # she has a plan for a ring and does not begin it: "worth": the gold it would save her if it stood at once, "men":
    # how many could dig it, "small": as above
    "ring_closed",  # nobody gets in any more: it holds an army up for "ticks", and "climbs" is 1 while assassins still get over it
    "ring_open",  # somebody gets in again
    "ring_impossible",  # there is no room for one, or no way for her people out of it
    "keep_lost",  # her keep is gone: she builds no more
    "stopped",  # a build went into the game without her place as its sender: she sends nothing more
    "no_record",  # she came into a match that was under way and has no record of it
    "resumed",  # she came back into the match of this record: what follows is the match as she found it then
    "match_left",  # the game left the match screen (menu, load, end)
    "game_closed",  # the game ended while she was in this match
    "frozen_prior_mismatch",  # pinned frozen_prior fingerprint did not match live rules or policy: refused
)
ANSWERS = (
    "queued",  # the game took the build into its command queue
    "refused",  # the game did not take it
    "not_stamped",  # it went in without her place as its sender
    "no_place",  # the game offers no free place within her reach
    "no_answer",  # the place search stayed without an answer, twice in a row
    "tree_full",  # no place is left at the tree she wanted the hut at: the next one goes to another tree
)
RESULTS = (
    "confirmed",  # the eye shows the building
    "not_built",  # it did not show it in time
    "recruited",  # the game took "number" recruits of an order: her gold, or the peasants gone from the fire, show it
    "not_recruited",  # it took none
    "not_arrived",  # a lot of the ware "ware" she bought did not show in her store in time
)
VERBS = (
    "recruit",  # "number" units of "unit_type"
    "tax",  # the tax level "level"
    "rations",  # the ration level "level"
    "sell",  # "number" pieces of the ware "ware" at her market
    "buy",  # "number" pieces of the ware "ware" at her market
    "guard",  # "units" walk to the tile "to" and stay there
    "move",  # "units" walk to the tile "to", on their way to something; "runs": they are kept there and stay men who run
    "attack",  # "units" attack the unit "target"
    "attack_ground",  # "units" attack the ground or terrain wall at the tile "to"
    "attack_building",  # "units" attack the building "building" with correlated UID check
    "burn",  # "units" attack the building "building": her slaves light it
    "raze",  # "units" attack the building "building": her assassins tear it down
    "dig",  # "units" dig the moat marked at the tile "to"
    "fill",  # "units" fill in the moat of an enemy from the tile "to" on
    "wall",  # a drag of "number" tiles of wall from the tile "around" to the tile "to"
    "lay",  # "number" parts of the ring around her castle at once: walls, the gate, the bridge
    "mark",  # "number" strokes of the brush that marks where a moat is to be dug
    "retool",  # the workshop "building" makes the ware "ware" from now on
    "weave_march",  # "units" weave along "waypoints" from "rally_start_step" to dodge bolts
    "recruit_euro",  # "number" European barracks recruits of "unit_type"
    "reload_siege",  # reload boulder ammo on siege engine or tribe "target" ("by_tribe")
    "send_goods",  # allied tribute of "amount" units of "ware" to seat "to"
    "open_gate",  # hold an own gatehouse "building" open for outgoing strike units
)
ORDER_ANSWERS = (
    "queued",  # the game took it into its command queue
    "refused",  # the game did not take it, or the command channel's lord lock took it out
    "no_way",  # the game takes no tile near "around" as a destination: nothing was sent
    "no_answer",  # the bridge timed out before answering the order
    "not_stamped",  # it went in without her place as its sender
)
MODES = (
    "guard",
    "defend",
    "help",
    "raid",
    "strike",
    "dig",
)  # how her council plays: ai/brain/army.py MODES
# what her assassins go at (ai/brain/aims.py), and the slaves who go with them: the moat that shuts his castle
AIMS = ("lord", "houses", "moat")
PURPOSES = (  # what a recruit, a building or an order for her castle is for (Daniel 24.12.2026: nothing without one)
    "defence",  # recruits: melee units, as many fighters as her strongest enemy "against" has
    "lord_guard",  # recruits: swordsmen beside her lord, so that the assassins the place "against" can have are too few
    "escort",  # recruits: archers who go along with her assassins and shoot his down (ai/brain/escort.py)
    "harry",  # recruits: mounted archers who shoot the workers of the place "against" and ride off (ai/brain/riders.py)
    "raid",  # recruits: slaves who go in squads and light the houses of the place "against" (ai/brain/raid.py)
    "strike",  # recruits: assassins who go together at the lord or the houses of the place "against" (ai/brain/strike.py), and
    # slaves who open his castle for them (ai/brain/sappers.py)
    "moat",  # recruits: slaves who dig the moat of her ring (ai/brain/mason.py)
    "wood",  # a building: wood is what she builds with (ai/brain/economy.py PURPOSE)
    "food_store",
    "food",
    "room",
    "recruiting",
    "selling",
    "income",  # a workplace whose ware she already sells: it is built for the gold
    "gold",  # the tax, and a sale at her market: gold for the fighters she needs
    "popularity",  # the rations: popularity that carries the tax
    "trial",  # a workplace of a chain she has no number for yet: she builds it once and counts
    "weapon_store",  # an armoury: the weapons her workshops make lie there until she sells them
    "reserve",  # the tax, a sale: gold kept for her next need while none is open
    "castle",  # a wall or a killing pit: it keeps what she has (ai/brain/castle.py)
    "fire_watch",  # a well: its fire watch puts her burning buildings out (ai/run.py, fire_watch)
    "goods_store",  # a stockpile block: room for her wares, each part holds one kind (ai/run.py, pile_due)
    "siege",  # siege engine reload and counter-fortification orders
    "tribute",  # allied resource delivery
)
REASONS = (  # why an order to her fighters was given: ai/brain/army.py REASONS, where each is explained
    "guard_home",
    "guards_lord",
    "lord_fights",
    "lord_returns",
    "gather_for_strike",
    "watches_farms",
    "covers_strike",
    "harries",
    "rings_home",
    "sets_out",
    "raid_gathers",
    "raid_covers",
    "raid_pays",
    "digs_moat",
    "clears_moat",
    "threat_at_home",
    "raid_at_home",
    "unseen_at_home",
    "ally_threatened",
    "threat_at_ally",
    "campaign_assault",
    "campaign_harass",
    "strike_gathers",
    "strike_guards",
    "strike_hunts",
    "strike_waits",
    "strike_covers",
    "strike_house",
    "strike_lord",
    "strike_leaves",
    "strike_holds",
    "strike_sappers",
    "strike_fills",
)
WHYS = (
    "worth",
    "trial",
    "food",
    "wood",
)  # why her reckoning named a workplace: ai/brain/works.py, choose
CHAINS = (
    "wood",
    "fruit",
    "bread",
    "ale",
    "stone",
    "iron",
    "bows",
    "spears",
    "crossbows",
    "cheese",
    "meat",
    "pitch",
    "pikes",
    "maces",
    "swords",
    "leather",
    "iron_armor",
)  # the wares her chains of workplaces end in: ai/brain/works.py, ALL_CHAINS and ALL_NAMES
DOES = (  # what her men do after she has weighed it (strike_thinks): ai/brain/strike.py, Thought
    "wait",
    "storm",
    "wave",
    "hunt",
    "covered",
    "leave",
)
HOWS = (
    "told",  # Daniel named the place when he started her
    "record",  # the record of the match names it
    "shown",  # the game shows SamurAI on the place
)
WORDS = frozenset(
    """times kind format language match time_utc written_by commit game instance folder exe_bytes extensions name
    version lords map seed seat tick places place team ai_type population housing home reach trees costs wanted because wood peasants
    open_jobs have around answer order_tick result how human_entry current_ai segment parent all_knowing units
    buildings columns rows verb mode to target unit_type number level reason melee ranged threats gold
    idle_peasants coming popularity change shown food food_change growing ware stock kept purpose missing
    size against building allies defence index made people worth prices months stone iron chain why hops
    wheat bread fruit ale flour bows spears crossbows cheese meat pitch pikes maces swords leather iron_armor months_left short before
    stockpile granary quarter fields lost goals ticks sent lit spread fall believed gather razed blocks armoury
    huts seconds questions waited fighters parts lists books ground recruits workshops defences market
    aim choices chance luck health gate line moat climbs lane runs now later wave hunt elsewhere comes men does small
    weighs work houses lord killed book
    active_strategy active_ace switched_ace portfolio_action economy military castle team action tax_mode
    fear_target supply_mode retool_crossbows relocate_stockpile payback_approved wood_reserve_met
    food_reserve_met primary_role squad_fronts commit_attack defence_chest_met raid_peasants_ready
    lord_order phase_advance_wanted enclose_allowed tribute_gold joint_target
    waypoints rally_start_step by_tribe amount match_uid frozen_runtime
    front role worker_hunt
    expected_balance_fingerprint prior_balance_fingerprint expected_policy_fingerprint
    prior_policy_fingerprint rules_name""".split()
)
TEXTS = frozenset(
    """kind language match match_uid time_utc written_by commit instance folder name version map wanted answer result
    how columns verb mode reason purpose chain why aim does front role
    active_strategy active_ace portfolio_action action tax_mode supply_mode primary_role lord_order
    expected_balance_fingerprint prior_balance_fingerprint expected_policy_fingerprint
    prior_policy_fingerprint rules_name""".split()
)  # the only fields that may hold text; every other field holds numbers, lists or further fields
FIELDS = {  # what a line of each kind may carry beside its kind
    "header": "format language match match_uid frozen_runtime time_utc written_by commit game map seed seat tick places".split(),
    "event": "tick name place how human_entry current_ai home reach trees costs segment parent prices stone iron months worth before stockpile granary quarter fields lost units against goals ticks gold sent lit spread fall believed gather razed blocks armoury huts places seconds questions waited fighters parts aim chance choices luck health gate line moat climbs times lane now later wave hunt elsewhere comes men does small weighs killed book expected_balance_fingerprint prior_balance_fingerprint expected_policy_fingerprint prior_policy_fingerprint rules_name".split(),
    "decision": "tick wanted purpose because around place answer".split(),
    "outcome": "tick order_tick wanted place unit_type number ware result".split(),
    "order": "tick verb mode purpose units around to target building unit_type number level ware because answer aim runs waypoints rally_start_step by_tribe amount".split(),
    "month": "tick index made people worth".split(),
    "snapshot": "tick all_knowing units buildings".split(),
    "mind": "tick active_strategy active_ace switched_ace portfolio_action economy military castle team".split(),
}
CODE_NAME = re.compile(r"^[A-Z][A-Z0-9_]*$")  # a name of the game's own code, like BT_GRANARY
HER_EXTENSION = "Selfaware-AI"
EXTENSION = re.compile(r"-\s*extension:\s*(\S+)\s*\n\s*version:\s*(\S+)")
LISTED = (
    ("event", "name", EVENTS),
    ("decision", "answer", ANSWERS),
    ("outcome", "result", RESULTS),
    ("order", "verb", VERBS),
    ("order", "answer", ORDER_ANSWERS),
)


def _fields(value, name=None):
    """(field name, value) of everything inside a line, however deep; what stands in a list goes by the list's name."""
    if isinstance(value, dict):
        for inner_name, inner in value.items():
            yield inner_name, inner
            yield from _fields(inner, inner_name)
    elif isinstance(value, (list, tuple)):
        for inner in value:
            if not isinstance(inner, (dict, list, tuple)):
                yield name, inner
            yield from _fields(inner, name)


def check(line):
    """Raise ValueError when a line holds a kind, a field name or a word that is not listed, or text in a field that
    holds none."""
    kind = line.get("kind")
    if kind not in KINDS:
        raise ValueError("a record has no lines of the kind %r" % (kind,))
    strange = sorted(set(line) - {"kind"} - set(FIELDS[kind]))
    if strange:
        raise ValueError(
            "a record's %s carries no field %s (ai/record/record.py, FIELDS)" % (kind, strange)
        )
    if "wanted" in line and not (
        isinstance(line["wanted"], str) and CODE_NAME.match(line["wanted"])
    ):
        raise ValueError(
            "%r is no name of the game's own code for what she wanted" % (line["wanted"],)
        )
    for name, value in _fields(line):
        if not isinstance(name, str) or not (name in WORDS or CODE_NAME.match(name)):
            raise ValueError("%r is no field of a record (ai/record/record.py, WORDS)" % (name,))
        if isinstance(value, str) and name not in TEXTS:
            raise ValueError("the field %r of a record holds no text (%r)" % (name, value))
    for of_kind, field, allowed in LISTED:
        if kind == of_kind and line.get(field) not in allowed:
            raise ValueError("%r is no %s of a record's %s" % (line.get(field), field, kind))
    if "how" in line and line["how"] not in HOWS:
        raise ValueError("%r is no way she comes to a place (HOWS)" % (line["how"],))
    if "match_uid" in line and line["match_uid"] is not None:
        if not isinstance(line["match_uid"], str) or not line["match_uid"].strip():
            raise ValueError("%r is no match_uid of a record" % (line["match_uid"],))
    if "frozen_runtime" in line and line["frozen_runtime"] is not None:
        if not isinstance(line["frozen_runtime"], bool):
            raise ValueError("%r is no boolean for frozen_runtime" % (line["frozen_runtime"],))
    if "does" in line and line["does"] not in DOES:
        raise ValueError("%r is nothing her men do before his castle (DOES)" % (line["does"],))
    if "mode" in line and line["mode"] not in MODES:
        raise ValueError("%r is no way her council plays (MODES)" % (line["mode"],))
    # nothing without a purpose (Daniel 24.12.2026: "die einheiten haben ja eine intention ... Genauso auch alle
    # bfehle und alle ausgaben"): what she decides to build names it, and so does every order - an order to her
    # fighters by its reason
    reasoned = "reason" in (line.get("because") or {})
    if (kind == "decision" or (kind == "order" and not reasoned)) and "purpose" not in line:
        raise ValueError("a record's %s without a purpose is not written down" % kind)
    if "aim" in line and line["aim"] not in AIMS:
        raise ValueError("%r is nothing her assassins go at (AIMS)" % (line["aim"],))
    if "purpose" in line and line["purpose"] not in PURPOSES:
        raise ValueError("%r is no purpose of hers (PURPOSES)" % (line["purpose"],))
    for name, value in _fields(line):
        if name == "why" and value not in WHYS:
            raise ValueError("%r is no way her reckoning names a workplace (WHYS)" % (value,))
        if name == "chain" and value not in CHAINS:
            raise ValueError("%r is no chain of workplaces (CHAINS)" % (value,))
        if name == "reason" and value not in REASONS:
            raise ValueError("%r is no reason for an order to her fighters (REASONS)" % (value,))
    if kind == "snapshot":
        if line.get("all_knowing") is not True:
            raise ValueError(
                "a snapshot holds what no player sees and has to be marked all_knowing"
            )
        for part, names in (("units", tables.UNIT_NAMES), ("buildings", tables.BUILDING_NAMES)):
            table = line.get(part)
            if not isinstance(table, dict) or set(table) != {"columns", "rows"}:
                raise ValueError("a snapshot has no table of %s with columns and rows" % part)
            unknown = [name for name in table["columns"] if name not in names]
            if unknown:
                raise ValueError(
                    "%r is no column of a snapshot's %s (ai/record/tables.py)" % (unknown, part)
                )


class Record:
    """One match's file. line() appends one line; it raises ValueError on a name that is not listed and OSError on a
    file it cannot write."""

    def __init__(self, path):
        self.path = path

    def line(self, kind, **fields):
        line = dict(kind=kind, **fields)
        check(line)
        text = json.dumps(line, ensure_ascii=True, separators=(",", ":"))
        packed = gzip.compress((text + "\n").encode("ascii"))
        try:
            file = io.open(self.path, "ab")
        except FileNotFoundError:
            # its folder is made when it is missing, not looked for at every line
            if parent := os.path.dirname(self.path):
                os.makedirs(parent, exist_ok=True)
            file = io.open(self.path, "ab")
        with file:
            file.write(packed)


def snapshot_path(path, part=1):
    """Where the snapshots of one part of the match lie whose record is at `path`."""
    stem = path[: -len(ENDING)] if path.endswith(ENDING) else path
    return stem + SNAPSHOTS % part


def snapshot_files(path):
    """[(part, file)] of the snapshot files that exist for the record at `path`, in the order of the parts."""
    stem = path[: -len(ENDING)] if path.endswith(ENDING) else path
    found = []
    try:
        names = os.listdir(os.path.dirname(path) or ".")
    except OSError:
        return found
    shape = re.compile(
        re.escape(os.path.basename(stem)) + re.escape(SNAPSHOTS).replace("%d", r"(\d+)") + "$"
    )
    for name in names:
        fits = shape.match(name)
        if fits:
            found.append((int(fits.group(1)), os.path.join(os.path.dirname(path), name)))
    return sorted(found)


class Stream:
    """The snapshots of one part of a match, in a file next to the record.

    One snapshot is nearly the one a tick before. Written as ONE gzip stream they pack against each other; a gzip
    member of its own per line, as the record has them, cannot do that. After every line the stream is flushed so far
    that a reader gets the line (zlib's sync flush). A starter that dies leaves a stream without its end mark: each()
    takes such a file and gives every line that was written. Nothing may be written behind such a stream - a reader
    would never get to it (measured by the checker on 24.12.2026: of 800 lists 399 came back). So the file must not
    be there yet when this stream begins it; the next part gets the next file."""

    def __init__(self, path):
        self.path, self.file, self.begun = path, None, False

    def line(self, **fields):
        line = dict(kind="snapshot", **fields)
        check(line)
        if self.file is None:
            if parent := os.path.dirname(self.path):
                os.makedirs(parent, exist_ok=True)
            # "x": a file that is there was begun by someone else. After her own end mark she may go on behind it.
            self.file = gzip.open(self.path, "ab" if self.begun else "xb", LEVEL)
            self.begun = True
        text = json.dumps(line, ensure_ascii=True, separators=(",", ":"))
        self.file.write((text + "\n").encode("ascii"))
        self.file.flush()

    def close(self):
        """End the stream with its end mark. Safe to call twice."""
        file, self.file = self.file, None
        if file is not None:
            file.close()


def each(path):
    """The lines of a record or of a file of snapshots, one after the other, without holding the file in memory. A last
    line that was cut off (the writer died in it) is left out, and so is a file that cannot be read."""
    try:
        with gzip.open(path, "rt", encoding="ascii") as file:
            for text in file:
                yield json.loads(text)
    except (OSError, EOFError, zlib.error, ValueError):
        return


def read(path, most=None):
    """The lines of a record, in order - all of them, or the first `most`."""
    lines = []
    for line in each(path):
        lines.append(line)
        if most is not None and len(lines) >= most:
            break
    return lines


def header(path):
    """The header of a record, without reading the rest of the file; None when its first line is none."""
    first = read(path, most=1)
    if first and isinstance(first[0], dict) and first[0].get("kind") == "header":
        return first[0]
    return None


def new_path(folder, instance, now, ident):
    """Where a new record goes: match_<UTC time>_<instance>_<first letters of its id>.jsonl.gz."""
    name = re.sub(r"[^a-z0-9-]", "-", str(instance).lower())
    stamp = now.strftime("%Y%m%dT%H%M%SZ")
    return os.path.join(folder, "match_%s_%s_%s%s" % (stamp, name, ident[:ID_LETTERS], ENDING))


def extensions(config):
    """[{"name", "version"}] of the extensions a game loads, in loading order, from the text of its ucp-config.yml.
    The file lists them twice: under config-sparse as chosen, under config-full with every default filled in. The full
    list is taken; a file without that part gives the first list it has."""
    full = config.split("\nconfig-full:", 1)
    order = (full[1] if len(full) > 1 else config).split("load-order:", 1)
    if len(order) < 2:
        return []
    return [{"name": name, "version": version} for name, version in EXTENSION.findall(order[1])]


LORDS = "rat snake pig wolf saladin caliph sultan richard frederick phillip wazir emir nizar sheriff marshal abbot".split()
# source: shc-lexicon ai_lords.json, the computer players 1 to 16; so the files of their castles and the settings name them


def lords(folder, config, size):
    """[{"current_ai": number of a computer player, "version": mark}] - a player keeps his mark as long as his castles and his logic stay the same. In it: the castles
    of the game, what the settings put in his place and the files that lie there, the extensions that bring players of their own, and the
    size of the game's program, which holds the logic he was made with. [] for a folder without castles."""
    if not os.path.isdir(os.path.join(folder, "aiv")):
        return []

    def files(root, name=""):
        for path, folders, found in os.walk(root):
            folders.sort()
            for one in sorted(found):
                if one.lower().startswith(name) and one.lower().endswith((".aiv", ".aic", ".json")):
                    with open(os.path.join(path, one), "rb") as handle:
                        yield one.lower().encode() + handle.read()

    chosen = config.split("\nconfig-full:", 1)[-1]
    brings = [
        "%s-%s" % (one["name"], one["version"])
        for one in extensions(config)
        if one["name"] != HER_EXTENSION
        and os.path.isdir(
            os.path.join(
                folder, "ucp", "plugins", "%s-%s" % (one["name"], one["version"]), "resources", "ai"
            )
        )
    ]
    marks = []
    for number, name in enumerate(LORDS, 1):
        mark = zlib.crc32(repr((size, brings)).encode())
        for text in files(os.path.join(folder, "aiv"), name):
            mark = zlib.crc32(text, mark)
        block = re.search(r"\n( +)%s:\n((?:\1 .*\n)+)" % name, chosen)
        for root in sorted(set(re.findall(r"root: *(\S+)", block.group(2)))) if block else ():
            for text in files(os.path.join(folder, root)):
                mark = zlib.crc32(text, mark)
        marks.append({"current_ai": number, "version": "%08x" % mark})
    return marks


def describe_game(folder, instance):
    """What tells one game and one balance from another, for a record's header: the instance as the list of instances
    names it, the game's folder, the size of the program that runs, and the extensions it loads. The list's own note on
    an instance's mod is left out: it is German free text ("keine (nur villagestudio)"), and the extensions say it."""
    try:
        size = os.path.getsize(os.path.join(folder, EXE))
    except OSError:
        size = None
    try:
        with io.open(
            os.path.join(folder, "ucp-config.yml"), encoding="utf-8", errors="replace"
        ) as f:
            config = f.read()
    except OSError:
        config = ""
    return {
        "instance": instance,
        "folder": folder,
        "exe_bytes": size,
        "extensions": extensions(config),
        "lords": lords(folder, config, size),
    }


FRESH = 50  # source: own choice SAI 30.12.2026, a game day - nobody saves a match on its first day: what begins there is a new match


def led_to(part, tick):
    """True when this part can have led to the match as it stood at `tick`: it began before that tick. A part that
    began at this very tick and went on came out of the same save and tells nothing of how the match got there (seen
    in the probe match of 24.12.2026: one save loaded twice). One that began AND ended at this tick was left at the
    tick it was come back into: the match may simply have stood, and what it wrote is kept."""
    return part["start"] < tick or part["start"] == part["end"] == tick


def grew_out_of(earlier, tick, loaded=False):
    """The part, among these earlier ones, that a part beginning at `tick` is taken to grow out of; None when nothing
    she wrote leads there. The game does not tell which save was loaded, so this is a reckoning:
    - without a sign of a load: the part she was last in, when it can have led here (led_to) - the match went on from
      it, with her or without her, or stands at a tick that part had passed;
    - else - a load is known (`loaded`), or the match stands before that part began: the latest part that can have led
      here and told of this tick, else the latest that can have led here."""
    if not loaded and earlier and led_to(earlier[-1], tick):
        return earlier[-1]
    leading = [old for old in earlier if led_to(old, tick)]
    reaching = [old for old in leading if tick <= old["end"]]
    return (reaching or leading or [None])[-1]


def parts(lines):
    """The parts of a record, in the order they were written: [{"number", "start", "end", "lines", "parent"}].
    "start" is the tick the part began at, "end" the latest tick its own lines tell of, "parent" the number of the part
    it grew out of (None for the first, and for a part nothing earlier leads to) - as she wrote it down when she came
    back into the match. A "resumed" without that field (the records of 24.12.2026) is reckoned from the ticks."""
    found = []
    for line in lines:
        if line.get("name") == "resumed" or not found:
            number = line.get("segment") if line.get("name") == "resumed" else 1
            start = line.get("tick", 0)
            found.append(
                {"number": number or len(found) + 1, "start": start, "end": start, "lines": []}
            )
        part = found[-1]
        part["lines"].append(line)
        part["end"] = max(part["end"], line.get("tick", part["end"]))
    for index, part in enumerate(found):
        first = part["lines"][0]
        if first.get("name") == "resumed" and "parent" in first:
            part["parent"] = first["parent"]
        else:
            parent = grew_out_of(found[:index], part["start"])
            part["parent"] = parent["number"] if parent else None
    return found


def way(found, part, up_to=None):
    """[(part, tick up to which it counts)] from the first part on the way to `part`, which itself counts up to `up_to`
    (None: all of it). Each part before counts up to the tick the next one grew out of it."""
    by_number = {one["number"]: one for one in found}
    way = []
    while part is not None and all(part is not taken for taken, _ in way):
        way.append((part, up_to))
        up_to = part["start"]
        part = by_number.get(part["parent"])
    return way[::-1]


def standing(lines):
    """The way to the match as the record's last part left it: [(part, tick up to which that part counts)] from the
    first part of that way to the last part, for which the tick is None (all of it counts)."""
    found = parts(lines)
    return way(found, found[-1]) if found else []


def coming_back(lines, tick, loaded=False, seen_to=None):
    """She comes back into the match of these lines at `tick`; `loaded` when she has seen that it was loaded, `seen_to`
    the latest tick this starter has seen of the match (the part she was last in then went that far, whatever its last
    line says). Gives (parent, memory, went_back): the number of the part the one that begins now grows out of
    (grew_out_of; None when nothing she wrote leads here), the lines that tell how the match came to stand here - of
    each part on the way only what it wrote up to the tick the next one grew out of it; what other ways of the match
    wrote did not happen in the match that stands - and True when the match stood further once on that way, or she was
    last in another way of it: it was loaded."""
    found = parts(lines)
    if found and seen_to is not None:
        found[-1]["end"] = max(found[-1]["end"], seen_to)
    parent = grew_out_of(found, tick, loaded)
    memory = []
    for part, up_to in way(found, parent, tick):
        memory += [line for line in part["lines"] if line.get("tick", 0) <= up_to]
    went_back = bool(found) and (parent is not found[-1] or parent["end"] > tick)
    return (parent["number"] if parent else None), memory, went_back


def snapshots(path, lines):
    """The snapshots of the match as it stands now, in order, one after the other (they are not held in memory):
    `lines` are the lines of the record at `path`."""
    files = dict(snapshot_files(path))
    for part, up_to in standing(lines):
        if part["number"] not in files:
            continue
        for snapshot in each(files[part["number"]]):
            if up_to is None or snapshot["tick"] <= up_to:
                yield snapshot


def her_place(lines):
    """The place these lines name as hers: the last one the eye showed as taken, or None."""
    places = [line["place"] for line in lines if line.get("name") == "place_taken"]
    return places[-1] if places else None


def stopped(lines):
    """True when she stopped sending in this match, on whichever way of it: a build had gone into the game without her
    place as its sender. That holds for the match ("Sie sendet in diesem Gefecht nichts mehr"), also after a load to a
    tick before it - which way a load leads back to cannot always be told, and the safe side is to stay stopped."""
    return any(line.get("name") == "stopped" for line in lines)


class Journal:
    """What the starter holds: the record of the match she is in.

    When she comes into a match she first looks for its record (find) and goes on in it (resume), or begins one (enter).
    A record that cannot be written is said once and given up for that match: she plays on, and the match is missing
    from the statistics (her line and this behaviour: Daniel's yes to the plan of 24.12.2026). A name that is not listed
    is a mistake in her own code and is not caught here."""

    def __init__(
        self,
        folder,
        game,
        now,
        new_id,
        say,
        commit=None,
        seat=None,
        match_uid=None,
        frozen_runtime=None,
    ):
        self.folder, self.game, self.now, self.new_id = folder, game, now, new_id
        self.say, self.commit, self.seat = say, commit, seat
        self.match_uid = match_uid
        self.frozen_runtime = frozen_runtime
        self.record = self.stream = None
        self.written = set()  # the records she has written into since she was started

    @staticmethod
    def _frozen_runtime_matches(head, uid, frz):
        """Enforce `frozen_runtime` isolation between frozen and non-frozen match records.

        - `frz is None`: caller did not specify `frozen_runtime` -> no constraint.
        - `uid is not None`: exact boolean match required (`True` matches only `True`, `False`
          matches only `False`; missing/`None` matches neither).
        - `uid is None`: `frz=True` still requires `head.get("frozen_runtime") is True`; `frz=False`
          refuses `head.get("frozen_runtime") is True` while permitting legacy pre-UID records.
        """
        if frz is None:
            return True
        if not isinstance(frz, bool):
            raise ValueError("%r is no boolean for frozen_runtime" % (frz,))
        head_frz = head.get("frozen_runtime") if head else None
        if uid is not None:
            return isinstance(head_frz, bool) and head_frz is frz
        if frz is True:
            return head_frz is True
        return head_frz is not True

    def find(self, seed, map_name=None, match_uid=None, frozen_runtime=None):
        """(path, lines) of the newest record of this game for the match with this mark, or None. A record that names
        another map is not this match's, whatever its mark (a match started without the lobby's start button keeps the
        mark of the game run); a map that is not named on one side - it is empty after a load in a fresh game run -
        decides nothing. A journal that keeps the record of one place (seat) takes no record of another place: one
        whose header names another seat, or - records from before 24.12.2026 name none - in which she held another.
        When `match_uid` is provided (on the Journal or call), ONLY a record whose header carries the exact same
        `match_uid` is returned (never a record with a different or missing `match_uid`). When `frozen_runtime` is
        also specified, a `frozen_runtime=True` caller NEVER matches a `frozen_runtime=False`/missing record (and
        vice versa) even when `match_uid` is identical."""
        if seed is None:
            return None
        uid = self.match_uid if match_uid is None else match_uid
        frz = self.frozen_runtime if frozen_runtime is None else frozen_runtime
        if frz is not None and not isinstance(frz, bool):
            raise ValueError("%r is no boolean for frozen_runtime" % (frz,))
        try:
            names = sorted(os.listdir(self.folder), reverse=True)
        except OSError:
            return None
        for name in names:
            if not name.endswith(ENDING) or ".snapshots-" in name:
                continue
            path = os.path.join(self.folder, name)
            head = header(path)
            if not head or head.get("seed") != seed:
                continue
            if (head.get("game") or {}).get("instance") != self.game["instance"]:
                continue
            if map_name and head.get("map") and head["map"] != map_name:
                continue
            if uid is not None:
                if head.get("match_uid") != uid:
                    continue
            elif head.get("match_uid") is not None:
                continue
            if not self._frozen_runtime_matches(head, uid, frz):
                continue
            lines = read(path)
            if self.seat is not None:
                theirs = head.get("seat") if head.get("seat") is not None else her_place(lines)
                if theirs not in (None, self.seat):
                    continue
            return path, lines
        return None

    def enter(self, view, places, match_uid=None, frozen_runtime=None):
        """A new record for the match this view belongs to, with its header."""
        ident = self.new_id()
        now = self.now()
        uid = self.match_uid if match_uid is None else match_uid
        if uid is None and isinstance(view, dict):
            uid = view.get("match_uid")
        frz = self.frozen_runtime if frozen_runtime is None else frozen_runtime
        if frz is None and isinstance(view, dict):
            frz = view.get("frozen_runtime")
        self.open(
            new_path(self.folder, self.game["instance"], now, ident),
            1,
            match_uid=uid,
            frozen_runtime=frz,
        )
        header_fields = dict(
            format=FORMAT,
            language="en",
            match=ident,
            time_utc=now.strftime("%Y-%m-%dT%H:%M:%SZ"),
            written_by="ai/run.py",
            commit=self.commit,
            game=self.game,
            map=view.get("map"),
            seed=view.get("seed"),
            seat=self.seat,
            tick=view["tick"],
            places=places,
        )
        if uid is not None:
            header_fields["match_uid"] = uid
        if frz is not None:
            header_fields["frozen_runtime"] = frz
        self.note("header", **header_fields)

    def resume(self, path, lines, tick, parent, match_uid=None, frozen_runtime=None):
        """Go on in the record of a match she has come back into: its next part begins. The parts are counted, the first
        is 1; `parent` is the number of the part this one grows out of (coming_back), written down with it."""
        uid = self.match_uid if match_uid is None else match_uid
        frz = self.frozen_runtime if frozen_runtime is None else frozen_runtime
        if frz is not None and not isinstance(frz, bool):
            raise ValueError("%r is no boolean for frozen_runtime" % (frz,))
        if uid is not None or frz is not None:
            head = (
                lines[0]
                if lines and isinstance(lines[0], dict) and lines[0].get("kind") == "header"
                else header(path)
            )
            if uid is not None and (not head or head.get("match_uid") != uid):
                raise ValueError(
                    "refusing to resume record %r: header match_uid %r != %r"
                    % (path, head.get("match_uid") if head else None, uid)
                )
            if not self._frozen_runtime_matches(head, uid, frz):
                raise ValueError(
                    "refusing to resume record %r: header frozen_runtime %r != %r"
                    % (path, head.get("frozen_runtime") if head else None, frz)
                )
        segment = max(
            2 + len([line for line in lines if line.get("name") == "resumed"]),
            max((p for p, _ in snapshot_files(path)), default=0) + 1,
        )
        self.open(path, segment, match_uid=uid, frozen_runtime=frz)
        self.note("event", tick=tick, name="resumed", segment=segment, parent=parent)

    def open(self, path, part, match_uid=None, frozen_runtime=None):
        """From here her lines go into the record at `path`, and her snapshots into the file of this part next to it.
        When `match_uid` and/or `frozen_runtime` is active and `path` already exists on disk, refuses to open a record
        whose header does not match."""
        uid = self.match_uid if match_uid is None else match_uid
        frz = self.frozen_runtime if frozen_runtime is None else frozen_runtime
        if frz is not None and not isinstance(frz, bool):
            raise ValueError("%r is no boolean for frozen_runtime" % (frz,))
        if (uid is not None or frz is not None) and os.path.exists(path):
            head = header(path)
            if uid is not None and (not head or head.get("match_uid") != uid):
                raise ValueError(
                    "refusing to open record %r: header match_uid %r != %r"
                    % (path, head.get("match_uid") if head else None, uid)
                )
            if not self._frozen_runtime_matches(head, uid, frz):
                raise ValueError(
                    "refusing to open record %r: header frozen_runtime %r != %r"
                    % (path, head.get("frozen_runtime") if head else None, frz)
                )
        self.close()
        self.written.add(path)
        self.record, self.stream = Record(path), Stream(snapshot_path(path, part))

    def close(self):
        """End what is open of the match she was in (the stream of its snapshots). Her lines still go into its record."""
        if self.stream is not None:
            try:
                self.stream.close()
            except OSError:
                pass

    def note(self, kind, **fields):
        """One line into the record of the match she is in - a snapshot into the file next to it; without a match,
        nothing."""
        if self.record is None:
            return
        try:
            if kind == "snapshot":
                self.stream.line(**fields)
            else:
                self.record.line(kind, **fields)
        except OSError as error:
            self.close()
            self.record = None
            self.say(
                "Ich kann die Aufzeichnung nicht schreiben (%s). Ich spiele weiter; diese Partie fehlt in der "
                "Statistik." % error
            )
