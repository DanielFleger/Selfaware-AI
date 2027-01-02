"""SamurAI's army: whom to recruit, and what her fighters do.

Nothing here happens without a purpose: she recruits only for a need that is open, and every order has its reason, also the one
to wait for the others (Daniel asked for both on 12.11. and 24.12.2026). And nothing rests on a guess: every number below is
counted from the picture of situation.read - who stands where.

WHAT THEY GO AT is one reckoning (aims.py): his lord, his houses, this enemy or the other one, now or with more men - whatever
brings most for the time it takes. Until 26.12.2026 rules with fixed numbers stood here: against a lord not before a tick, not
with fewer than 24 swordsmen, the first strike before another tick, and a word in her selection file that she only defends and
raids. Daniel had them taken out that evening: what she goes at is hers to find, and no wall of rules is to grow here again.
One rule stays, because it is his: her own lord does not go at another lord unless he surely wins (_lord,
src/selfaware/execution/lordschutz.py).

WHOM SHE RECRUITS (needs), the most urgent first:
  defence     swordsmen against the army of an enemy that COMES AT HER: his fighters who have left his castle and to
              whom her keep is the nearest of all keeps (situation.py) - as many as win against them beside her
              shooters, by the reckoning of a fight; of several armies the one that takes most of hers. Only her
              men at her keep count for it. An army that stands at its castle, has just set off or goes at another
              castle she does not answer with men who stand idle: when both of her places answered the Snake's
              whole army head for head, their start gold was gone by tick 3000 (team probe 15, 25.12.2026), and
              when every host that walked out made the other place recruit, 79 of 91 swordsmen were recruited
              so (team probe 27). An army that comes gives her the time: recruits show after 32 to 64 ticks.
              The gold for it lies ready (watch_chest).
              The slaves of an enemy at her buildings are answered too, a melee unit for each: both of her places
              lost apple farms to the other's torches all through team probe 18, and nobody went for the slaves
  lord_guard  swordsmen beside her lord: so many that the assassins an enemy can have are too few to bring him down
              (guard.py). Against who sends none it is nobody
  raid        slaves, six at a time, from the peasants no work waits for (SPARE) - while a squad more is reckoned to
              cost an enemy more than the slaves are worth (raid.py). With so many peasants free it is gold her assassins
              wait for, and six slaves cost half of one
  strike      assassins: as many as the reckoning of what to go at next wants to have at home (strike.py, offer). When each of
              them brings more for a tick than a workplace does they take the peasants her workplaces wait for (first). And
              where only a moat keeps them from him, when these are there, the slaves who open his castle for them (sappers.py)
  escort      archers who go along when her assassins tear houses down, beyond the guard: as many as would have brought their
              price already (escort.py, Missed). Before the assassins when a piece of gold brings more in them
A need that is open takes the peasants at her fire before a new workplace does (her starter, run.py): in team probe 14
her workplaces took every peasant, and Daniel's ally stood without one swordsman until tick 7028 with 2764 gold.

WHAT HER FIGHTERS DO (Council.decide) - several things at once, each with as many units as it takes (Daniel asked on 19.10.
that not everybody defends what a few can, and on 25.12.2026 that nobody is drawn off an attack without need):
  defend   enemy fighters at her keep: while her lord holds against them, each gets the men who lose least against him and
           the others keep to what they do (_answer); when he is threatened, everybody at home goes at them (_spread).
           Against slaves alone a man for each
  sortie   enemy fighters at her buildings away from her keep, or shooters who reach her keep from beyond her
           radius, while nobody stands at her keep: as many of her men as win against everybody there, and her
           shooters to where they reach them (_sortie). Never to meet an army that is on its way to her keep
  help     enemy fighters at an ally's keep: as many of her melee units at home as he is short of - by the reckoning of a
           fight beside his own fighters there. An ally who holds his own gets nobody
  strike   her assassins gather out of everybody's sight before his castle and go in together: all of them at his lord, or
           one wave after the other at his houses. When his lord has fallen they go on to the next enemy (strike.py). Where
           his moat has no way over it slaves fill in a lane of it first (sappers.py)
  raid     her slaves go in squads and light the houses of an enemy: those that cost him most for the danger of
           their real way there (raid.py). They may fall on it
  guard    everybody else, at home; the swordsmen her lord needs stand right beside him and go nowhere else

An order is given once. A walking unit that gets its order again starts anew and never arrives (altbestand 3, L152), so
the council remembers each unit's last order and names a unit only when its order changes. An order that could not be
handed to the game is taken back with forget(), and the next picture brings it again.

A unit that fought on its way does not walk on by itself (measured 24.12.2026, team probe 4), so a unit that stands
with nothing to do, short of what it was sent for, gets its order again - once for the tile it stands at. A unit that
is to guard at home is in its place anywhere around her keep: on place 2 the game moved her gathered men off their
tile again and again, and she sent each of them back up to eight times (the second checker's P6, team probe 13).

An enemy her men were sent at and did not get to - an archer on a wall, a unit behind water - goes out of her
reckoning while he stands there: her men take the next one.

Rule "defend" is the catalog's mil.lord_first (Daniel 24.11.2026: her lord before everything else): whatever a threat at her
keep takes comes first.

A council belongs to one match as it stands. After a load or in a new match a new one is needed.

"altbestand" in the comments is DD-Berichte/SAI/belege/2026-12-24_team-partie/altbestand_fuer_team-partie.md.
"""

import bisect
import collections
import functools
import importlib.util
import math
import os
import statistics
import sys
import typing


def _beside(name):
    """A module that lies beside this file, loaded by its path as her starter loads this one."""
    key = "samurai_" + name
    module = sys.modules.get(key)
    if module is not None:
        return module
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), name + ".py")
    spec = importlib.util.spec_from_file_location(key, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[key] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        sys.modules.pop(key, None)
        raise
    return module


battle = _beside("battle")
escort = _beside("escort")
riders = _beside("riders")
guard = _beside("guard")
lookout = _beside("lookout")
raid = _beside("raid")
situation = _beside("situation")
strike = _beside("strike")
units = _beside("units")
watch = _beside("watch")
weave = _beside("weave")
FIGHT = battle.numbers()  # the game's own table of health and melee damage (ai/catalog/fight.json)

POST_TYPE = 8  # source: VillageStudio/lib/gebaeude.json, "laufzeit" of BT_MERCENARYPOST
ARAB_ARCHER, ARAB_SWORDSMAN, SLAVE = 70, 75, 71  # source: altbestand 2, the unit table
ASSASSIN = strike.ASSASSIN
PRICE = {
    kind: units.price(kind) for kind in (ARAB_ARCHER, ARAB_SWORDSMAN, SLAVE, ASSASSIN, riders.RIDER)
}  # whom she raises at the mercenary post (units.py)
_UNIT_VALUE = {kind: units.price(kind) for kind in units.UNITS}
LORD = 55  # source: src/selfaware/execution/lordschutz.py, type 55
LORD_AT_HOME = 10  # source: ai/brain/situation.py LORD_AT_HOME - tiles from his keep: farther off a lord has left it
LORD_KEEPS = 0.5  # source: Daniel 30.12.2026, asked in the session - so much of his health her lord has to keep even when it goes badly

# Nothing lies in her chest that nobody may ever have. Until 27.12.2026 it was 200, for no purpose at all: in two duels of that day she
# had less than 330 gold in two of three half thousands of ticks (DD-Berichte/SAI/belege/2026-12-26_raubzug/nachmittag_gold_all.txt,
# probes 30 and 31), and place 3 of probe 31, with 3 wood after a raid, gave no building order for 2000 ticks
GOLD_RESERVE = 0  # source: own choice SAI 27.12.2026 - Daniel's to decide
WAVE = 5  # source: altbestand 2, the older controller recruited in waves of at most 5
SPARE = 20  # source: own choice SAI 26.12.2026 - Daniel's to decide: slaves are recruited
# only while so many peasants stand at her fire whom no work waits for. The fire holds 24, then nobody new comes any more:
# only such a peasant costs her nothing. With 8 the slaves took the people her workplaces would have had: 31 to 90 of them
# by tick 10,000 in probes 4 to 11 of that night, on place 3 with 135 to 165 people instead of 182 (woher_kommen_die_leute.txt)

ARRIVED = 8  # source: own choice SAI 24.12.2026, not measured - Daniel's to decide
_LEAD_HOME_MAX_NEW_GOALS = 6  # per-look budget for new distinct safe-ground _lead_home destinations
_LEAD_HOME_MIN_NON_HARM_GOALS = (
    2  # guaranteed distinct non-harm goals per look so sustained fire_near never starves them
)
_LEAD_HOME_MAX_HARM_NEW_GOALS = (
    6  # hard per-look cap on new distinct reverse-tree searches for endangered units
)
_LEAD_HOME_MAX_WEAVE_CALLS = (
    6  # hard per-look cap on expensive weave.corners() calls (prevents multi-second cold stalls)
)
SOON = 4  # source: DD-Berichte/SAI/belege/2026-12-26_raubzug/schlendern.txt - a slave who has so few tiles left to where he goes
# stands when the next order gets to him: 9 of 22 of them strolled from then on, 7 of 186 who had farther to go
SALLY_MARGIN = 10  # source: own choice SAI 25.12.2026, not measured - Daniel's to decide: how many tiles inside their
# own reach her shooters stand when they leave her keep for a band at her buildings
UNHEARD = 2  # source: own choice SAI 26.12.2026: at so many pictures after it an order counts as one the game has not carried
# out. At the first one it may still wait in the bridge's queue (QUEUE_STEP)
TAKEN = 2  # source: own choice SAI 26.12.2026: so near to the tile it was sent to a unit walks to that tile - the game moves it
# on to a free one beside it
QUEUE_STEP = 20  # source: the bridge's logik.lua, angriffSchlangeTick ("if not fertig and t - w.tick < 20 then return
# end"): an order for units that has gone out holds the next one in the bridge's queue back for at most 20 ticks. So an
# order at place n of that queue has gone into the game after n times that
CLASH = 24  # source: the PC's notes (Wissensregister S11, game command 70): a unit in the aggressive stance goes for an
# enemy within 24 tiles by itself. Not measured in vanilla - Daniel's to decide
KEEP_TILES = 7  # source: shc-lexicon mapper_types.json, M_MAPPER_KEEP2 (the keep of a skirmish castle): 7 by 7 tiles
HOME_RADIUS = 40  # source: ai/brain/situation.py THREAT_RADIUS - what stands that near a keep stands at that keep
BESIDE_KEEP = (
    3,
    13,
)  # source: measured 24.12.2026 (team probe 3, the way test around two keeps): the camp fire lies at +3,+10 to
# +3,+12 from a keep's place and is no destination; this is the first tile below it. Her hands still ask the game for
# the nearest tile it takes - a building may stand there later
MONTH_TICKS = 800  # source: shc-lexicon popularity_rules.json, calendar - a week has 200 ticks, a month 4 weeks
ARRIVAL_CLOCK = 4000  # source: shc-lexicon popularity_rules.json, arrivals.clock.max - a peasant comes each time
# the clock is full
ARRIVAL_START = 2000  # source: the same file, arrivals.clock.start - where it goes back to then. Until 30.12.2026 she took it for 0 and
# reckoned with half as many peasants as come: 9 to 10 in 500 ticks at the best popularity, counted in six matches
ARRIVAL_STEPS = (
    -8,
    -6,
    -5,
    -4,
    -3,
    -3,
    -2,
    -2,
    -1,
    -1,
    10,
    12,
    14,
    16,
    20,
    24,
    28,
    32,
    36,
    40,
    40,
)  # source: the same file, arrivals.skirmish - what that clock gains every tick, by her popularity / 5

MODES = ("guard", "defend", "help", "raid", "strike", "dig")
REASONS = (
    "guard_home",  # her shooters, and her slaves without a target: they stand at her keep
    "guards_lord",  # the swordsmen beside her lord (guard.py)
    "lord_fights",  # her lord himself goes at an enemy at her keep (_lord)
    "lord_returns",  # and back to his keep
    "gather_for_strike",  # her assassins at home, and slaves who go with them: they wait for the others the next strike takes
    "watches_farms",  # her assassins and slaves at home: they wait at her farms and workplaces (lookout.py)
    "covers_strike",  # her shooters at those of his who would hit her assassins at their work (escort.py)
    "harries",  # her mounted archers at an enemy's workers (riders.py)
    "rings_home",  # her shooters at home stand in a ring around her keep (ring)
    "sets_out",  # men who have to be sent at a house before they are told to walk (_sent_out)
    "raid_gathers",  # her slaves on the way to the tile before his castle where they wait for each other
    "raid_covers",  # each of them on the way to a house of his own, where his shooters hit him least
    "raid_pays",  # at the house: lighting it costs him more than the slaves who fall for it are worth
    "digs_moat",  # her slaves at the moat of her ring (mason.py), while no raid waits for them
    "clears_moat",  # whoever keeps a marked tile of it from being dug by standing on it: one tile aside (run.py, off_the_moat)
    "threat_at_home",  # an enemy fighter stands at her keep
    "raid_at_home",  # fighters of an enemy are at her buildings away from her keep
    "unseen_at_home",  # somebody whom nobody sees tears her buildings down: assassins (_hunt)
    "ally_threatened",  # on the way to an ally with more enemies at his keep than he has fighters there
    "threat_at_ally",  # arrived there: at the enemy
    *strike.REASONS,  # her assassins and the slaves who go with them: explained there
)
AIM = {
    "guard": "at",
    "move": "to",
    "attack": "target",
    "attack_ground": "to",
    "attack_building": "building",
    "burn": "building",
    "raze": "building",
    "dig": "to",
    "fill": "to",
}  # which field of an order says where it leads
RANK = (
    "defend",
    "help",
    "strike",
    "raid",
    "dig",
    "guard",
)  # what the council is said to play when it does several things at once: the first of these it has units in


PURPOSES = (
    "lord_guard",  # swordsmen beside her lord, against assassins nobody sees coming
    "strike",  # assassins who go at an enemy's lord or tear his castle down, and slaves who open it for them
    "escort",  # archers who go along with her assassins, beyond the guard (escort.py)
    "raid",  # slaves who light the buildings of an enemy's economy that nobody guards
    "harry",  # mounted archers who shoot an enemy's workers and ride off (riders.py)
    "moat",  # slaves who dig the moat of her ring (mason.py)
    "defence",  # melee units: as many fighters as her strongest enemy has
)  # what she recruits for; without one of them open nobody is recruited


def distance(a, b):
    """Chessboard distance, as ai/hands/hands.py counts it."""
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


def ticks_per_peasant(popularity):
    """How many ticks pass between two peasants who come to her fire, by the game's own clock of arrivals; None while
    nobody comes."""
    step = ARRIVAL_STEPS[max(0, min(len(ARRIVAL_STEPS) - 1, int(popularity // 5)))]
    return (ARRIVAL_CLOCK - ARRIVAL_START) / step if step > 0 else None


def here(s, nr):
    """Whether this man of hers is at home: near her keep, or out at her farms, where she has posted or sent him (Council.afield)."""
    return nr in s.get("posted", ()) or distance(s["positions"][nr], s["home"]) <= HOME_RADIUS


def fewest(s, free, his, far=None):
    """As many of `free`, in that order, as lose least against these fighters of his, and of those the fewest: of the plans in
    which the aim falls the one with the fewest losses of her own (Daniel 24.11.2026) - counted in what the fallen have cost
    her (aims.SOLDIER). None when no squad wins; a fight nobody of hers outlives is not won.
    Not in it: what her men would bring elsewhere meanwhile. On 29.12.2026 that was in it for a few hours, as the same rent
    for every man, and the checker of that day found that it decided next to nothing and, where it did, let a man fall to
    spare three others the way."""
    kinds, best, least = s["kinds"], None, math.inf
    for number in range(1, len(free) + 1):
        mine = collections.Counter(kinds.get(nr) for nr in free[:number])
        left, theirs = battle.fight(mine, his, FIGHT, far)
        if theirs or not left:
            continue
        fallen = sum(
            (sent - left.get(kind, 0)) * guard.aims.SOLDIER.get(kind, strike.COSTS)
            for kind, sent in mine.items()
        )
        if fallen < least:
            best, least = free[:number], fallen
        if not fallen:
            break
    return best


def at_home(s):
    """How many of her melee units stand at her keep or at her farms: the ones who can meet somebody there. Who is
    before another castle is not among them. Without the tiles of her units: all of them."""
    positions, home, melee = s.get("positions"), s.get("home"), s["army"]["melee"]
    if not positions or home is None:
        return len(melee)
    return sum(1 for nr in melee if nr in positions and here(s, nr))


def swordsmen_at_home(s):
    """Her swordsmen at her keep, those nearest to her lord first."""
    positions, home, kinds = s.get("positions") or {}, s.get("home"), s.get("kinds") or {}
    lord = s.get("own_lord")
    if home is None:
        return []
    middle = lord[0] if lord else home
    near = [
        nr
        for nr in s["army"]["melee"]
        if kinds.get(nr) == ARAB_SWORDSMAN
        and nr in positions
        and distance(positions[nr], home) <= HOME_RADIUS
    ]
    return sorted(near, key=lambda nr: (distance(positions[nr], middle), nr))


@functools.lru_cache(maxsize=2048)
def _winning(his, beside, kind):
    return battle.needed(dict(his), kind, FIGHT, beside=dict(beside))


def _told(kinds):
    return tuple(sorted((kind, n) for kind, n in kinds.items() if n > 0))


def against_army(his, beside=None):
    """(whom she needs against this army beside those she has, how many): swordsmen as long as they win, else the kind that does for the
    least gold - swordsmen never get at horse archers (battle.gets_at)."""
    his, beside = _told(his or {}), _told(beside or {})
    number = _winning(his, beside, ARAB_SWORDSMAN)
    if number < battle.MOST:
        return ARAB_SWORDSMAN, number
    takes = {kind: _winning(his, beside, kind) for kind in PRICE}
    return min(takes.items(), key=lambda one: (one[1] >= battle.MOST, one[1] * PRICE[one[0]]))


def cheapest(his, beside, least, gold, peasants):
    """(whom she raises against these fighters, how many): of all kinds she can have at the post those who win beside `beside`, `least`
    of them at any rate, for the smallest part of what she has. A man takes gold and a peasant, and what she has less of counts: by
    gold alone it would be slaves every time, and nobody would be left to work. What each kind is good for the reckoning of a fight
    says."""

    his, beside, found = _told(his), _told(beside), []
    for kind, price in PRICE.items():
        number = max(0, least, _winning(his, beside, kind))
        part = max(number * price / max(1, gold), number / max(1, peasants))
        found.append((number >= battle.MOST, part, number * price, kind, number))
    *_, kind, number = min(found)
    return kind, number


def there(s):
    """{kind: how many} of her men who can meet somebody at her keep or her farms, those on their way to her post among them."""
    kinds, positions = s.get("kinds") or {}, s.get("positions") or {}
    coming = {k: n for k, n in (s.get("coming") or {}).items() if k in PRICE}
    if not kinds or s.get("home") is None:
        shooters = s.get("home_kinds") or {ARAB_ARCHER: len(s["army"]["ranged"])}
        found = collections.Counter({ARAB_SWORDSMAN: at_home(s)}) + collections.Counter(shooters)
    else:
        found = collections.Counter(k for nr, k in kinds.items() if nr in positions and here(s, nr))
    return found + collections.Counter(coming)


def needs(s):
    """What she needs fighters for, the most urgent first: [{"purpose", "unit_type", "missing", "size", "against"}], and for a
    strike "what" - his "lord", his "houses" or, for the slaves who open his castle, his "moat". `s` is the picture with the
    recruits the game took already counted as there: her archers in "units", her swordsmen, assassins and slaves on their way
    in "coming".
    For the defence only the men at her keep count (at_home): with her host before another castle and 20 swordsmen
    of a third place at her keep, nobody was recruited (the third checker's P6, 25.12.2026). And every enemy's army
    in the field is reckoned on its own - the one that takes most of hers decides, not the one with most heads (P10).
    Her keep comes before her raids and her strikes: the peasants at her fire go to her defence first. Team probe 38
    (25.12.2026): while 24 swordsmen came at her she recruited 14 slaves, with 1 to 18 peasants free."""
    found = []

    def need(purpose, kind, size, missing, against=None, **more):
        entry = {"purpose": purpose, "unit_type": kind, "size": size}
        found.append(dict(entry, missing=missing, against=against, **more))

    coming = s.get("coming", {})
    mine = there(s)
    ranged = sum(n for kind, n in mine.items() if kind in FIGHT["shots"])
    guard = mine.total() - ranged
    # enemy -> kinds of those at her houses who are not on their way to her keep: her shooters there do not reach them. They are
    # reckoned on their own, and of those who come at her (situation: "comes") the others are left
    out, both = {}, {}
    for band in raiding(s):
        if band["heads_for"] is None or band["heads_for"] != s.get("me"):
            for told in (out, both) if band.get("comes") else (out,):
                told.setdefault(band["owner"], collections.Counter()).update(band["kinds"])
    wanted = []  # (what they cost, whom, how many, against)
    # his fighters who come at her (situation: comes_at_her); a picture that does not tell, all he has in the field
    kinds_of = s.get("approaching_kinds", s.get("field_kinds", {}))
    heads_of = s.get("approaching", s.get("field", {}))
    nobody = collections.Counter()
    against = []  # (enemy, his kinds, who of hers fights them, how many more of hers at least)
    front = collections.Counter({kind: n for kind, n in mine.items() if kind not in FIGHT["shots"]})
    unseen = hunted(s)
    for place in s["enemies"]:
        away = out.get(place, nobody)
        if unseen and unseen[1] == place:
            away = away + collections.Counter({ASSASSIN: unseen[2]})
        comers = collections.Counter(kinds_of.get(place)) - both.get(place, nobody)
        # a man for each whom none of her shooters is left for: whoever wins but comes to them one after the other lets the others
        # burn and tear down meanwhile. Those at her houses her shooters at the keep do not reach
        heads = (
            max(0, heads_of.get(place, 0) - both.get(place, nobody).total() - ranged) + away.total()
        )
        # those at her houses are reckoned on their own: her shooters at the keep are no help against them
        against += [(place, comers, mine, heads - guard)] if comers or not away else []
        against += [(place, away, front, heads - guard)] if away else []
    for place, kinds, beside, least in against:
        if (
            not kinds and least > 0
        ):  # of whom she knows only how many they are: a swordsman for each
            wanted.append((least * PRICE[ARAB_SWORDSMAN], least, ARAB_SWORDSMAN, -place))
        elif kinds:
            has = s.get("gold", 0) - GOLD_RESERVE, s.get("idle_peasants", 0)
            kind, number = cheapest(kinds, beside, least, *has)
            wanted.append((number * PRICE[kind], number, kind, -place))
    _, missing, kind, place = max(wanted, default=(0, 0, None, 0))
    if missing > 0:
        need("defence", kind, missing + mine[kind], missing, -place)
    # what a wave of slaves more would bring (raid.Raids.offer), and how many wait for it at her keep already
    offer, slaves = s.get("raid"), s.get("raiders_waiting", 0) + coming.get(SLAVE, 0)
    # those who wait for a raid dig meanwhile, but when it sets out they are gone. How many are worth it the ring itself has reckoned,
    # with what it costs that they leave her fire (mason.choose). They come before the swordsmen beside her lord: once it is closed
    # he needs none, and all of them together cost what one or two of these do
    crew, dig = s.get("diggers", 0) + (0 if offer else slaves), s.get("moat_men", 0)
    if crew < dig:
        need("moat", SLAVE, dig, dig - crew, ring=True)
    beside_him = s.get("lord_guard")  # guard.wanted
    if beside_him:
        enemy, _, men = beside_him
        have = len(swordsmen_at_home(s)) + coming.get(ARAB_SWORDSMAN, 0)
        if have < men:
            need("lord_guard", ARAB_SWORDSMAN, men, men - have, enemy)
    if offer and slaves < offer[2] and s["idle_peasants"] >= SPARE:
        need("raid", SLAVE, offer[2], offer[2] - slaves, offer[0])
    # how many assassins the next strike takes (strike.Strikes.offer), and who waits for it
    strikes, ready = s.get("strike"), s.get("strikers_waiting", 0) + coming.get(ASSASSIN, 0)
    # The moat around her granary (ditch.py) takes whom her strikes cannot have now: when nobody is missing for them, when there is no
    # gold for another assassin, or when more than enough people sit at her fire. Who digs there raids afterwards
    crew, dig, short = (
        crew + (slaves if offer else 0),
        s.get("ditch", 0),
        strikes and ready < strikes[1],
    )
    spare = s.get("gold", 0) - GOLD_RESERVE < PRICE[ASSASSIN] or s["idle_peasants"] >= SPARE
    if crew < dig and (not short or spare):
        need("moat", SLAVE, dig, dig - crew)
    shooters = s.get("escort")  # Council.wants_shooters
    archers = s["units"].get(ARAB_ARCHER, 0)

    def along():
        enemy, size, _ = shooters
        need("escort", ARAB_ARCHER, size, size - archers, enemy)

    more = shooters and archers < shooters[1]
    if more and shooters[2]:
        along()
    harry, mounted = s.get("harry"), s["units"].get(riders.RIDER, 0)  # Council.wants_riders
    late = harry and mounted < harry[1] and not harry[2]
    if harry and mounted < harry[1] and harry[2]:
        need("harry", riders.RIDER, harry[1], harry[1] - mounted, harry[0])
    if short:
        enemy, men, what = strikes
        need("strike", ASSASSIN, men, men - ready, enemy, what=what)
    if s.get("opening"):  # strike.Strikes.wants_slaves
        enemy, men, ready = s["opening"]
        ready += coming.get(SLAVE, 0)
        if ready < men:
            need("strike", SLAVE, men, men - ready, enemy, what="moat")
    if more and not shooters[2]:
        along()
    if late:
        need("harry", riders.RIDER, harry[1], harry[1] - mounted, harry[0])
    return found


@functools.lru_cache(maxsize=512)
def _swordsmen(kinds):
    return battle.needed(dict(kinds), ARAB_SWORDSMAN, FIGHT)


def swordsmen_against(kinds):
    """The fewest of her swordsmen that win on open ground against those of these fighters they get at (battle.caught, battle.needed),
    remembered: her starter asks at every view for armies that have hardly changed."""
    return _swordsmen(tuple(sorted(battle.caught(kinds or {}, ARAB_SWORDSMAN, FIGHT).items())))


def harder(one, other):
    """Whether the first army takes more gold of hers than the second (against_army). Heads do not tell: after 20 swordsmen, 21
    archers were "the largest army", and the gold for her defence fell from 1360 to 320 (the seventh checker's U7)."""

    def gold(army):
        kind, number = against_army(army)
        return number * PRICE[kind]

    return gold(one) > gold(other)


def watch_need(s):
    """(the swordsmen she would be short of if the army she reckons with came at her now, the enemy whose army that
    is, how many fighters it has) - or (0, None, 0). She reckons with the stronger of two armies of each enemy:
    everything he has now, at his castle and in the field, and the largest army he has had in the field in this
    match (`field_most`: enemy -> the kinds of that army; her starter keeps it - he may raise it again). As many
    as win against it beside her shooters, by the reckoning of a fight, less her men at home and the ones on
    their way to her post - and less the assassins of all her places who are out against that enemy ("out": enemy ->
    how many): the gold that lay ready for swordsmen has become these men, and they fight his. Of several enemies the
    one she is most men short against."""
    worst = (-math.inf, None, 0)
    for place, his, have in armies(s):
        kind, takes = against_army(his, s.get("home_kinds"))
        short = takes - have
        if kind != ARAB_SWORDSMAN:  # swordsmen never win: as many as those who do cost
            short = math.ceil((takes - meet(s, kind, place)) * PRICE[kind] / PRICE[ARAB_SWORDSMAN])
        worst = max(worst, (short, place, sum(his.values())), key=lambda found: found[0])
    return max(0, worst[0]), worst[1], worst[2]


def meet(s, kind, place):
    """How many of her men of a kind other than swordsmen are there against this enemy: at home, on their way, and the assassins out
    against him (watch_need)."""
    return there(s)[kind] + ((s.get("out") or {}).get(place, 0) if kind == ASSASSIN else 0)


def armies(s):
    """The two armies of each enemy she reckons with (watch_need): [(place, {kind: number}, how many of her swordsmen are there
    against it already)]."""
    at_castle, afield = s.get("defence_kinds") or {}, s.get("field_kinds") or {}
    shown, out = s.get("field_most") or {}, s.get("out") or {}
    have = at_home(s) + s.get("coming", {}).get(ARAB_SWORDSMAN, 0)
    found = []
    for place in s["enemies"]:
        now = dict(at_castle.get(place, {}))
        for kind, number in afield.get(place, {}).items():
            now[kind] = now.get(kind, 0) + number
        both = (now, shown.get(place))
        found += [(place, his, have + out.get(place, 0)) for his in both if his]
    return found


# Who can fill in a moat: archers, spearmen, pikemen, macemen, engineers and slaves. source: READ 30.12.2026 in the game's code, the
# order to fill a moat (UIT_FILL_MOAT) is known to Update... of these six kinds only. And only they do not keep a marked tile from being
# dug by standing on it (READ, findNearestFriendlyMoatTileForDigging 0x005111D0, SomeUnitStatMatrix4).
FILLS_MOATS = frozenset(kind for kind, unit in units.UNITS.items() if unit.fills_moats)


def spared_by_ring(s, wall, moat):
    """The gold a closed ring around her lord keeps an army from: all she has (`s["stake"]`), as often as that army brings her lord
    down without the ring and not with it. `wall` and `moat`: for how many ticks they hold up who has to walk in (mason.HOLDS).
    What is held up gives her time: her income (`s["means"]`) pays for more swordsmen meanwhile. An army with nobody in it who
    can fill in a moat (FILLS_MOATS) has to wait until its lord has raised one and that one has walked here from his keep. Who shoots
    over it is there at
    once - shooters, engines that throw -, and with a siege engine among them the wall counts for nothing: how long it stands
    against one nobody has measured. How large a part of an army comes she does not know: any is as likely as the other
    (guard.at_risk does the same with assassins), so what counts is for how many of the men it takes she has nobody.
    Not counted: that her shooters shoot at who stands before the wall."""
    means, worst = s.get("means") or {}, 0.0

    def nobody_for(place, his, have, ticks):
        gold = means.get("gold", 0) + means.get("income", 0) * ticks
        kind, takes = against_army(his, s.get("home_kinds"))
        have = have if kind == ARAB_SWORDSMAN else meet(s, kind, place)
        return takes, max(0, takes - have - int(max(0, gold) / PRICE[kind]))

    for place, his, have in armies(s):
        takes, open_now = nobody_for(place, his, have, 0)
        if not open_now:
            continue
        engines = {kind for kind in his if kind in situation.ENGINES}
        far = {k: n for k, n in his.items() if k in FIGHT["reach"] or situation.ENGINES.get(k)}
        holds = moat if engines else wall + moat
        if moat and not FILLS_MOATS & set(his) and place in s["keeps"]:
            # first he has to raise somebody who can: from his keep to hers that one has to walk
            holds += distance(s["keeps"][place], s["home"]) * raid.SLAVE_PACE
        held = nobody_for(place, his, have, holds)[1]
        worst = max(worst, (open_now - max(held, nobody_for(place, far, have, 0)[1])) / takes)
    return s.get("stake", 0) * worst


def watch_chest(s):
    """The gold she keeps for her defence: the price of the swordsmen watch_need names. She does not recruit them
    before an army comes (needs): recruits show 32 to 64 ticks after the order, and an army walks for thousands of
    ticks - until then the peasants work, and the gold lies ready (Daniel keeps such a cushion in his own play, he said
    on 25.12.2026). Her assassins may use it (needs): while they gather they guard her keep, and an enemy whose lord they
    go at needs his men himself.
    What it holds back, looked at every 1500 ticks of Daniel's third match of 25.12.2026 (place 2, two Snakes;
    Documents/DD-Berichte/SAI/belege/2026-12-25_verteidigung/SAI_2026-12-25_messung_abwehr-ruecklage_ganze-partie
    .txt): nothing at tick 256, 80 gold at tick 1763, 560 from tick 3263 to 6292, and to the end of that match
    never more than the price of 13 swordsmen (1040 gold) less her men at home. So her start gold is free for her
    economy while the enemy has no army yet, and a chest stands ready before his first attack.
    From 13:20 to 14:20 on 25.12.2026 only the largest army he had had in the field counted - by that the same
    match held back nothing before tick 10800 and 240 gold after: his first attack would have met an empty chest.
    I had taken the rule before it for one that locks half of her start gold, on an estimate; measured it is the
    numbers above.
    Not measured in the game: whether the time an army takes is always enough."""
    return watch_need(s)[0] * PRICE[ARAB_SWORDSMAN]


def at_hand(s, fire, open_jobs):
    """How many of the peasants at her fire she can recruit: those no workplace waits for. While an army is heading for
    her castle, or enemies are at her buildings, every one of them: the game hands out work only once in 200 ticks
    (DD-Berichte/SAI/belege/2026-12-25_eroeffnung/arbeitsvergabe_takt.txt), the post takes a man at any tick, and a
    workplace can wait. Without that the 17 workplaces of her opening left no man over: the tenth checker's V1 - with
    eight archers on their way from tick 500 her first fighter stood there at tick 1200."""
    alarm = any((s.get("approaching") or {}).values()) or bool(raiding(s))
    return fire if alarm else fire - open_jobs


def kept_from(s, need):
    """The gold these men may not have: what her castle has a use for now (`s["castle_gold"]`), when they are for a strike and it brings
    more there (`s["strike_first"]`, strike.Strikes.first)."""
    waits = need["purpose"] in ("strike", "escort") and not s.get("strike_first")
    return GOLD_RESERVE + (s.get("castle_gold", 0) if waits else 0)


def may_take(s, need):
    """How many of the peasants at her fire she can have for this need: those no work waits for (at_hand). For a strike
    `s["strike_peasants"]` and for the ring around her keep `s["ring_peasants"]`: who reckoned these men counted what it costs that
    they come before the workplaces that are open."""
    key = "strike_peasants" if need["purpose"] == "strike" else need.get("ring") and "ring_peasants"
    return max(s["idle_peasants"], s.get(key, s["idle_peasants"]))


def recruit(s):
    """(unit type, how many, the need they are for) or None. Only for her most urgent open need: gold and peasants are
    not spent on a later one while it waits, and with no need open nobody is recruited. Whom of the peasants at her
    fire she can take, may_take says: a need that is open comes before a new workplace."""
    if not s["buildings"].get(POST_TYPE):
        return None
    for need in needs(s):
        kind = need["unit_type"]
        affordable = (s["gold"] - kept_from(s, need)) // PRICE[kind]
        number = min(WAVE, need["missing"], affordable, may_take(s, need))
        return (kind, number, need) if number > 0 else None
    return None


def levy(s, fire):
    """(unit type, how many, how many of the `fire` peasants at her fire the open workplaces get, the need they are for): what
    recruit() goes by, for a hand that raises whoever comes to her fire until she looks again (hands.Press). None: nobody."""
    if not s["buildings"].get(POST_TYPE):
        return None
    for need in needs(s):
        return need["unit_type"], need["missing"], max(0, fire - may_take(s, need)), need
    return None


class Moat(typing.NamedTuple):
    """What there is to dig at her granary (ditch.py) or at her ring (mason.py)."""

    men: int  # how many are worth it
    kept: int  # how many of those at home a raid waits for
    spades: typing.Callable  # (who stands about: his tile, the tiles the others are at) -> {a tile: who goes to dig there}


def beside(keep):
    return keep[0] + BESIDE_KEEP[0], keep[1] + BESIDE_KEEP[1]


def centre(units, positions):
    """The middle of a group. The median: a few who fell behind do not hold the others back (altbestand 5, L116)."""
    return tuple(statistics.median(positions[nr][axis] for nr in units) for axis in (0, 1))


def ring(home, number, reach):
    """The tiles around her keep where so many shooters stand who have nothing else to do. As far out as nobody passes between two of
    them unseen: an assassin shows within lookout.SEEN tiles of a soldier, so two neighbours stand at most twice that apart. And
    no farther than half of what they shoot, so that everyone has all of the ring in his reach. On her keep they see an assassin
    20 tiles from her lord; eight in a ring see him 47 tiles from her keep. [] for fewer than two."""
    if number < 2:
        return []
    out = min(lookout.SEEN / math.sin(math.pi / number), reach / 2)
    turns = [2 * math.pi * n / number for n in range(number)]
    return [(round(home[0] + out * math.cos(t)), round(home[1] + out * math.sin(t))) for t in turns]


class _EstateSpatialIndex:
    """O(E) spatial bucket index over own estate building tiles.

    Reduces `at_hers` / `raiding` / `_sortie` hostile-vs-estate checks from O(H * E)
    to O(H + E) with exact Chebyshev (`<= CLASH`) and Euclidean (`<= far`) parity.
    """

    __slots__ = ("_buckets", "_cell_size", "empty")

    def __init__(self, estate):
        pts = [tuple(mine) for mine in estate] if estate else []
        self.empty = not pts
        cell_size = max(1, CLASH)
        self._cell_size = cell_size
        if self.empty:
            self._buckets = {}
            return
        buckets: dict[tuple[int, int], list[tuple[int, int]]] = {}
        for mx, my in pts:
            buckets.setdefault((mx // cell_size, my // cell_size), []).append((mx, my))
        self._buckets = buckets

    def hit_by(self, at, far_reach=0):
        if self.empty:
            return False
        ax, ay = at[0], at[1]
        cell_size = self._cell_size
        bx = ax // cell_size
        by = ay // cell_size
        buckets = self._buckets
        clash = CLASH
        for gx in range(bx - 1, bx + 2):
            for gy in range(by - 1, by + 2):
                pts = buckets.get((gx, gy))
                if pts is None:
                    continue
                for mx, my in pts:
                    if abs(ax - mx) <= clash and abs(ay - my) <= clash:
                        return True
        if far_reach and far_reach > clash:
            r_sq = far_reach * far_reach
            span = math.ceil(far_reach / cell_size)
            for gx in range(bx - span, bx + span + 1):
                for gy in range(by - span, by + span + 1):
                    pts = buckets.get((gx, gy))
                    if pts is None:
                        continue
                    for mx, my in pts:
                        dx = ax - mx
                        dy = ay - my
                        if dx * dx + dy * dy <= r_sq:
                            return True
        return False


def at_hers(band, estate, *, _estate_index=None):
    """Whether one of the band does harm to a building of hers from where he stands: he is within CLASH tiles of it, or shoots as far
    (situation: "far"). `estate`: the tiles of her buildings."""
    if not estate:
        return False
    tiles = band["tiles"]
    if not tiles:
        return False
    far = band.get("far", {})
    if _estate_index is None:
        if len(tiles) * len(estate) >= 64:
            _estate_index = _EstateSpatialIndex(estate)
        else:
            return any(
                distance(at, mine) <= CLASH or math.dist(at, mine) <= far.get(nr, 0)
                for nr, at in tiles.items()
                for mine in estate
            )
    hit_by = _estate_index.hit_by
    for nr, at in tiles.items():
        if hit_by(at, far.get(nr, 0)):
            return True
    return False


def raiding(s):
    """The bands of her enemies at her buildings away from her keep, whatever they are."""
    estate = s.get("estate") or ()
    if not estate:
        return []
    bands = s.get("bands") or ()
    if not bands:
        return []
    idx = _EstateSpatialIndex(estate)
    return [b for b in bands if not b["at_her_keep"] and at_hers(b, estate, _estate_index=idx)]


def hunted(s):
    """(the tile, the enemy, how many of them) when assassins nobody sees tear her houses down, or None. Whose they are nobody
    sees either: of him she knows most of, and when she has seen none yet, of the nearest enemy who has or had a mercenary post
    (`s["posts"]`), which everybody sees. When none ever had one, it is something else."""
    at, enemy = s.get("struck_unseen"), guard.can_come(s)[0]
    if not at:
        return None
    if enemy is None:
        keeps = [e for e in s["enemies"] if e in s["keeps"] and e in s.get("posts", ())]
        enemy = min(keeps, key=lambda e: (distance(at[0], s["keeps"][e]), e), default=None)
    return (at[0], enemy, at[1]) if enemy is not None else None


class Council:
    """What each of her fighters was last told, and who is out. decide() gives the new orders for a picture; each order
    carries the "mode" of the thing it belongs to, and `mode` names the most urgent of them. `learnt`: what the storms of
    her earlier matches cost against what she had reckoned (aims.Aims.learn), one list for the councils of all her places."""

    def __init__(self, learnt=None):
        self.mode = "guard"
        self.playing = {"guard"}  # everything her fighters do at this picture (MODES)
        self.given = {}  # unit -> (verb, where or whom) of its last order
        self.stood = {}  # unit -> the tile it stood at when it last got an order
        # unit -> [at which picture it last got one, the tile the game took for it, how many times it was the same as before]
        self.told = {}
        self.pictures = 0  # how many she has seen
        self.melee = ()  # her men who fight hand to hand, as the last picture showed them
        self.helpers = None  # the units sent to an ally: {"goal": ("help", place), "units": [...], "arrived": bool}
        self.prey = {}  # place whose keep is threatened -> the enemy fighter attacked there now
        self.marks = {}  # her man at home -> the enemy fighter at her keep he goes at (_spread)
        # enemy unit -> (the tick of her last order to attack it, that order's place in the bridge's queue)
        self.struck = {}
        self.out_of_reach = {}  # enemy fighters her men were sent at and did not get to -> the tile they stand at
        self.raids = raid.Raids()  # her slaves: which house each of them goes at
        self.strikes = strike.Strikes(learnt)  # her assassins: who is out, and what each goes at
        # her men out against each band at her buildings: {"units": [...], "foe": the fighter they are at, "band": its units} (_sortie)
        self.outings = []
        # her men out at her houses, for assassins nobody sees: {"units": [...], "tile": where, "enemy": whose} (_hunt)
        self.hunt = None
        self.sally = None  # the tile her shooters have gone out to (_sally)
        self.escort = escort.Escort()  # her shooters who go along with a strike
        self.riders = riders.Riders()  # her mounted archers
        self.lookouts = lookout.Lookouts()  # her assassins at home: where each of them waits
        self.scouts = lookout.Lookouts(1)  # and her slaves without a raid
        self.ring = {}  # shooter at home -> his tile in the ring around her keep (_ring)
        self.ring_tiles, self.ringed = (
            [],
            None,
        )  # its tiles, and (how many, their reach, when) they were looked for
        self.diggers = set()  # her slaves at the moat (_dig)
        self.defending = set()  # her slaves who go at an enemy at home (_tasks)
        self.by_lord = (
            set()
        )  # the swordsmen who stay beside her lord whatever else there is (_beside_lord)
        self.post = None  # the tile her lord stood on when they were told where to stand
        # man of hers who is led home around what would hit him -> (the tile he was sent to, the tiles of his way, those on which he turns) (_lead_home)
        self.led = {}
        self._pending_lead_home = {}  # unit -> defer age for distinct-goal budget in _lead_home
        self.lord_out = False  # whether her lord has been sent down from his keep (_lord)
        self.trouble = []  # what went wrong in a part of her army at this picture: [(which part, what)] (_part)

    def _part(self, name, decide, s):
        """What her strikes or her raids decide. A part in which something goes wrong gives no orders at this picture, and her
        starter says so: her defence does not wait for it. An enemy who was beaten while her assassins stood in his
        castle had taken every order from all her fighters (the eleventh checker's R1, 26.12.2026)."""
        try:
            return decide(s)
        except Exception as error:  # whatever it is: it must not cost her the defence
            self.trouble.append((name, "%s: %s" % (type(error).__name__, error)))
            return []

    def decide(self, s):
        """The new orders for this picture. Without the list of units she changes nothing and forgets nothing."""
        self.strikes.told()
        if s["blind"] or s["home"] is None:
            return []
        melee, ranged, raiders = (s["army"][part] for part in ("melee", "ranged", "raiders"))
        self.melee = tuple(melee)
        mine = melee + ranged + raiders
        if s.get("lord_unit"):
            mine = [*mine, s["lord_unit"]["nr"]]
        self.given = {nr: aim for nr, aim in self.given.items() if nr in mine}
        self.stood = {nr: tile for nr, tile in self.stood.items() if nr in self.given}
        self.told = {nr: told for nr, told in self.told.items() if nr in self.given}
        self.pictures += 1
        self._bury(melee)
        self._weed(s)
        self.trouble = []
        s = dict(s, posted=self.afield())
        # whether everybody is needed at her keep: her strikes wait for that, and for no less (strike.py, _set_off)
        self._beside_lord(s)
        self.held = s["me"] in s["threats"] and self._lord_in_danger(s)
        striking = self._part("strike", self._strike, s)
        out = self.strikes.out
        if out:
            # who is on a strike has nothing to do with what follows: her defence and her guard at home
            melee = [nr for nr in melee if nr not in out]
            s = dict(s, army=dict(s["army"], melee=melee))
        plan = self._tasks(s)
        used = {nr for units, _order in plan for nr in units}
        rest = [nr for nr in melee if nr not in used]
        gather = beside(s["home"])
        # her assassins wait out where her farms are, whether a strike is planned or not
        idle = [nr for nr in rest if s["kinds"].get(nr) == ASSASSIN]
        for tile, men in self._pairs(self.lookouts.told(s, idle, not self._stalked(s))):
            plan.append((men, self._order(s, "guard", "move", tile, "watches_farms", s["me"])))
        rest = [nr for nr in rest if nr not in self.lookouts.at]
        # her assassins at home wait for the others the next strike takes, everybody else guards her keep
        enemy = self.strikes.waits_against()
        told = set(self.strikes.waits(s)) if enemy is not None else set()
        waiting = [nr for nr in rest if nr in told]
        spades = [nr for nr in self.strikes.spades if nr in raiders and enemy is not None]
        if waiting or spades:
            why = "gather_for_strike"
            plan.append((waiting + spades, self._order(s, "guard", "guard", gather, why, enemy)))
        rest = [nr for nr in rest if nr not in told]
        by_lord = [nr for nr in rest if nr in self.by_lord]
        if by_lord:
            whom = s["lord_guard"][0]
            plan.append((by_lord, self._order(s, "guard", "move", self.post, "guards_lord", whom)))
        rest = [nr for nr in rest if nr not in self.by_lord]
        plan.append((rest, self._order(s, "guard", "guard", gather, "guard_home", s["me"])))
        on_keep = [nr for nr in ranged if nr not in used]
        plan += self._part(
            "strike",
            lambda seen: self._cover(seen, [nr for nr in on_keep if nr not in self.riders.out]),
            s,
        )
        on_keep = [nr for nr in on_keep if nr not in self.escort.out]
        plan += self._part("riders", lambda seen: self._ride(seen, on_keep), s)
        on_keep = [nr for nr in on_keep if nr not in self.riders.out]
        for tile, men in self._pairs(self._ring(s, on_keep)):
            plan.append((men, self._order(s, "guard", "move", tile, "rings_home", s["me"])))
        on_keep = [nr for nr in on_keep if nr not in self.ring]
        plan.append((on_keep, self._order(s, "guard", "guard", s["home"], "guard_home", s["me"])))
        digging = self._part("moat", self._dig, s)
        plan += striking + self._part("raid", self._raid, self.without_diggers(s)) + digging
        self.playing = {order["mode"] for units, order in plan if units} or {"guard"}
        self.mode = min(self.playing, key=RANK.index)
        orders, everybody = [], s
        hers = self._part("lord", lambda seen: self._lord(seen, plan), s)
        if hers:
            lord = s["lord_unit"]
            idle = [*s["idle"], lord["nr"]] if lord.get("idle") else s["idle"]
            tiles = {**s["positions"], lord["nr"]: (lord["x"], lord["y"])}
            s = dict(s, positions=tiles, idle=idle)
        for units, order in self._sent_out(s, plan) + hers:
            aim = (order["verb"], order[AIM[order["verb"]]])
            new = [nr for nr in units if self.given.get(nr) != aim or self._stalled(s, nr, aim)]
            if not new:
                continue
            for nr in new:
                times = self.told[nr][2] + 1 if self.given.get(nr) == aim and nr in self.told else 0
                self.told[nr] = [self.pictures, None, times]
            self.given.update(dict.fromkeys(new, aim))
            self.stood.update({nr: s["positions"][nr] for nr in new})
            if order["verb"] == "attack":
                self.struck[order["target"]] = (s["tick"], 1)
            orders.append(dict(order, units=new))
        news = {nr for order in orders for nr in order["units"]}
        self._part("way home", lambda seen: self._lead_home(seen, news), everybody)
        return orders

    def _lord(self, s, plan):
        """What her own lord does: he goes himself at an enemy at her keep whom nobody of hers goes at (`plan`), and at a lord there in any
        case, as long as he surely wins alone against everybody who stands there or comes. Surely: even when it costs him as
        much more than reckoned as her storms did in the worst case (aims.LUCK), he has at least half of his health left - when he falls
        the match is lost. That is reckoned anew at every look: when it does not hold any more, or nobody is left, he goes
        back to his keep. Until 30.12.2026 he never left it: he stood above while a lord with hardly any health left
        tore down what was around him. Whether that is worth more than to stay is not reckoned."""
        lord, home = s.get("lord_unit"), s["home"]
        if not lord:
            return []
        nr, at = lord["nr"], (lord["x"], lord["y"])
        there = {unit["nr"]: unit for unit in self._targets(s["threats"].get(s["me"], ()))}
        taken = {order["target"] for units, order in plan if units and order["verb"] == "attack"}
        foes = [
            foe
            for foe, unit in there.items()
            if unit["type"] in FIGHT["health"] and (unit["type"] == LORD or foe not in taken)
        ]
        if foes and self._lord_wins(s, lord, at):
            before = self.given.get(nr, ("", None))[1]

            def first(foe):
                tile = there[foe]["x"], there[foe]["y"]
                return there[foe]["type"] != LORD, foe != before, distance(tile, at), foe

            foe = min(foes, key=first)
            self.lord_out = True
            order = self._order(s, "defend", "attack", foe, "lord_fights", there[foe]["owner"])
            return [([nr], dict(order, lord=True))]
        away = distance(at, home)
        if away > LORD_AT_HOME or (self.lord_out and away > KEEP_TILES):
            order = self._order(s, "guard", "guard", home, "lord_returns", s["me"])
            return [
                ([nr], dict(order, first=True))
            ]  # like a click: only that takes him out of a fight
        self.lord_out = False
        self.given.pop(nr, None)
        return []

    def _lord_wins(self, s, lord, at):
        """Whether her lord has at least half of his health left after a fight alone against all at her keep, even when it goes badly."""
        his, tiles, health = self._at_her_keep(s), s.get("hostile", {}), lord["health"]
        far = min((distance(tiles[foe], at) for foe in his if foe in tiles), default=None)
        owners = {unit["nr"]: unit["owner"] for unit in s["threats"].get(s["me"], ())}
        known, full = s.get("lords_health", {}), FIGHT["health"][LORD]
        lords = [known.get(owners.get(foe), full) for foe, kind in his.items() if kind == LORD]
        left = battle.lord_left(health, collections.Counter(his.values()), FIGHT, far, lords)
        return left > 0 and health - strike.aims.LUCK[-1] * (health - left) >= LORD_KEEPS * full

    def _lead_home(self, s, news):
        """Whoever is sent home, or to where he waits at her farms, does not walk into a fire or straight along under arrows: her
        quick hand leads him on the way that costs him least, with a turn every other tile while they shoot at him
        (cover.Scene.home, weave.py), and takes him out of a fight that holds him there. This holds for every kind of hers alike.
        Who goes at somebody has his way from strike.py, raid.py or escort.py. Until 30.12.2026 only assassins on a strike had
        it: her slaves went straight back from every raid. And the game finds a way around the fires once, when it hears the
        order: of the men sent home from a fallen lord some walked into ground that had caught fire since, and two stood at blows
        in it for 250 ticks (belege/2026-12-30_partie-umkehren, im_feuer_wer.txt). `news`: who has got a new order at this look."""
        known, self.led, scene = self.led, {}, s.get("scene")
        if scene is None:
            return []
        busy = self.strikes.out | set(self.raids.goals) | set(self.escort.out) | self.riders.out
        is_default_way_home = self._way_home is Council._way_home
        scene_obj = None
        scene_loaded = False
        pending_new = []
        active_candidates = set()
        reconsider = set(news) | set(self._pending_lead_home)
        for nr, (verb, goal) in self.given.items():
            here = s["positions"].get(nr)
            if verb not in ("guard", "move") or nr in busy or here is None:
                continue
            if distance(here, goal) <= ARRIVED:
                continue
            active_candidates.add(nr)
            way = known[nr] if nr in known and known[nr][0] == goal else None
            if not scene_loaded:
                scene_obj = scene()
                scene_loaded = True
            here_t = tuple(here)
            if not is_default_way_home:
                computed = self._way_home(
                    scene_obj, s["kinds"].get(nr), here_t, goal, nr, way, nr in news
                )
                if computed:
                    self.led[nr] = computed
                continue
            if scene_obj is None:
                continue
            if way:
                near = min(range(len(way[1])), key=lambda n: distance(way[1][n], here_t))
                if not any(map(scene_obj.burns, way[1][near:])):
                    self.led[nr] = way
                    self._pending_lead_home.pop(nr, None)
                    continue
            kind = s["kinds"].get(nr)
            danger = scene_obj if kind == ASSASSIN else scene_obj.seen_by_all()
            fire = scene_obj.fire_near(here_t, strike.THERE)
            in_harm = bool(fire or danger.harm(here_t))
            is_new = nr in reconsider
            if not (way or in_harm or is_new):
                continue
            defer_age = self._pending_lead_home.get(nr, 0)
            pending_new.append(
                (0 if in_harm else 1, -defer_age, nr, kind, here_t, goal, way, is_new, in_harm)
            )
        if not is_default_way_home:
            return []
        for stale in list(self._pending_lead_home):
            if stale not in active_candidates:
                del self._pending_lead_home[stale]
        pending_new.sort(
            key=lambda item: (
                item[0],
                item[1],
                -_UNIT_VALUE.get(item[3], 50),
                distance(item[4], item[5]),
                item[2],
            )
        )
        searched_goals = set()
        non_harm_new_goals = 0
        harm_new_goals = 0
        weave_calls = 0
        weave_cache = {}
        for _prio, _neg_age, nr, kind, here_t, goal, way, is_new, in_harm in pending_new:
            goal_t = tuple(goal)
            goal_key = (goal_t, kind == ASSASSIN)
            if not in_harm and goal_key not in searched_goals:
                if (
                    len(searched_goals) >= _LEAD_HOME_MAX_NEW_GOALS
                    and non_harm_new_goals >= _LEAD_HOME_MIN_NON_HARM_GOALS
                ):
                    self._pending_lead_home[nr] = self._pending_lead_home.get(nr, 0) + 1
                    if way:
                        self.led[nr] = way
                    continue
                non_harm_new_goals += 1
            elif in_harm and goal_key not in searched_goals:
                if harm_new_goals >= _LEAD_HOME_MAX_HARM_NEW_GOALS:
                    self._pending_lead_home[nr] = self._pending_lead_home.get(nr, 0) + 1
                    fast_way = self._fast_safe_step_retreat(scene_obj, kind, here_t, goal)
                    if fast_way is not None:
                        self.led[nr] = fast_way
                    elif way:
                        self.led[nr] = way
                    continue
                harm_new_goals += 1
            searched_goals.add(goal_key)
            allow_weave = weave_calls < _LEAD_HOME_MAX_WEAVE_CALLS
            computed, did_weave = self._way_home(
                scene_obj,
                kind,
                here_t,
                goal,
                nr,
                way,
                is_new,
                allow_weave=allow_weave,
                weave_cache=weave_cache,
                _report_weave=True,
            )
            if did_weave:
                weave_calls += 1
            self._pending_lead_home.pop(nr, None)
            if computed:
                self.led[nr] = computed
        return []

    @staticmethod
    def _fast_safe_retreat_stations(scene, danger, tiles):
        """O(len(tiles)) non-burning waypoint sampler when per-look `weave.corners` budget is full."""
        if len(tiles) < 2:
            return tuple(tiles)
        out = []
        stride = max(4, min(12, strike.cover.STAGE))
        last_idx = len(tiles) - 1
        first_safe = None
        for idx in range(1, min(last_idx + 1, stride + 1)):
            pt = tiles[idx]
            if not scene.burns(pt) and not danger.harm(pt):
                first_safe = idx
                break
        if first_safe is not None:
            out.append(tiles[first_safe])
            cursor = first_safe + stride
        else:
            cursor = min(last_idx, stride)
        while cursor < last_idx:
            pt = tiles[cursor]
            if not scene.burns(pt):
                out.append(pt)
            cursor += stride
        if not out or out[-1] != tiles[last_idx]:
            out.append(tiles[last_idx])
        return tuple(out)

    @staticmethod
    def _fast_safe_step_retreat(scene, kind, here, goal):
        """O(1) greedy safe-step retreat for overflow endangered units so zero units freeze."""
        danger = scene if kind == ASSASSIN else scene.seen_by_all()
        ways_mod = strike.cover.ways
        steps_tbl = strike.cover.STEPS
        road = getattr(scene, "map", None)
        link = getattr(road, "link", None) if road is not None else None
        heat = getattr(scene, "heat", None) or {}
        gx, gy = int(goal[0]), int(goal[1])
        cur = tuple(here)
        cur_cell = ways_mod.cell(cur)
        harm_at = scene._harm if kind == ASSASSIN else danger.at
        tiles = [cur]
        visited = {cur_cell}
        wide = ways_mod.WIDE
        for _ in range(8):
            cx, cy = cur
            if max(abs(cx - gx), abs(cy - gy)) <= ARRIVED:
                break
            best_cell = None
            best_pt = None
            best_score = None
            if link is not None and 0 <= cur_cell < len(link):
                offs = steps_tbl[link[cur_cell]]
            else:
                offs = ways_mod.OFF
            for off in offs:
                nc = cur_cell + off
                if nc in visited:
                    continue
                ny, nx = divmod(nc, wide)
                nx -= 2
                ny -= 2
                if link is None and not ways_mod.on_map((nx, ny)):
                    continue
                burn_pen = 1 if heat.get(nc, 0.0) > 0.0 else 0
                harm_pen = harm_at(nc)
                dx = nx - gx
                dy = ny - gy
                d_goal = dx if dx >= 0 else -dx
                ady = dy if dy >= 0 else -dy
                if ady > d_goal:
                    d_goal = ady
                sc = (burn_pen, harm_pen, d_goal, nc)
                if best_score is None or sc < best_score:
                    best_score = sc
                    best_cell = nc
                    best_pt = (nx, ny)
            if best_cell is None:
                break
            visited.add(best_cell)
            tiles.append(best_pt)
            cur = best_pt
            cur_cell = best_cell
            if best_score[0] == 0 and best_score[1] == 0.0 and len(tiles) >= 4:
                break
        if len(tiles) < 2:
            return None
        return goal, tiles, (tiles[-1],)

    @staticmethod
    def _way_home(
        scene,
        kind,
        here,
        goal,
        nr,
        way,
        new,
        *,
        allow_weave=True,
        weave_cache=None,
        _report_weave=False,
    ):
        """(`goal`, the tiles of his way there, those on which he turns) for this man, None when he needs nobody to lead him. `way`: the
        one he is led on already. He keeps it until it burns somewhere ahead of him."""

        def _ret(val, did_w=False):
            return (val, did_w) if _report_weave else val

        if way:
            near = min(range(len(way[1])), key=lambda n: distance(way[1][n], here))
            if not any(map(scene.burns, way[1][near:])):
                return _ret(way, False)
        danger = scene if kind == ASSASSIN else scene.seen_by_all()
        fire = scene.fire_near(here, strike.THERE)
        in_harm = bool(way or fire or danger.harm(here))
        if not (in_harm or new):
            return _ret(None, False)
        game = None
        if not in_harm:
            game = scene.way(kind, here, tuple(goal))
            if game is not None and not any(map(danger.harm, game.tiles)):
                return _ret(None, False)
        tiles = scene.home(here, goal, strike.PRICE, None if kind == ASSASSIN else danger.at)
        if len(tiles) < 2:
            return _ret(None, False)
        has_harm = any(map(danger.harm, tiles))
        if not in_harm and game is None and not has_harm:
            return _ret(None, False)
        if not has_harm:
            return _ret(
                (goal, tiles, tuple(scene.stations(tiles, strike.PRICE, strike.cover.STAGE))),
                False,
            )
        side = 1 if nr % 2 else -1
        wkey = (tuple(here), tuple(goal), kind == ASSASSIN, side)
        if weave_cache is not None and wkey in weave_cache:
            turns = weave_cache[wkey]
            return _ret(
                (
                    goal,
                    tiles,
                    tuple(turns or Council._fast_safe_retreat_stations(scene, danger, tiles)),
                ),
                False,
            )
        if allow_weave:
            turns = weave.corners(danger, tiles, side)
            if weave_cache is not None:
                weave_cache[wkey] = turns
            return _ret(
                (
                    goal,
                    tiles,
                    tuple(turns or scene.stations(tiles, strike.PRICE, strike.cover.STAGE)),
                ),
                True,
            )
        return _ret((goal, tiles, Council._fast_safe_retreat_stations(scene, danger, tiles)), False)

    def afield(self):
        """Her men who are out at her own houses: who waits there (lookout.py), and who is at somebody there (_sortie, _hunt). They
        count as men at home."""
        out = {nr for outing in self.outings for nr in outing["units"]}
        return {*self.lookouts.at, *self.scouts.at, *out, *(self.hunt or {}).get("units", ())}

    def _ring(self, s, men):
        """{shooter: his tile} for her shooters at home who have nothing else to do: around her keep (ring). {}: they stay on it, for
        somebody is on his way there, or she does not know the ground yet (`s["ground"]`, her starter's: for each tile the one
        beside it where a man can stand and get to, or None). No tile that an enemy shooter reaches, nor the way to it."""
        ground = s.get("ground")
        if not men or ground is None or self._comes(s):
            self.ring = {}
            return self.ring
        now = len(men), s.get("reach", 0)
        if (
            self.ringed is None
            or self.ringed[:2] != now
            or not 0 <= s["tick"] - self.ringed[2] < lookout.ANEW
        ):
            self.ringed = *now, s["tick"]
            self.ring_tiles = [tile for tile in ground(ring(s["home"], *now)) if tile is not None]
        shooters = s.get("shooters", ())
        safe = [t for t in self.ring_tiles if not watch.exposed(s["home"], t, shooters)[0]]
        self.ring = lookout.share(safe, men, s["positions"], self.ring)
        return self.ring

    def _stalked(self, s):
        """Whether those who wait do so out at her farms: they are there for whoever comes to them, of whatever kind, and see who is
        hidden - while no army is on its way to her keep. Until 29.12.2026 only where an enemy can have assassins."""
        return not self._comes(s)

    @staticmethod
    def _pairs(at):
        """[(the tile, who waits there)]."""
        return [
            (tile, sorted(nr for nr in at if at[nr] == tile)) for tile in sorted({*at.values()})
        ]

    def _sent_out(self, s, plan):
        """The plan with an order at a house of that enemy in the place of an order to walk, for whoever has to hear one first: a
        man who has not been sent at an enemy since he was raised - the game would lead him home again from the tile before
        the castle where he waits for the others (situation.py, RALLYING) -, and a slave who has come to a stop or strolls
        already: told to walk on he takes 16 ticks for a tile, sent at a house 12, and so he goes on when he is told to walk
        at the next picture (DD-Berichte/SAI/belege/2026-12-26_raubzug/heimweg_zustand.txt, schlendern.txt). In probe 18
        of 27.12.2026 five of the six slaves of a raid had two or three tiles to go when they were told to: they strolled
        all the way, and the sixth ran on alone and fell alone. A slave who stands where he stood after he was sent at a house
        walks as he is told: he gets to none of the tiles the game tries around that house, and then it leaves him where he is
        (READ, 0x00527C80 and 0x004A75B0).
        Not so her assassins on a strike. As long as they have not heard such an order they run, 12 ticks for a tile instead of 16,
        and after it never again: their orders to walk are marked as `runs`, and the bridge keeps them where they are to wait
        (hands.order). In probe 22 of 27.12.2026 they heard it at the place where they waited, walked from there, and struck
        the lord 880 and 1,026 ticks after the order to storm his castle."""
        slaves, unsent, out = s["army"]["raiders"], s.get("unsent", ()), self.strikes.out
        afield = out | {*self.lookouts.at, *self.scouts.at}
        found, first = [], {}

        def strolls(nr, to):
            here = s["positions"][nr]
            if nr not in slaves or distance(here, to) <= ARRIVED or self._in_vain(s, nr):
                return False
            left = distance(here, s.get("goes", {}).get(nr, to))
            return nr in s["idle"] or nr in s.get("strolls", ()) or left <= SOON

        for units, order in plan:
            enemy, his = order["because"]["place"], {}
            if order["verb"] == "move":
                his = {
                    nr: house
                    for nr, house in (s.get("houses") or {}).items()
                    if house.owner == enemy and house.kind != raid.CAMP
                }
            goes = [
                nr
                for nr in units
                if his and nr not in out and (nr in unsent or strolls(nr, order["to"]))
            ]
            if goes:
                house = min(his, key=lambda nr, to=order["to"]: (distance(his[nr].corner, to), nr))
                verb = "burn" if goes[0] in slaves else "raze"
                # one order for all of them, whatever tile each of them goes to
                key = order["mode"], verb, enemy
                if key not in first:
                    first[key] = [], self._order(s, order["mode"], verb, house, "sets_out", enemy)
                    found.append(first[key])
                first[key][0].extend(goes)
            runs = [nr for nr in units if order["verb"] == "move" and nr in afield and nr in unsent]
            if runs:
                found.append((runs, dict(order, runs=True)))
            rest = [nr for nr in units if nr not in goes and nr not in runs]
            # a shooter the game still counts as a recruit hears it as the game's own move command (hands.order, "first"): it
            # would lead him back to the post from wherever another order brings him. Two of them stood there from tick 2,400
            # to 13,277 of a match of 29.12.2026 (DD-Berichte/SAI/belege/2026-12-29_partie-1725/wer_tut_was.txt)
            new = [
                nr
                for nr in rest
                if order["verb"] in ("guard", "move") and nr in s.get("recruits", ())
            ]
            if new:
                found.append((new, dict(order, first=True)))
                rest = [nr for nr in rest if nr not in new]
            if rest:
                found.append((rest, order))
        return found

    def _in_vain(self, s, nr):
        """Whether he has been sent at a house already and stands where he stood."""
        aim = self.given.get(nr, ("",))
        stays = s["positions"][nr] == self.stood.get(nr)
        return aim[0] == "burn" and stays and self._lost(s, nr, *aim)

    def goals(self):
        """{man: (verb, whom or which house, whether he goes past whoever stands in his way, the tile he runs to or None)} for
        everybody whose last order sends him at an enemy or at a house. Her assassins on a strike and her slaves have their goal
        behind the enemy's men; who defends her keep fights whom he meets, and goes on when that one has fallen. Who runs to a
        lord has only been told where that one stands: her quick hand tells him in time that he is to strike."""
        found = {
            nr: (verb, aim, verb != "attack" or nr in self.strikes.out, None)
            for nr, (verb, aim) in self.given.items()
            if AIM[verb] in ("target", "building")
        }
        for nr, tile in self.strikes.charges.items():
            if self.given.get(nr) == ("move", tile):
                found[nr] = "attack", self.strikes.goal[nr][1], True, tile
        return found

    def stays(self):
        """{unit: tile} of her men who fight hand to hand and have been told last to go to a tile, the one the game took for it: they walk
        there, or wait on it. Together they are worth more than one here and one there. Her shooters stand better apart, and
        who guards at home is in his place anywhere around her keep."""
        found = {}
        for nr in self.melee:
            verb, goal = self.given.get(nr, ("", None))
            # who runs at a lord hears from it that he is to strike (goals)
            if verb == "move" and nr not in self.strikes.charges and nr not in self.weaves():
                found[nr] = tuple(self.told.get(nr, (0, None))[1] or goal)
        return found

    def weaves(self):
        """{unit: the tiles on which he turns} of her men who leave under fire (strike.Strikes._weave), and of those who go home from
        anywhere else (_lead_home)."""
        both = [*self.led.items(), *self.strikes.weaves.items()]
        return {nr: way[-1] for nr, way in both if way[-1]}

    def taken(self, units, tile):
        """Her starter tells at which tile the game lets these come to a stand: it is not always the one they were sent to."""
        for nr in units:
            if nr in self.told:
                self.told[nr][1] = tile

    def queued(self, target, place):
        """Her starter tells where the order to attack `target` stands in the bridge's queue: 1 - it goes out next."""
        if target in self.struck:
            self.struck[target] = (self.struck[target][0], max(1, place))

    def _weed(self, s):
        """Take an enemy out of her reckoning when the men she sent at him still stand where they got that order, with
        nothing to do, after the game has had the order: they cannot get at him. He comes back into it as soon as he
        stands at another tile, or has been away."""
        hostile = s["hostile"]
        self.out_of_reach = {
            nr: tile for nr, tile in self.out_of_reach.items() if hostile.get(nr) == tile
        }
        for target, (since, place) in list(self.struck.items()):
            sent = [nr for nr, aim in self.given.items() if aim == ("attack", target)]
            if not sent:
                del self.struck[target]
                continue
            unmoved = all(
                nr in s["idle"] and s["positions"][nr] == self.stood.get(nr) for nr in sent
            )
            if unmoved and target in hostile and s["tick"] - since >= QUEUE_STEP * place:
                self.out_of_reach[target] = hostile[target]

    def _stalled(self, s, nr, aim):
        """True for a unit that is to hear its order once more: it did not hear it (_lost), or it stands with nothing to do,
        short of what it was sent for, at another tile than the one at which it last got its order. A unit that guards at
        home is in its place anywhere around her keep."""
        if nr in self.led and self.led[nr][0] == aim[1]:
            return False  # her quick hand leads him, and tells him again wherever he stands (hands.Press.lead_out)
        if self._lost(s, nr, *aim):
            return True
        here = s["positions"][nr]
        if nr not in s["idle"] or here == self.stood.get(nr):
            return False
        verb, goal = aim
        if verb == "guard" and goal == s["home"]:
            # her shooters stand on the keep, not somewhere near it: two of her eight archers stood at the mercenary
            # post to the end of team probe 19 (25.12.2026) - their order had come while they were still walking
            # there as recruits, and was lost
            return distance(here, goal) > KEEP_TILES
        if verb == "guard":
            slave = nr in s["army"]["raiders"]
            return distance(here, s["home"]) > (raid.WAITING if slave else HOME_RADIUS)
        if verb == "move" and nr in self.strikes.out:
            # those on a strike stand together on one tile, not beside it: from there all of them have the same way
            return here != (self.told.get(nr, (0, None))[1] or goal)
        return verb in ("attack", "burn", "raze") or distance(here, goal) > ARRIVED

    def _lost(self, s, nr, verb, goal):
        """Whether the game has not carried out the last order of this unit, as 8 of 100 orders to walk and 4 of 100 at a house
        in the matches of 26.12.2026 (DD-Berichte/SAI/belege/2026-12-26_raubzug/befehle_verloren.txt): it walks to another
        tile, or it stands with nothing to do though it was sent at something. When it was the same order before, it
        gets twice as long to begin."""
        since, tile, times = self.told.get(nr, (self.pictures, None, 0))
        if self.pictures - since < UNHEARD * 2**times:
            return False
        if verb in ("guard", "move") and nr in s.get("recruits", ()):
            return True  # he was no recruit yet when he heard it, and is one now
        if verb == "guard":
            return False
        if verb in ("dig", "fill"):
            return nr in s["at_ease"]
        if verb == "move":
            goes = s.get("goes", {}).get(nr)
            return goes is not None and distance(goes, tile or goal) > TAKEN
        if nr in s["army"]["ranged"]:
            return False  # who shoots stands
        return nr in s["idle"] or nr in s.get("unsent", ())

    def forget(self, units):
        """These units did not get the order decide() named for them: the next picture names it again."""
        for nr in units:
            for his in (self.given, self.stood):
                his.pop(nr, None)

    def _tasks(self, s):
        """[(units, order)] for everything that takes the melee units at home, the most urgent first: the defence of her
        keep, enemies at her buildings, help for an ally. Each takes what it needs; what one has taken the next does not
        get. Against fighters at her keep who threaten her lord (_lord_in_danger) everybody at home goes, and the nearest of
        those who are on their way to an ally come back; against others only as many as it takes (_answer: one slave
        within 40 tiles of her keep had taken 16 to 22 of her 24 men in team probes 21 and 22, the third checker's P7, 25.12.2026).
        Whoever has nothing else to do is there for all of it, her slaves too (_men)."""
        melee, positions, home = s["army"]["melee"], s["positions"], s["home"]
        threats = {place: self._targets(found) for place, found in s["threats"].items()}
        # who rides off from every man of hers keeps nobody from his work (battle.gets_at): her shooters shoot at him from where they are
        threats[s["me"]] = [
            foe
            for foe in threats.get(s["me"], ())
            if any(self._gets_at(s, nr, foe["type"]) for nr in self._men(s) or [None])
        ]
        threats = {place: found for place, found in threats.items() if found}
        self.prey = {place: nr for place, nr in self.prey.items() if place in threats}
        plan, taken, busy = [], set(), False
        self.defending = set()
        if s["me"] not in threats:
            self.marks = {}
        if s["me"] in threats:
            found = threats[s["me"]]
            self._prey(s["me"], found)  # whom _spread begins with
            at_home = [nr for nr in self._men(s) if distance(positions[nr], home) <= HOME_RADIUS]
            # while her lord holds without them, only the men go who cost her least (_answer); the others keep to what they do
            few = [] if self.held else self._answer(s, at_home, found)
            if few:
                taken.update(nr for men, _ in few for nr in men)
                plan += few
            else:
                others = sorted(
                    (nr for nr in melee if nr not in at_home and self._can_turn(s, nr)),
                    key=lambda nr: (distance(positions[nr], home), nr),
                )
                guard = at_home + others[: max(0, len(found) - len(at_home))]
                busy = True
                if guard:
                    taken.update(guard)
                    plan += self._spread(s, guard, found)
        # who stands beside her lord goes only at who comes at her keep
        self._beside_lord(s)
        taken |= self.by_lord
        plan += self._sortie(s, taken, busy)
        plan += self._hunt(s, taken, busy)
        self._drop(taken)
        self.defending = taken & set(s["army"]["raiders"])
        allies = {place: found for place, found in threats.items() if place != s["me"]}
        return plan + self._help(s, allies, taken)

    def _men(self, s):
        """Everybody of hers who goes at an enemy hand to hand and is at nothing that holds him: her melee units, and her slaves who
        neither dig nor are out on a raid. What each of them is worth in a fight her table says, not his kind."""
        held = self.diggers | self.strikes.slaves | set(self.raids.out)
        return s["army"]["melee"] + [
            nr for nr in s["army"]["raiders"] if nr not in held and nr in s["positions"]
        ]

    def _beside_lord(self, s):
        """Who stays beside her lord: as many of her swordsmen at home as he needs (guard.py), those who stand there already first,
        then the nearest. From before the keep they would take 200 ticks to him, and in less than that he falls."""
        wanted, lord = s.get("lord_guard"), s.get("own_lord")
        if not wanted or lord is None:
            self.by_lord, self.post = set(), None
            return
        if self.post is None or distance(self.post, lord[0]) > TAKEN:
            self.post = lord[0]
        at_home = sorted(swordsmen_at_home(s), key=lambda nr: nr not in self.by_lord)
        self.by_lord = set(at_home[: wanted[2]])

    def _hunt(self, s, taken, busy):
        """Her men to where somebody nobody sees tears her houses down: [(units, order)] - the nearest of those at home, until they
        beat so many assassins. They come out of hiding before them (situation.ASSASSIN_SEEN), and then they are a band at
        her buildings like any other (_sortie). Her men stay there until she needs them elsewhere, for whoever came once comes
        again; nobody goes while an army is on its way to her keep, or when too few are free to win."""
        melee, positions = s["army"]["melee"], s["positions"]
        out = [nr for nr in (self.hunt or {}).get("units", ()) if nr in melee and nr not in taken]
        found, before = hunted(s), self.hunt
        self.hunt = None
        if busy or self._comes(s) or not (found or out):
            return []
        tile, enemy, number = found or (before["tile"], before["enemy"], 0)
        free = [nr for nr in melee if nr not in taken and nr not in out and here(s, nr)]
        free.sort(key=lambda nr: (distance(positions[nr], tile), nr))
        squad = self._enough(s, out, free, {ASSASSIN: number})
        if not squad:
            return []
        self.hunt = {"units": squad, "tile": tile, "enemy": enemy}
        taken.update(squad)
        return [(squad, self._order(s, "defend", "move", tile, "unseen_at_home", enemy))]

    def _sortie(self, s, taken, busy):
        """Her men against enemies at her buildings away from her keep: [(units, order)]. Whoever does harm there is met, of every
        kind, by whoever of hers is free, of every kind (_men): Daniel's to have her whole economy safe from any unit (29.12.2026).
        Until then slaves with torches had a rule of their own, and siege engines were nobody's business.
        Daniel wants her to defend where she is attacked (19.10.2026), and on 25.12.2026, watching her castle, he
        missed her archers in it: they had been recruited and stood there. Until then only what stood within 40 tiles of
        her keep was answered, and slaves at her buildings; fighters at a farm or a mine farther out were nobody's
        business, and her archers never left her keep.
        A band (her picture's "bands") is hers to answer when one of them stands within CLASH tiles of a building of hers or
        shoots as far as to one (at_hers), or when a shooter among them reaches her keep from where he stands - and none of them
        stands at her keep: those are her keep's own business. A band on its way to her keep is not gone to meet:
        there everybody and her shooters wait for it, and in the open 6 of her 21 men would be left of a fight that
        leaves 18 at her keep (the seventh checker's U1; team probe 34 lost a host so). Enemies her men could not
        get at before (out_of_reach) are nobody's target. Of several such bands the one nearest to her keep.
        She sends as many as win against everybody who would join in - the band and every enemy
        within CLASH tiles of it - by the reckoning of a fight, and a man for each of the band when so many are free: while one goes
        from slave to slave the others burn her farms. The men at home who stand nearest to it, all
        at one of its fighters, and they stay at it while the band stands there. Nobody goes when too few are free
        to win, or when who stays behind would not hold her keep against the others who come at her
        (battle.outmatched_at_home): one man after the other is lost for nothing, and her keep stays manned. Nor while
        those others are at least as strong as the band and her lord and her shooters do not hold without her men: the stronger ones get all of her men first - a farm costs
        her 5 wood, a swordsman 80 gold, and with fewer men at her keep more of them fall there.
        Each band gets men, the one nearest to her keep first: until 27.12.2026 only that one did, and in a match against another
        SamurAI single assassins stood at farms on all sides of her keep at once. And whoever goes from farm to farm toward her keep
        is met there as well when so many are free that none of hers falls: what the seventh checker's U1 says of an even fight does
        not hold for two against one.
        Her shooters go out whether her men do or not (_sally).
        Nothing of this while everybody is needed at her keep (`busy`: her lord is threatened, or no squad of hers wins there).
        Not seen in the game yet - how her shooters fare off her keep least of all."""
        estate, home = s.get("estate") or (), s["home"]
        estate_idx = _EstateSpatialIndex(estate) if estate else None
        men, positions = self._men(s), s["positions"]
        found = []
        for band in s.get("bands", ()):
            tiles = {nr: at for nr, at in band["tiles"].items() if nr not in self.out_of_reach}
            if not tiles or band["at_her_keep"]:
                continue
            if at_hers(dict(band, tiles=tiles), estate, _estate_index=estate_idx) or (
                band["reaches_her"] and band["heads_for"] != s["me"]
            ):
                found.append(dict(band, tiles=tiles))
        before, self.outings = self.outings, []
        if busy:
            self.sally = None
            return []
        found.sort(key=lambda b: (math.dist(b["centre"], home), b["owner"], b["units"][0]))
        out = {nr for outing in before for nr in outing["units"]}
        out |= set((self.hunt or {}).get("units", ()))
        free = [nr for nr in men if nr not in taken and (nr in out or here(s, nr))]
        plan, gone = [], []
        for band in found:
            joined = self._joined(s, band)
            others, marching = self._others(s, band)
            # those on their way whom her lord and her shooters beat without any of these men keep nobody at home
            marching = {
                place: his
                for place, his in marching.items()
                if battle.outmatched_at_home(dict(s, approaching_kinds={place: his}), men, FIGHT)
            }
            theirs = [outing for outing in before if {*outing["band"]} & {*band["units"]}]
            at_it = {nr for outing in theirs for nr in outing["units"]}
            stay = [nr for nr in free if nr in at_it and nr not in gone]
            near = [nr for nr in free if nr not in at_it and nr not in gone]
            near.sort(key=lambda nr, to=band["centre"]: (math.dist(positions[nr], to), nr))
            first = (stay or near)[:1]
            far = min(
                (distance(positions[nr], at) for nr in first for at in band["tiles"].values()),
                default=None,
            )
            squad = self._enough(s, stay, near, joined, band["heads_for"] == s["me"], far)
            if not squad or any(not harder(joined, his) for his in marching.values()):
                continue
            more = [nr for nr in [*stay, *near] if nr not in squad]
            each = sorted([*squad, *more[: max(0, len(band["tiles"]) - len(squad))]])
            still = dict(s, approaching_kinds=others)
            squad = next(
                (
                    one
                    for one in (each, squad)
                    if not battle.outmatched_at_home(still, [*gone, *one], FIGHT)
                ),
                None,
            )
            if squad is None:
                continue
            foes = [outing["foe"] for outing in theirs if outing["foe"] in band["tiles"]]
            foes = foes or [
                min(band["tiles"], key=lambda nr: (distance(band["tiles"][nr], home), nr))
            ]
            self.outings.append({"units": squad, "foe": foes[0], "band": band["units"]})
            gone += squad
            order = self._order(s, "defend", "attack", foes[0], "raid_at_home", band["owner"])
            order["because"]["threats"] = len(band["units"])
            plan.append((squad, order))
        taken.update(gone)
        away = [band for band in found if band["heads_for"] != s["me"]]
        if not away or self._comes(s):
            # nobody to go out for, or somebody is on his way to her keep: her shooters stay on it
            self.sally = None
            return plan
        return plan + self._sally(s, away[0])

    @staticmethod
    def _joined(s, band):
        """{kind: how many} of everybody who fights when her men go at this band: the band, and every other enemy near enough to
        join in."""
        kinds_of = s.get("hostile_kinds", {})
        joined = dict(band["kinds"])
        for nr, at in s["hostile"].items():
            near = any(distance(at, tile) <= CLASH for tile in band["tiles"].values())
            if near and nr in kinds_of and nr not in band["units"]:
                joined[kinds_of[nr]] = joined.get(kinds_of[nr], 0) + 1
        return joined

    @staticmethod
    def _others(s, band):
        """({enemy: kinds} who could come at her keep while her men are at this band, the same of those who are on their way there
        now)."""
        others, marching = {}, {}
        for other in s["bands"]:
            if not other["comes"] or other["units"] == band["units"]:
                continue
            on_his_way = other["at_her_keep"] or other["heads_for"] == s["me"]
            for told in (others, marching) if on_his_way else (others,):
                his = told.setdefault(other["owner"], {})
                for kind, number in other["kinds"].items():
                    his[kind] = his.get(kind, 0) + number
        return others, marching

    def _comes(self, s):
        """Whether enemies stand at her keep or are on their way to it whom her men have not gone to meet (_sortie)."""
        met = {nr for outing in self.outings for nr in outing["band"]}
        return any(
            (band["at_her_keep"] or band["heads_for"] == s["me"]) and band["units"][0] not in met
            for band in s.get("bands", ())
        )

    @staticmethod
    def _enough(s, men, free, his, unhurt=False, far=None):
        """`men` and as many of `free`, in that order, as win against these fighters of his by the reckoning of a fight - with
        `unhurt`: as win and lose nobody hand to hand. What his shooters take from them on their way does not count there: they shoot
        at those who wait at home as well, and a few crossbowmen kept 53 of her men at home (replay of a match of 29.12.2026). None
        when not even all of them do."""
        if not battle.fight({}, his, FIGHT)[1]:
            return sorted(men)  # nobody who fights

        def do(number):
            squad = [*men, *free[:number]]
            mine = collections.Counter(s["kinds"].get(nr) for nr in squad)
            if not battle.wins(mine, his, FIGHT, far):
                return False
            return not unhurt or sum(battle.fight(mine, his, FIGHT, 0)[0].values()) >= len(squad)

        number = bisect.bisect_left(range(len(free) + 1), True, key=do)
        return sorted([*men, *free[:number]]) if number <= len(free) else None

    def _sally(self, s, band):
        """Her shooters against a band at her buildings that they do not reach from her keep: [(units, order)] - to a
        tile on the straight line from the band to her keep from which they reach it with SALLY_MARGIN tiles to
        spare, no nearer. They go whether her melee units go out or not: they are paid for, and on her keep they
        would watch her farms burn, as Daniel saw on 25.12.2026. His melee units go for an enemy within CLASH tiles by
        themselves; her shooters stand farther from them than that.
        Only while no enemy shooter reaches that tile or the straight way from her keep to it (watch.exposed, with
        its margin: where units walk they may be shot at, as Daniel put it on 25.12.2026) - a slinger shoots less than
        half as far as her archers, so a band of slingers they may stand off, a band with archers not. It is looked at anew at every picture: a shooter who comes near sends them back - without an order to
        go out they get their guard order again (decide). A band that walks at them does the same: the tile lies
        SALLY_MARGIN inside their reach from the band, so it moves back as the band comes on, and a band they
        reach from her keep finds them on it. And no farther out than HOME_RADIUS: beyond it they would stand where
        nobody of hers stands (the seventh checker's U2: by the first form of this rule they were sent up to 95
        tiles from her keep, with a new order at nearly every view).
        The tile they stand at holds while it still serves - while the band's centre is no nearer to it than
        their reach less twice SALLY_MARGIN, and no farther than their reach less half of it: an archer who gets a
        new tile at every picture walks and never shoots. They go out for a band beyond their reach from her keep,
        and once out they stay out until it is SALLY_MARGIN inside that reach.
        Not seen in the game."""
        reach, ranged, home = s.get("reach", 0), s["army"]["ranged"], s["home"]
        centre = band["centre"]
        far = math.dist(centre, home)
        stays_out = SALLY_MARGIN if self.sally is not None else 0
        if not ranged or reach <= 2 * SALLY_MARGIN or far <= reach - stays_out:
            self.sally = None
            return []
        tile = self.sally
        serves = tile is not None and (
            reach - 2 * SALLY_MARGIN <= math.dist(tile, centre) <= reach - SALLY_MARGIN / 2
        )
        if not serves:
            share = (reach - SALLY_MARGIN) / far
            tile = tuple(round(centre[a] + (home[a] - centre[a]) * share) for a in (0, 1))
        too_far = distance(tile, home) > HOME_RADIUS
        if too_far or watch.exposed(home, tile, s.get("shooters", ()))[0]:
            self.sally = None
            return []
        self.sally = tile
        order = self._order(s, "defend", "move", tile, "raid_at_home", band["owner"])
        order["because"]["threats"] = len(band["units"])
        return [(list(ranged), order)]

    def _bury(self, melee):
        """Her helpers without the men who have fallen (the third checker's P1, 25.12.2026: one dead man among those out
        and an ally in trouble - and every picture ended in a KeyError, with no order for anybody)."""
        if self.helpers:
            alive = set(melee)
            self._stay(nr for nr in self.helpers["units"] if nr in alive)

    def _stay(self, units):
        """These of her helpers are left; without one nobody helps."""
        self.helpers["units"] = list(units)
        if not self.helpers["units"]:
            self.helpers = None

    def _can_turn(self, s, nr):
        """Whether a unit in the field is called home: one on its way to an ally only while it stands nearer to her keep than
        to his - past half the way it would come too late."""
        here, keeps, out = s["positions"][nr], s["keeps"], self.helpers
        if out and nr in out["units"] and out["goal"][1] in keeps:
            return distance(here, s["home"]) < distance(here, keeps[out["goal"][1]])
        return True

    def _drop(self, taken):
        """Units another task has taken leave her helpers."""
        if self.helpers:
            self._stay(nr for nr in self.helpers["units"] if nr not in taken)

    @staticmethod
    def _gets_at(s, nr, foe):
        """Whether this man of hers gets at an enemy of this kind (battle.gets_at). True while the picture does not tell her men's kinds."""
        return battle.gets_at((s.get("kinds") or {}).get(nr, ASSASSIN), foe, FIGHT)

    def _spread(self, s, guard, found):
        """Her men at home against the fighters at her keep: [(units, order)], an order for each enemy who gets men.
        Each of them gets so many of her men as win against one of his kind by the reckoning of a fight - the nearest
        of hers, and the enemy nearest to her keep first: that is where her lord stands. With fewer men than that
        takes the enemies farthest from her keep get nobody - one man who does not win against his enemy is lost for
        nothing: they go to the enemies who have theirs. Men who are left over are dealt out evenly over those. A
        man keeps his enemy while that one stands at her keep: else every picture would send him elsewhere - but
        the men an enemy has beyond what he takes are taken off him when another enemy has too few and nobody is
        free (the sixth checker's T1, 25.12.2026: the first attacker within 40 tiles got all her men, and the ones
        who came after him got nobody until he had fallen - at 18 of 22 attackers nobody went, by her record of
        team probe 38). And a man whose fellows have fallen, so that those who are left do not win against his
        enemy, is free again: he goes where he makes up the number an enemy takes, that enemy first (the seventh
        checker's U17 - at 55 of 129 views of the same record an enemy had some of her men, but too few).
        Until 25.12.2026 all of them went at one enemy, and at the next one a picture later. Her record of the
        assault of team probe 38: up to 23 attackers at her keep, and in 3700 ticks her 17 orders named 5 of them -
        34 swordsmen and 8 archers fell to 24 swordsmen who went at her lord; in team probe 39 two assaults left her
        lord with 6300 of 150000 health."""
        positions, home = s["positions"], s["home"]
        there = {unit["nr"]: (unit["x"], unit["y"]) for unit in found}
        kind = {unit["nr"]: unit["type"] for unit in found}
        # nobody runs after those who ride off from him: each man is dealt among those he gets at
        can = {foe: {nr for nr in guard if self._gets_at(s, nr, kind[foe])} for foe in there}
        order = sorted(
            (foe for foe in there if can[foe]), key=lambda nr: (distance(there[nr], home), nr)
        )
        guard = [nr for nr in guard if any(nr in can[foe] for foe in order)]
        if not guard:
            return []
        choice = {nr: sum(nr in can[foe] for foe in order) for nr in guard}
        before = {nr: foe for nr, foe in self.marks.items() if foe in order and nr in can[foe]}
        takes = {foe: max(1, swordsmen_against({kind[foe]: 1})) for foe in order}
        at = {foe: [nr for nr, his in before.items() if his == foe] for foe in order}
        # whoever has as many of her men as he takes keeps them; everybody else deals anew
        at = {foe: men if len(men) >= takes[foe] else [] for foe, men in at.items()}
        kept = {nr for men in at.values() for nr in men}
        free = [nr for nr in guard if nr not in kept]

        def able(foe, men):
            return [nr for nr in men if nr in can[foe]]

        def give(foe, number):
            # who gets at fewer of them first: the others are needed for those only they get at
            free.sort(
                key=lambda nr: (
                    before.get(nr) != foe,
                    choice[nr],
                    distance(positions[nr], there[foe]),
                    nr,
                )
            )
            for nr in able(foe, free)[:number]:
                at[foe].append(nr)
                free.remove(nr)

        def spare(foe):
            return {
                rich: min(len(at[rich]) - takes[rich], len(able(foe, at[rich])))
                for rich in order
                if len(at[rich]) > takes[rich]
            }

        for foe in order:
            if at[foe] or len(able(foe, free)) + sum(spare(foe).values()) < takes[foe]:
                continue  # he has his men, or too few are left to win against him: nobody goes there alone
            while len(able(foe, free)) < takes[foe]:
                # the man farthest from his enemy first, of the enemy who has most to spare
                left = spare(foe)
                rich = max(left, key=lambda nr: (left[nr], -order.index(nr)))
                gone = max(
                    able(foe, at[rich]), key=lambda nr: (distance(positions[nr], there[rich]), nr)
                )
                at[rich].remove(gone)
                free.append(gone)
            give(foe, takes[foe])
        # the rest evenly over the enemies who have as many as they take; when none has, all at the nearest to her keep
        served = [foe for foe in order if at[foe]] or order[:1]
        turn = 0
        while any(able(foe, free) for foe in served):
            give(served[turn % len(served)], 1)
            turn += 1
        for nr in free:  # he gets at none of those: at the nearest he does get at
            at[next(foe for foe in order if nr in can[foe])].append(nr)
        self.marks = {nr: foe for foe, men in at.items() for nr in men}
        # an enemy nobody goes at gets an order without men: decide() passes it over
        return [
            (sorted(at[foe]), self._order(s, "defend", "attack", foe, "threat_at_home", s["me"]))
            for foe in order
        ]

    def _lord_in_danger(self, s):
        """Whether her lord is threatened: the enemy fighters at her keep, with everybody of the bands they belong to and of the
        bands that come at her (situation: "at_her_keep", "comes"), win by the reckoning of a fight against him, her shooters
        at her keep and the swordsmen who stand beside him there (guard.py). Then everybody at home goes at them and no loss
        counts (Daniel 24.11.2026). While they do not, an enemy at her keep is one more thing her men can be used for, no
        more: on 29.12.2026 one Arabian archer who walked past, 30 tiles from her lord, took 29 of her 30 men from what
        they were at, one of them would have won, and 5 did not come back
        (DD-Berichte/SAI/belege/2026-12-29_partie-woelfe/probestueck_alarm.txt).
        Enemies her men cannot get at count here all the same: they can get at him. A band that only marches in her
        direction from far away does not: on that day 8 pikemen 113 tiles off made two mounted archers a threat to him.
        True while the picture does not tell her men's kinds: then she cannot reckon it.
        What this does not know: how much health her lord has left (the reckoning takes him whole). How narrowly he may win
        before it counts as a threat is not decided."""
        kinds, positions, home = s.get("kinds"), s["positions"], s["home"]
        if not kinds:
            return True
        his = self._at_her_keep(s)
        beside = {*s["army"]["ranged"], *self.by_lord}
        near = [
            nr for nr in beside if nr in positions and distance(positions[nr], home) <= HOME_RADIUS
        ]
        staying = collections.Counter(kinds[nr] for nr in near if nr in kinds)
        staying[LORD] += 1
        theirs = collections.Counter(his.values())
        at = s.get("hostile", {})
        far = min((distance(at[nr], home) for nr in his if nr in at), default=None)
        return battle.falls(staying, theirs, FIGHT, far)

    @staticmethod
    def _at_her_keep(s):
        """{enemy fighter: his kind} of all who stand at her keep, with everybody of the bands they belong to and of those that come at her."""
        hostile = s.get("hostile_kinds") or {}
        his = {unit["nr"]: unit["type"] for unit in s["threats"].get(s["me"], ())}
        for band in s.get("bands", ()):
            if band.get("at_her_keep") or band.get("comes"):
                his.update({nr: hostile[nr] for nr in band["units"] if nr in hostile})
        return his

    def _answer(self, s, at_home, found):
        """Her men against enemies at her keep who do not threaten her lord: [(units, order)], or [] when not every one of them
        has men who win - then everybody goes as before (_spread). Each enemy, the nearest to her keep first, gets the men
        who lose least against him, and of those the fewest (fewest): the nearest to him of those at home, who was at him
        at the last look first, and the swordsmen beside her lord only when the others are not enough. Everybody else is
        left to what he does: to gather for the next strike and to set off with it (strike.py, "held_at_home").
        Not in it: what the enemy would do to her if nobody went, what her men could tear down where he stands, and what
        each of them would bring elsewhere. None of these is measured; so she always answers, with as few as it takes."""
        positions, home = s["positions"], s["home"]
        there = {unit["nr"]: (unit["x"], unit["y"]) for unit in found}
        kind = {unit["nr"]: unit["type"] for unit in found}
        free = [nr for nr in at_home if nr not in self.by_lord]
        guards = [nr for nr in at_home if nr in self.by_lord]
        before = {nr: foe for nr, foe in self.marks.items() if nr in at_home and foe in there}
        plan, marks = [], {}
        for foe in sorted(there, key=lambda nr: (distance(there[nr], home), nr)):

            def first(nr, foe=foe):
                return before.get(nr) != foe, distance(positions[nr], there[foe]), nr

            men = sorted(free, key=first) + sorted(guards, key=first)
            # nobody runs after one who rides off from him: her shooters shoot at him from where they stand
            men = [nr for nr in men if self._gets_at(s, nr, kind[foe])]
            if not men and not all(self._gets_at(s, nr, kind[foe]) for nr in at_home):
                continue
            far = distance(positions[men[0]], there[foe]) if men else None
            squad = fewest(s, men, {kind[foe]: 1}, far)
            if squad is None:
                return []
            free = [nr for nr in free if nr not in squad]
            guards = [nr for nr in guards if nr not in squad]
            marks.update(dict.fromkeys(squad, foe))
            order = self._order(s, "defend", "attack", foe, "threat_at_home", s["me"])
            plan.append((sorted(squad), order))
        self.marks = marks
        return plan

    def _targets(self, threats):
        """Whom of them she may attack: everybody but those her men could not get at."""
        return [unit for unit in threats if unit["nr"] not in self.out_of_reach]

    def _help(self, s, threats, taken):
        """Help for an ally: as many melee units as he is short of against the enemy fighters at his keep, of those who
        stand at home the nearest to him. Nobody when he holds his own.
        What he is short of is reckoned as a fight: the fewest of her swordsmen that win against the enemies at his
        keep beside his own fighters there, his lord among them (battle.needed). Until 25.12.2026 heads were
        counted against heads - in Daniel's match of that noon ten enemies stood at his keep beside nine of his own,
        and each of her places sent one of 45. Without the kinds of the units: heads, as before."""
        melee, positions, home = s["army"]["melee"], s["positions"], s["home"]
        beside_him = s.get("guard_kinds", {})

        def lacking(place, found):
            if place not in beside_him:
                return len(found) - s.get("guards", {}).get(place, 0)
            his = {}
            for foe in found:
                his[foe["type"]] = his.get(foe["type"], 0) + 1
            keep = s["keeps"][place]
            far = min(distance((foe["x"], foe["y"]), keep) for foe in found)
            his = battle.caught(
                his, ARAB_SWORDSMAN, FIGHT
            )  # her swordsmen are no help to him against the others
            return battle.needed(his, ARAB_SWORDSMAN, FIGHT, beside=beside_him[place], far=far)

        short = {place: lacking(place, found) for place, found in threats.items()}
        short = {place: number for place, number in short.items() if number > 0}
        if not short:
            self.helpers = None
            return []
        helped = self.helpers["goal"][1] if self.helpers else None
        ally = min(short, key=lambda p: (p != helped, distance(home, s["keeps"][p]), p))
        tile = beside(s["keeps"][ally])
        going = []
        if helped == ally:
            going = [nr for nr in self.helpers["units"] if nr in melee and nr not in taken]
        at_home = [
            nr
            for nr in melee
            if nr not in taken and nr not in going and distance(positions[nr], home) <= HOME_RADIUS
        ]
        fresh = sorted(at_home, key=lambda nr: (distance(positions[nr], tile), nr))
        going += fresh[: max(0, short[ally] - len(going))]
        if not going:
            self.helpers = None
            return []
        if helped != ally:
            self.helpers = {"goal": ("help", ally), "units": going, "arrived": False}
        self.helpers["units"] = going
        taken.update(going)
        if not self._arrived(s, self.helpers, tile):
            return [(going, self._order(s, "help", "move", tile, "ally_threatened", ally))]
        foe = self._prey(ally, threats[ally])
        return [(going, self._order(s, "help", "attack", foe, "threat_at_ally", ally))]

    def spades(self, s):
        """Her slaves at home who have no raid and do not dig: they can open a castle for her assassins (strike.py)."""
        if s["blind"] or s["home"] is None:
            return []
        slaves = [nr for nr in s["army"]["raiders"] if nr not in self.diggers]
        return self.raids.at_home(dict(s, army=dict(s["army"], raiders=slaves)))

    def _strike(self, s):
        """Her assassins who are out, and the slaves who open a castle for them: [(they, their order)] (strike.py says who does
        what). Those of the slaves who are done with it stand in the middle of his castle: they go on as a raid does."""
        told = self.strikes.decide(dict(s, unreachable=self.out_of_reach, held_at_home=self.held))
        self.raids.out.update(self.strikes.freed)
        return [
            (units, self._order(s, "strike", verb, aim, reason, enemy))
            for units, verb, aim, reason, enemy in told
        ]

    def wants_shooters(self, s):
        """(enemy, how many archers she wants to have so that enough can go along with her assassins, whether they come before the
        assassins who are missing), None while those she has are enough (escort.py)."""
        if not self.escort.size:
            return None
        enemy, size, rate = self.escort.size
        if enemy not in s["enemies"]:
            return None
        plan = self.strikes.plan(s)
        missing = plan.men - len(self.strikes.waits(s)) if plan and plan.men else 0
        return enemy, size, missing <= 0 or rate > plan.gain / (missing * PRICE[ASSASSIN])

    def _cover(self, s, men):
        """Her shooters who go along with her assassins: [(they, their order)] (escort.py). Nobody goes while somebody is on his way to
        her keep or stands there."""
        strikes, scene = self.strikes, s.get("scene")
        found = {}

        def prey(enemy):
            if enemy not in found:
                found[enemy] = strikes._prey(s, scene(), enemy)
            return found[enemy]

        busy = scene is None or self._needed(s)
        told = self.escort.decide(
            s, [] if busy else strikes.squads, prey, men, lambda units: self._holds(s, units)
        )
        strikes.covered, strikes.shot_at = self.escort.covers, self.escort.shoots_at
        return [
            (units, self._order(s, "strike", verb, aim, reason, enemy))
            for units, verb, aim, reason, enemy in told
        ]

    def _needed(self, s):
        """Whether her shooters are needed at home: somebody is on his way to her keep or stands there."""
        return self.held or self._comes(s) or s["me"] in s["threats"]

    @staticmethod
    def _holds(s, units):
        """Whether her keep holds without these."""
        home_kinds = collections.Counter(s.get("home_kinds"))
        home_kinds -= collections.Counter(
            s["kinds"].get(nr)
            for nr in units
            if distance(s["positions"][nr], s["home"]) <= HOME_RADIUS
        )
        return not battle.outmatched_at_home(dict(s, home_kinds=home_kinds), (), FIGHT)

    def _ride(self, s, men):
        """Her mounted archers at an enemy's workers: [(they, their order)] (riders.py)."""
        men = [nr for nr in men if s["kinds"].get(nr) == riders.RIDER]
        told = self.riders.decide(s, men, lambda units: self._holds(s, units), self._needed(s))
        return [
            (units, self._order(s, "strike", verb, aim, reason, enemy))
            for units, verb, aim, reason, enemy in told
        ]

    def wants_riders(self, s, have):
        """(enemy, how many mounted archers she wants to have, whether they come before the assassins who are missing: a piece of gold
        brings more in them), None when none is missing. `have`: with those who are on their way to her."""
        price, strikes = PRICE[riders.RIDER], self.strikes
        wants = self.riders.wants(have, strikes._works(s, price))
        if not wants or wants[0] not in s["enemies"]:
            return None
        enemy, number, each = wants
        plan = strikes.plan(s)
        fights = strikes._fights(s, plan) if plan and plan.men else 0.0
        return enemy, number, each / price > fights / PRICE[ASSASSIN]

    def without_diggers(self, s):
        """The picture without her slaves at a moat, hers or an enemy's, and those who go at an enemy at home: they are not there
        for a raid."""
        busy = self.diggers | self.strikes.slaves | self.defending
        slaves = [nr for nr in s["army"]["raiders"] if nr not in busy]
        return dict(s, army=dict(s["army"], raiders=slaves))

    def _dig(self, s):
        """Her slaves at the moat of her ring: [(they, the tile)]. As many as the moat is worth (`s["moat"]`, a Moat) of those who
        have no raid; a raid that waits for more of them comes first. Whoever has dug his tile hears the next one. Who has an
        enemy near leaves it and goes home, and while one stands at her keep nobody new sets out. Whoever finds no work stays
        where he is until the next look at the ground names more of it - to go home and come back takes longer than to dig a
        tile."""
        moat, slaves, positions = s.get("moat"), s["army"]["raiders"], s["positions"]
        hostile = s["hostile"].values()
        safe = {
            nr
            for nr in slaves
            if moat and not any(distance(positions[nr], at) <= CLASH for at in hostile)
        }
        self.diggers &= safe
        if not moat:
            return []
        rest = self.without_diggers(s)
        most = max(0, min(moat.men, self.raids.waits(rest) + len(self.diggers) - moat.kept))
        if not s["threats"].get(s["me"]):
            home = [nr for nr in self.raids.at_home(rest) if nr in safe]
            self.diggers.update(home[: max(0, most - len(self.diggers))])
        self.diggers = set(sorted(self.diggers)[:most])
        idle = {nr: positions[nr] for nr in sorted(self.diggers) if nr in s["at_ease"]}
        busy = [s["goes"][nr] for nr in sorted(self.diggers) if nr not in idle]
        return [
            (sorted(who), self._order(s, "dig", "dig", tile, "digs_moat", s["me"]))
            for tile, who in sorted(moat.spades(idle, busy).items())
        ]

    def _raid(self, s):
        """Her slaves: [(they, their order)] - to a station of their way or at the house they are to light (raid.py says which);
        the others wait where nobody of hers sees her farms (lookout.py), or beside her keep, until they are a squad. Without the
        list of buildings every slave keeps the order he has."""
        if s.get("houses") is None:
            return []
        slaves, gathers = s["army"]["raiders"], beside(s["home"])
        self.raids.known -= (
            self.diggers | self.strikes.slaves
        )  # who has gone to a moat has not fallen on a raid
        # nor at a house her own assassins are tearing down (strike.py, claims)
        taken = {**(s.get("claimed") or {}), **self.strikes.claims()}
        told = {}
        for nr, order in self.raids.orders(dict(s, gathers=gathers, claimed=taken)).items():
            told.setdefault(order, []).append(nr)
        plan = [
            (sorted(squad), self._order(s, "raid", verb, aim, reason, enemy))
            for (verb, aim, reason, enemy), squad in sorted(
                told.items(), key=lambda one: min(one[1])
            )
        ]
        rest = [nr for nr in slaves if not any(nr in squad for squad in told.values())]
        pairs = {*self.lookouts.at.values()}
        for tile, men in self._pairs(self.scouts.told(s, rest, not self._stalked(s), pairs)):
            plan.append((men, self._order(s, "guard", "move", tile, "watches_farms", s["me"])))
        rest = [nr for nr in rest if nr not in self.scouts.at]
        plan.append((rest, self._order(s, "guard", "guard", gathers, "guard_home", s["me"])))
        return plan

    def _arrived(self, s, group, tile):
        """Whether these have been at the tile. It stays true: fighting leads them away from there again."""
        here = centre(group["units"], s["positions"])
        group["arrived"] = group["arrived"] or distance(here, tile) <= ARRIVED
        return group["arrived"]

    def _prey(self, place, threats):
        """The threat attacked at this keep already, while it is one; else the nearest to the keep."""
        if self.prey.get(place) not in [u["nr"] for u in threats]:
            self.prey[place] = threats[0]["nr"]
        return self.prey[place]

    def _order(self, s, mode, verb, aim, reason, place):
        """An order without its units; `because` holds the numbers it rests on, for the record of the match."""
        because = {
            "reason": reason,
            "tick": s["tick"],
            "place": place,
            "melee": len(s["army"]["melee"]),
            "ranged": len(s["army"]["ranged"]),
            "threats": len(s["threats"].get(place, ())),
            "allies": s.get("allies_at", {}).get(place, 0),
            "defence": s.get("defence", {}).get(place, 0),
        }
        return {"mode": mode, "verb": verb, AIM[verb]: aim, "because": because}
