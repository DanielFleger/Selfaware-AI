"""SamurAI's strikes: assassins who go at an enemy's lord, all of them at one point, or tear the houses of his castle down, wave
after wave - whatever brings most for their time (aims.py).

What Daniel asked for on 25. and 26.12.2026: assassins as raiders from the start on, because a house is worst missed then; the way
on which they are under fire least; that they do not trickle in; everybody at one point, his lord, and when he has fallen the next
enemy. And no rule with a fixed number of ours: what they go at, with how many and when is one reckoning (aims.py).

Why assassins. One arrow kills a slave, an assassin stands ten. And shooters pass over an assassin who has none of their
soldiers within 20 tiles (sight_terrain_rules.json, from the game's code).

What a troop loses follows from one rule: a shooter shoots at one man at a time, and each looks for one whom nobody shoots at
yet (volley.py). So a troop loses in a tick what the shooters take who see any of its men, whether many of them are there or few,
and three things save their lives:

  together  whoever goes in while the others do costs next to nothing more, whoever is there alone costs as much as all of them
  cover     nobody is hit where no shooter has a line to him: on the side of a house that the house itself covers, and on ways
            behind houses and out of everybody's sight (cover.py)
  surprise  they gather where nobody sees them, no soldier of his within 26 tiles, and wait there for each other

What a strike does:

  sets off  (_set_off) when the reckoning says so: at whom, for his lord or for his houses, and with how many
  the way   (_route) out of sight of everybody, to the last tile where nobody sees them, with as few halts as the way of the
            game allows (_leads). Who goes for houses tears down what stands beside the way. There they wait for each other, and
            farther back when somebody has come so near that he sees them
  thinks    (_think) what from here: his lord now, the best wave at his houses, either of them once those are there who are still
            coming, or another enemy
  a storm   (_storm, _press) all of them on the last tile out of sight, on the way that costs least from there to his lord, and
            all of them on it at once. What the fire takes it takes once from all of them, the time from each: so many of them
            go straight at him where one man alone would go around. At every look the storm is played on from where they stand:
            they go on as long as that is worth more than to leave. All of them have the order to attack his lord. So whoever
            is caught by one of his fighters fights him and goes on by himself
  a wave    (_wave) which houses, from which side, on which way - and none at all when it costs more than it brings. Each goes
            to his last tile out of sight (gathers), and those with the longest way go in first
  at work   (_next) whoever is done takes what is worth it while the others are still there, else he leaves. When nobody is at
            work any more they think again
  guards    (_meet) whoever comes close to one of them is met by as many as win against him and those with him
  then      (_beaten) when his lord has fallen nothing of his is left. They wait there for the next storm of all her places, or
            go on to what brings most from there (_break_camps)
  water     (_open) where only a moat keeps them from his lord slaves set off with them and fill in a lane of it (sappers.py). They
            wait out of sight until it is through, and go in right behind them
  others    (heard) every place on her side that SamurAI plays says what its assassins do. Whoever is at the same castle counts:
            all of them together make one storm, from the same tile and at the same moment, and nobody goes at a house twice

Measured in 17,280 storms played on the map of the matches of 26.12.2026, with his shooters as the game has them
(belege/2026-12-26_raubzug, sturm3_a.txt): the lord of a Snake fell to 8 assassins in 42 of 100 cases, to 10 in 66, to 12 in 88, to 16
in all; of 100 who go in 57 live on when they are 12, 77 when they are 16.

Nothing here talks to the game: army.py turns what decide() returns into orders (Council), run.py says it.

What is NOT here: walking away from spearmen, who are slower - in the replay it saved nobody (nachspiel_varianten.txt); houses
behind walls as goals of a wave: to his lord they go over walls (_storm), to a house no way leads to they do not."""

import copy
import importlib.util
import math
import os
import typing


def _beside(name):
    """A module that lies beside this file, loaded by its path as her starter loads this one."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), name + ".py")
    spec = importlib.util.spec_from_file_location("samurai_" + name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


aims = _beside("aims")
battle = _beside("battle")
book = _beside("book")
hunt = _beside("hunt")
joint = _beside("joint")
march = _beside("march")
raid = _beside("raid")
takings = _beside("takings")
wave = _beside("wave")
weave = _beside("weave")
assassin = aims.assassin
cover = raid.cover
sappers = aims.sappers
FIGHT, ASSASSIN, LORD, SHOOTERS = (
    assassin.FIGHT,
    assassin.ASSASSIN,
    assassin.LORD,
    assassin.SHOOTERS,
)
COSTS, FULL, GOLD, ROUND = assassin.COSTS, assassin.FULL, assassin.GOLD, assassin.ROUND
PACE, WALK = assassin.PACE, assassin.WALK
blows_for, felled, steps_of = assassin.blows_for, assassin.felled, assassin.steps_of

# --- when they set off ---
SURVEY = 400  # source: own choice SAI 27.12.2026 - ticks for which she goes by one reckoning of what to go at next
JOIN = 24  # source: own choice SAI 26.12.2026 - who is so near to her keep waits there for the next strike
# Ticks after the first of them is at the tile where they gather: then they go on without the others. source: own choice SAI
# 26.12.2026, not measured - Daniel's to decide
WAIT = 800

# --- the way there ---
# The health a tick is worth to a man alone: for more of it he takes a longer way. source:
# belege/2026-12-26_raubzug/weg_und_platz_gespart.txt - with cover he loses 5,400 in the 800 ticks a house takes him
PRICE = 5.0
ALIKE = aims.SAME * PRICE * PACE  # of two ways that cost about the same he takes the one to the others
ARROW = 1500  # source: belege/2026-12-30_partie-heimweg/wer_wohin.txt - the health one arrow takes off an assassin
PLANS = 800  # source: own choice SAI 26.12.2026 - a game month: so often they choose their way anew until they are near
NEARLY = 40  # source: own choice SAI 26.12.2026 - so many tiles before the place where they gather they keep to their way
THERE = 10  # source: own choice SAI 26.12.2026 - so near to it counts as there
# A storm is weighed for all at call and for each of these shares of them, those who are nearest, who need not wait for the others.
CORES = 0.8, 0.6, 0.4  # source: own choice SAI 30.12.2026 - it changes how fine she looks, not what she wants
CASTLE = 50  # source: ai/brain/roads.py AROUND - tiles to each side of his lord that are read again while she goes at him
COMERS = 4  # source: own choice SAI 27.12.2026 - from so many places at most does she reckon the ways to one meeting tile
# He hears his next station so many tiles before the one he goes to, so that he does not stop there. source: PACE, and one look in
# 30 to 45 ticks
AHEAD = 4
# And at most so many when the game runs faster and the looks lie farther apart. source: own choice SAI 26.12.2026 - half a STAGE of
# cover.py: from farther off the game would take a short cut. On the march it is reckoned whether it does (_leads)
AHEAD_AT_MOST = 12
# Who comes by a house out of sight so near tears it down on the way. source: own choice SAI 26.12.2026, not measured - Daniel's to
# decide
NEAR_BY = 15

# --- a wave ---
EACH = wave.STEP // PACE  # tiles of a step played forward
WAVES = 400  # source: own choice SAI 26.12.2026 - ticks until they think again when nothing was worth it
MEN = aims.MEN  # so many men at most go at one house in a wave
LEAST = aims.LEAST  # a second man goes to a house for so many blows of his own at least
FIELD_ROUND = 60  # source: own choice SAI 26.12.2026 - tiles around his keep within which the ways of a wave are looked for
CHECKED = 3  # source: own choice SAI 26.12.2026 - so many tiles beside a house are looked at exactly, the best ones first

# --- who is done, while the others are at work ---
DRAWN = 4  # source: own choice SAI 26.12.2026 - whom his shooters see in so many steps from now on, they are busy with
FIGHTS = 4  # source: own choice SAI 26.12.2026 - so many steps a man stands where he fights
SAME = 3  # source: own choice SAI 26.12.2026 - who stand so near to each other share one reckoning of the ways
# So many of them stand on one tile before a storm. After 40 tiles who had set off from a tile with one or two others was 5.5 tiles behind
# the first on average, from one with nine others or more 28.3; of these only 11 troops, two of them far behind: their middle is 15.0
# (belege/2026-12-30_partie-verbuendet, stapel_oder_einzeln.txt). Where there is no room beside the tile more stand on one
ABREAST = 3  # source: measured 30.12.2026 in the 14 latest matches, see above
FROM_IT = 4  # source: own choice SAI 30.12.2026 - so near to the last tile out of sight are the others they stand on
GROUPS = 3  # source: own choice SAI 26.12.2026 - so many such reckonings at one look
# So many tiles such a reckoning looks at, a castle and what lies around it: 0.15 seconds. source: own choice SAI 26.12.2026
FIELD = 12000
# So many houses of his more than there are men in a group are looked at for them, the nearest first. source: own choice SAI
# 26.12.2026
LOOKED_AT = 10
# New goals at one look: the bridge hands an order on every two to three ticks (probe7_ucp3.log). source: own choice SAI 26.12.2026
GOALS = 12
# source: own choice SAI 27.12.2026, not measured - so many times as many men have to come before a new beginning is worth it (_anew)
STRONGER = 1.25
# The health a man loses in a tick who waits at a castle where nobody sees him. source: belege/2026-12-26_raubzug/warten_nach_naehe.txt
# (27.12.2026): 48 of those fell in 1,320,000 ticks of theirs who stood 28 to 48 tiles from the nearest of his soldiers and had
# not been nearer than 28 in the 800 ticks before. In team probe 65, 54 of hers stood before Saladin's castle for 7,000 ticks: 34 men
# came to them and 21 fell, and a stronger storm was as far away at every look as at the one before
WEARS = 0.42
# So many ticks of theirs that weighs, against what those lose who wait there now. source: own choice SAI 28.12.2026, not measured: 25 men
# for a game month
MAN_TICKS = 20000
RESTS = 100  # source: own choice SAI 26.12.2026 - ticks until a man who found nothing worth it looks again

# --- goals that come to nothing (an order the game has not carried out goes out again by itself: army.py, _lost) ---
# Ticks an assassin stands beside his house with nothing to do before he tries another side of it: some stood there for 250 ticks
# and did not strike (daneben_und_schlaegt_nicht.txt). source: own choice SAI 26.12.2026
VAIN = 130
# And before a fighter is taken for one he does not get at. source: own choice SAI 26.12.2026, not measured - Daniel's to decide
STUCK = 400
# So many of his houses behind a wall are asked, the nearest first, whether they lead over it. source: own choice WEG 27.12.2026 -
# four of 26 ways over walls needed one, and the nearest did each time (belege/2026-12-27_klettern/ergebnisse/k14_haus_als_ziel.txt)
DOORS = 5
AVOIDED = 2000  # source: own choice SAI 26.12.2026 - ticks for which nobody goes at such a goal

# --- his fighters and his lord ---
# Who fights hand to hand is their business when he is so near to one of them. source: own choice SAI 26.12.2026, not measured -
# Daniel's to decide
CLOSE = 5
# Who runs to a lord hears the order to strike him so many tiles before. source: ai/hands/hands.py AT_HIM
STRUCK_FROM = 3
# And who of them is so near to him turns on him. source: own choice SAI 26.12.2026 - with 10 and 16 tiles they spent a third of
# their time on the way to spearmen (womit_verbracht.txt)
HELP = 8
STRIKES = 2  # source: own choice SAI 26.12.2026 - so near he strikes at one of them already
# So many times the men who just win against him and those with him go at them. source: own choice SAI 26.12.2026, not measured -
# Daniel's to decide
SURE = 1.5
# So many groups of his soldiers are held against a storm at his lord, those that bring most for their time by themselves. source: own
# choice SAI 27.12.2026 - it changes how long she thinks, a storm reckoned once more for each of them
HUNTS = 4
# Nobody goes in to a fighter who stands so near to his lord: there all of his shooters stand around the keep. source:
# belege/2026-12-26_raubzug/verlust_nach_ring.txt
INSIDE = 17
# His fire throwers, and the health everybody loses in a tick in the mean who stands no more than so many tiles from the nearest of them
# where something can burn. source: belege/2026-12-31_augen/feuerwurf.txt, 1,000 ticks of each of 16 storms at one Saladin: from 8 tiles
# on next to nothing, though he reaches 11
BURNER, BURNS = 76, ((5, 19.0), (7, 4.0))
# source: the game's code, setMoveDelayForUnitsOnSameTiles 0x0052F260 - ticks on a tile for every second man on it
LATER = 8
HIS_PACE = 25  # source: ai/brain/storm.py HIS_PACE - ticks a fighter of his needs for a tile
# Houses and fighters so near to an enemy lord are left alone: he takes 150 health a tick (ai/catalog/fight.json), no other unit so
# much. source: own choice SAI 26.12.2026, not measured - Daniel's to decide
LORDS_REACH = 5
# Who is so near to a lord when his storm is broken off hardly ever comes out again. source: belege/2026-12-31_augen/abbruch.txt, eight storms
# at Saladin that were broken off that near to him: 395 of the 456 men who stood within twenty tiles of him fell in the next 1,500
# ticks, and he had lost no health at all. What his fire on the way out costs (storm.Storm.leaving) is far less than that
CAUGHT = 20
FALL = 0.87
# No storm begins with a smaller chance than this. By the gold alone one pays at 0.14, too: a lord is worth that much. source: belege/
# 2026-12-31_augen/stuermchance.txt, the 25 storms of 18 matches against one Saladin: all six that won had begun at 0.73 and more, and
# of the seven that had begun below 0.7 none did, for 42 to 103 men reckoned each time
LIKELY = 0.7
GUARDED, AROUND, STRONG = aims.GUARDED, aims.AROUND, aims.STRONG
# READ in the game's code (0x0054A7B0): a fighter of his who stands on "aggressive" goes at whoever is within 25 tiles of him, when he finds a
# way to him on foot; who stands on "defensive" looks no farther than 5. To draw them out they stand so near to him. source: belege/
# 2026-12-31_augen/heraus.txt, the 13 times they waited so in matches 24 to 31: at 10 to 15 tiles from him 72 of his 114 swordsmen came
# out, at 18 to 25 tiles 14 of 211
LURES = 15
# He sends them out at hers only while his gates stand open, and these shut before anybody who comes within 25 tiles. READ in the game's code
# (updateAIPlayerState 0x004D49E0, initializeGatePathfindingForOwner 0x00419A30): on the day an enemy of the machine begins an attack of
# his own, all his gates open and stay so for 2,500 ticks, whoever stands before them. Everybody sees that day on the map: so many of
# his fighters (MARCHES) have walked farther than STRIDE tiles from where they stood at his castle SPAN ticks before. source: belege/
# 2026-12-31_augen/aufbruch_stuerme.txt, 26 storms at one Saladin: of eleven within that time five won, of fifteen others three. In
# match 20270101T051027Z 33 swordsmen stood still at tick 16,400 with hers 15 tiles away; his gates opened, and at 16,425 they ran
# Until 01.01.2027 it took 20 of them, and smaller attacks of his went unseen. source: belege/2026-12-31_augen/heraus.txt, his men on the move
# before each of 14 waits: before the four at which 4 to 27 swordsmen came out to hers near by at most 14, 15, 23 and 24 walked at a
# time, before one at which nobody did 9. In match 20270101T052757Z at most 12, 12 and 15 walked, and hers waited in vain
MARCHES = 12
STRIDE = 8
SPAN = 200
OPEN_FOR = 2500
CASTLE = 40  # source: ai/brain/situation.py THREAT_RADIUS - who stands so near to a keep stands at that castle

REASONS = (
    "strike_gathers",  # on the way to the place from which they go in, or waiting there for the others
    "strike_guards",  # at one of his fighters who has come close to them
    "strike_hunts",  # at some of his soldiers who stand away from the others, all of them together
    "strike_waits",  # out of sight until all of them go in, or until the next wave
    "strike_covers",  # on the way to a house of his own, where his shooters hit him least
    "strike_house",  # at a house, to tear it down
    "strike_lord",  # at his lord, all of them together
    "strike_leaves",  # on the way out of sight: nothing that stands there is worth it for him alone
    "strike_holds",  # no wave is worth it any more: they stay near his castle, for what he builds anew
    "strike_sappers",  # slaves on the way to his moat, or waiting before it until her assassins are there, too
    "strike_fills",  # slaves who fill in a lane of his moat, for the assassins who wait behind them
)


def apart(one, other):
    return max(abs(one[0] - other[0]), abs(one[1] - other[1]))


def off(tile, house):
    """How many tiles somebody on this tile is away from a house; 0 inside it."""
    return max(
        max(at - here, here - (at + house.side - 1), 0)
        for here, at in zip(tile, house.corner, strict=True)
    )


def through(tree, here, way):
    """The tiles from `here` to the end of `way`, by the ways of a tree from whose first tile that way leads: back to where the
    two of them part, and on from there."""
    if tree.cost(here) is None:
        return [here, *way]
    back, common = tree.way(here), 0
    while common < min(len(back), len(way)) and back[common] == way[common]:
        common += 1
    return back[: max(common - 2, -1) : -1] + way[common:] if common > 1 else back[::-1] + way[1:]


def together(units, positions):
    """These men in groups who stand so near to each other that one reckoning of the ways does for all of them."""
    groups = []
    for nr in units:
        for group in groups:
            if apart(positions[nr], positions[group[0]]) <= SAME:
                group.append(nr)
                break
        else:
            groups.append([nr])
    return groups


class Squad(march.March):
    """Assassins who set off together: against whom, for what, on which way, and whether they have come to him."""

    def __init__(self, units, enemy, route, tick, inside=False, walk=(), aim=None, onward=False):
        super().__init__(units, route, tick, max(0, len(walk) - 1))
        self.enemy = enemy
        self.walk = list(walk)  # the tiles of the way the stations are on
        self.onward = onward  # whether they come from another castle, not from her keep
        self.aim = aim  # what they set off for (aims.Aim), None for those she found in the field
        self.then = None  # what they go at after that with those who follow them (aims.Aim)
        self.since = tick  # when they set off
        self.planned = tick  # when their way was chosen
        self.inside = inside  # whether they have gathered at his castle, or go straight on at him
        self.asked = False  # whether they have thought of that while they still walked
        self.rate = 0.0  # the gold for a tick the wave they gather for brings
        self.wave = None  # "gathers" while each goes to his last tile out of sight, "works" from when all of them go in
        # his soldiers at whom they go in this wave (hunt.Hunt), those who still stand; and until when that takes, as she has reckoned
        self.prey, self.done = set(), tick
        self.party = set()  # who of them hunts these; the others stay where all of them gather
        self.storm = None  # the Press they are in when it is his lord they go at
        self.next = tick  # the tick from which they think of what to do next
        self.waited = False  # whether they were to think at the last look and another squad did (Strikes._next_to_think)
        self.called = False  # whether an ally is at his lord and they have thought about that
        self.declines = False  # whether they stay out of it then
        self.limit = tick  # until when they wait for the last of them before they go in
        self.meeting = None  # the tile on which all of hers gather before this castle (Strikes._meeting), None without one
        self.tree = None  # the ways of the wave (cover.Tree), from the tile where they gathered
        self.poor = False  # whether the last thought was that nothing here is worth it
        # whether their wave goes at soldiers of his (_go_hunting), not at his houses
        self.hunts = False

    def back_to(self, way):
        """They gather at the end of this way instead, which begins where they wanted to."""
        self.walk += way[1:]
        self.route[-1] = tuple(way[-1])

    @property
    def over(self):
        """Whether nothing at his castle is worth it any more, as things stand."""
        return self.wave is None and self.poor


def strength(units, health):
    """So many men in full health are these worth. None of them heals: who has a third left does a third of the work, and whoever
    counts on him as on a whole man sends too few. `health`: {unit: what he has left}."""
    return sum(health.get(nr, FULL) for nr in units) / FULL


class Storming(typing.NamedTuple):
    """Assassins of hers who are at an enemy's lord."""

    men: float  # what they are worth (strength)
    chance: float  # how likely he falls to them
    runs: bool  # whether they have left it
    entry: list  # the tiles from there to him, on the way she has planned

    def and_(self, other):
        """Those of two places."""
        return Storming(
            self.men + other.men,
            1 - (1 - self.chance) * (1 - other.chance),
            self.runs or other.runs,
            self.entry or other.entry,
        )


class Front(typing.NamedTuple):
    """What her other places have to know of the assassins of one place. Two places at the same castle act as one: each counts the
    men of both when it thinks of his lord, and when one of them begins the other one comes along."""

    # how many: what they are worth (strength)
    out: dict  # enemy -> how many are out against him
    beside: dict  # enemy -> [(tile, health)] of those at his castle who are at his lord or go along when it comes to that
    storms: dict  # enemy at whose lord they are -> Storming
    wounds: dict = {}  # enemy -> the health they have taken off his lord
    comes: dict = {}  # enemy -> [(in how many ticks, how many)] of those who are on the way to his castle
    opens: tuple = ()  # the enemies whose castles slaves of hers are opening for them
    declines: tuple = ()  # the enemies whose lord others are at while they stay out of it (Squad.declines)
    home: joint.Home | None = None  # who waits at its keep, for a storm of all her places
    camps: tuple = ()  # and who waits in the field for one ([joint.Home])
    meetings: dict = {}  # enemy at whose lord its men go -> the tile on which they gather
    tried: dict = {}  # enemy -> what the place has reckoned for a storm from its keep last (aims.Aims.tried)


def heard(fronts, me):
    """What the Fronts of her places ({place: Front}) tell the one that is `me`, as Strikes takes it of a picture."""
    s = {"struck": {}, "beside": {}, "stormed": {}, "wounds": {}, "comes": {}, "homes": {}}
    s.update(camps={}, opens=set(), declined=set(), meetings={}, tried={}, crews={})
    for place, front in sorted(fronts.items()):
        if place == me:
            continue
        s["opens"].update(front.opens)
        s["declined"].update(front.declines)
        if front.home:
            s["homes"][place] = front.home
        if front.camps:
            s["camps"][place] = front.camps
        if front.meetings:
            s["meetings"][place] = front.meetings
        for enemy, plans in front.tried.items():
            s["tried"].setdefault(enemy, []).extend(plans)
        for name, his in (
            ("struck", front.out),
            ("wounds", front.wounds),
        ):
            for enemy, number in his.items():
                s[name][enemy] = s[name].get(enemy, 0) + number
        for name, his in (("beside", front.beside), ("comes", front.comes)):
            for enemy, those in his.items():
                s[name].setdefault(enemy, []).extend(those)
        for enemy, those in front.beside.items():
            s["crews"].setdefault(enemy, {})[place] = sum(left for _, left in those)
        for enemy, at_him in front.storms.items():
            known = s["stormed"].get(enemy)
            s["stormed"][enemy] = known.and_(at_him) if known else at_him
    return s


class Camp:
    """Those to whom a lord has fallen. They wait there, out of sight, for the next storm of all her places."""

    def __init__(self, units, enemy, at):
        self.units, self.enemy, self.at = list(units), enemy, tuple(at)
        # the best they can go on to by themselves: the gold for a tick, and the aims.Aim
        self.brings, self.aim = 0.0, None
        self.asked = None  # and the tick at which that was reckoned


class Wave(typing.NamedTuple):
    """The best wave at his houses (wave.plan), and the ways of its men."""

    count: dict  # {house number: how many men go at it}
    gain: float  # what it brings, in gold
    lost: float  # the health it costs
    ticks: float  # how long it takes
    roads: dict  # (house number, which of its men) -> (the tiles of his way, the last of them out of sight)


class Press:
    """All of them at his lord: what she reckoned when they began, and how it stands."""

    def __init__(self, lord, entry, castle, men, reckoned, worth, full):
        self.lord = lord  # his number in the list of units
        # the tiles from the last one out of sight to the one from which they reach him, as the game leads them (cover.Scene.as_led)
        self.entry = entry
        self.castle, self.men = castle, men  # the storm.Storm and the men it was reckoned with
        self.reckoned = reckoned  # (gold, how likely he falls, how many of them that costs, ticks)
        self.worth = worth  # the gold that falls with him
        self.full = full  # the health the game gave him
        self.left = castle.goal  # what he has left, by the blows of who stood beside him
        self.beside = None  # (the tick of the last look, how many stood beside him)
        self.looked = None  # the tick of the last look at this storm
        self.hers = 0  # how many of them are her own: her allies' men may be among them
        # the same for all who are at call, and the ticks until the last of these is there: `men` may be only those who are there first
        self.all, self.whole = (men, 0), 0.0
        self.mates = {}  # place -> the health its men had at the last look at this storm
        # the gold for a tick, until he has fallen and she is as strong again as before (Strikes._over)
        self.brings = 0.0
        self.went = set()  # every one of hers who has gone at him in it, whoever came later, too
        self.runs = False  # whether they have left it
        self.until = math.inf  # when nobody has come to him by then they do not get at him
        self.arrives = None  # the tick at which all of them are to come to him, once it runs (Strikes._last_one)
        # the way from where they gathered as she has planned it - on that they walk, up to the first wall -, the number of its last
        # tile out of sight, and the ticks all of it takes
        self.way, self.last, self.ticks = entry, 0, 0.0
        self.meets = (
            0.0  # the ticks until the last of them, and of those of her other places, is there
        )
        self.tree = None  # the ways of all of them from where they gathered (cover.Tree)
        self.far = None  # how many tiles it is from anywhere to the end of the way in (cover.Scene.to_go), once it runs
        self.over = False  # whether that way leads over a wall
        self.foot = len(entry)  # how many tiles of it come before the first wall they climb
        self.shut = False  # whether a wall has come across it since: then his whole castle is read again
        self.lures = False  # whether they stand in the open before his castle to draw his guards out (Strikes._lure)
        self.held = None  # since when they wait for his guards to come out (Strikes._guarded)
        self.again = 0  # not before this tick do they look for another way once more
        # How many ticks it goes on and how many of them it costs, as it stands at this look; and for each tile on which a fire thrower of
        # his stood the ways to it, until a tick: (that, cover.Tree) (Strikes._roads_to)
        self.lasts, self.costs, self.roads = reckoned[3], reckoned[2], {}
        # his castle at this look, and how far on each of hers is with what health: {number: that}, and those of her other places
        self.stands = None
        self.turned = 0  # how often they have chosen another way since they set off (Strikes._regather)
        self.turn = None  # and why the last time: "walled", "seen" or "costs"
        self.barred = None  # where a wall stands before them that was not there: (the tile, "gate" or "wall")
        self.door = None  # what leads them over his walls when the order to attack him does not: Strikes._door()
        self.chance = reckoned[1]  # how likely he falls, as it stands at this look
        self.luck = None  # so many times the losses she had reckoned did it cost, once it is over
        self.why = None  # why they left it before it was over, when that is not what it costs: "moved" or "stuck"


class Thought:
    """What she held against each other before his castle (_think), in gold for a tick, and what she did then: so that one can see
    afterwards why she did it."""

    def __init__(self, units, press):
        self.units, self.press = units, press  # who would go in, and the storm there would be now
        self.now = self.later = self.wave = self.hunt = self.elsewhere = 0.0
        self.comes = []  # who is still coming (_coming)
        self.does = "wait"


class Strikes:
    """Her assassins. decide() says for every one of them who is out what he does now; the others stay with her other
    fighters at home (army.py). It takes these things of the picture: "me", "tick", "positions", "kinds", "health", "army",
    "home", "home_kinds", "keeps", "enemies", "threats", "approaching_kinds", "hostile" and "hostile_kinds", "lord_tiles", "enemy_lords",
    "defence_kinds", "field_kinds", "houses", "idle", "means" (aims.wait), "stake" (aims.prize), "scene" - a function that gives a
    cover.Scene of this picture (ai/brain/roads.py) - "unreachable" - the enemies her men could not get at - "lords_full": enemy ->
    the health the game gives his lord - "claimed": the houses her other men go at - and what her other places have told her
    (heard): "struck", "beside", "stormed", "wounds", "comes", "opens" and "declined". "blows": the number of whom her men strike -> for how many
    ticks since the last look, all of them together, by her quick hand (hands.Press.struck); without it she reckons that by who
    stands beside him. For her slaves who open a castle: "fills" - whether her hands know the order for it -, "spades" - her slaves
    at her keep whom no raid waits for -, "foes" and "allies"."""

    def __init__(self, learnt=None):
        self.aims = aims.Aims(learnt)
        self.squads = []
        self.camps = []  # those to whom a lord has fallen (Camp), until she knows what they do next
        self.forward = None  # the tick at which some of hers last went ahead to wait before a castle (_due)
        # assassin -> ("lord", unit), ("house", number), ("foe", unit) or ("out", tile): what he goes at, or where he waits out
        # of sight
        self.goal = {}
        self.detours = {}  # who leaves a storm for a fire thrower: his number, and what he was at before (_puts_out)
        self.path = {}  # assassin -> the stations left of the way there; the last one is where he will stand
        self.tiles = {}  # assassin -> the tiles of his way there
        self.there = {}  # assassin who waits for the others -> the tiles of his way to where he waits, for the book
        self.back = {}  # assassin with a house -> the tiles of the way out of sight from there
        self.charges = {}  # assassin who runs to a lord and has not heard the order to strike him yet -> the tile that one stands on
        self.entry = {}  # assassin who waits for a wave -> [the stations from his last hidden tile on, tiles, when he goes]
        self.razes = set()  # assassins who have come to their house
        # assassin on his way out of sight -> (the tiles of it, the tiles on which he turns so that fewer arrows hit him: weave.py)
        self.weaves = {}
        self.house = {}  # house number -> raid.House as it was when she sent somebody: numbers are given out again
        self.vain = {}  # house number -> the tiles beside it from which somebody got no blow in
        self.fell = {}  # house number -> (its kind, its corner, how many fell at it or on the way there while it stood)
        self.still = {}  # assassin -> since when he stands with nothing to do
        self.rests = {}  # assassin -> the tick at which he found nothing worth it
        self.avoided = {}  # goal -> until when nobody goes there
        self.ranks = []  # [(tick, {fighter of an enemy: tile})] of her last looks, SPAN ticks back (_sees_him_march)
        self.marched = {}  # place -> when she last saw him begin an attack of his own
        self.left_him = {}  # a lord they left because it did not pay -> (how many men that was, how many fighters he had)
        # (enemy, how many castles are gone) -> until when she looks for no tile on which all of hers gather: there was none. With
        # a castle its walls go, and ways lead where none led
        self.nowhere = {}
        self.chosen = {}  # enemy -> when she last looked for the tile on which all of hers gather
        self.stays = {}  # assassin who waits on his own side of a castle -> the tile on which the others gather
        self.works = {}  # assassin who is to go at a lord -> (the tick at which he has to leave his house for that, the house)
        self.sappers = {}  # enemy -> her slaves who open his castle for them (sappers.Sappers)
        self.spades = []  # the slaves at her keep who wait until there are enough of them for that
        self.freed = []  # those who are done with it at this picture, whatever came of it: they are for her raids again
        # what became of it at this picture: (enemy, "goes", "begins", "open" or "shut", units, their Sappers)
        self.lanes = []
        # enemy -> (when, how many, the gold for a tick) of those who thought last at his castle of what is worth it there
        self.found = {}
        self.planned = None  # (tick, how many stood at her keep, aims.Plan) of the last reckoning
        self.jointly = {}  # enemy -> what a storm of all her places brings at him, as last reckoned (joint.plan)
        self.sure = None  # the enemy whom the next plan reckons anew in any case: some are about to set off for him
        self.thinks = False  # whether a squad has thought at this look (_next_to_think)
        self.alone = aims.Plan()  # the best she could do by herself then (joint.py)
        # which enemies there were at that reckoning, and at whom others were already
        self.stood = None
        self.anew = {}  # what it takes at this picture to begin anew with a lord (_anew)
        # enemy -> (the health those have lost who waited at his castle since they came, the ticks all of them have waited)
        self.worn = {}
        # the tick of the last look, enemy -> {unit: his health} of those who waited there then
        self.waited = 0, {}
        self.begun = False  # whether she has looked at a picture of this match
        self.looked = None  # the tick of the last picture
        self.gap = 0  # the ticks between the last two pictures
        # by that the tiles they run until the next one, and how far ahead they hear their next station
        self.soon = self.ahead = AHEAD
        self.sent = []  # the squads that set off at this picture
        # the waves that begin at this picture: (enemy, units, {house number: how many men}, what it brings in gold)
        self.waves = []
        self.hunts = []  # those that begin at this picture: (enemy, units, their hunt.Hunt)
        self.covered = {}  # enemy -> (in how many ticks, the gold that saves) her shooters have shot his down there (escort.py)
        self.shot_at = set()  # his soldiers whom her shooters see to: her assassins do not hunt these
        self.thoughts = []  # what she weighed at this picture before a castle: (enemy, Thought)
        self.weighed = []  # the ways she looked at at this picture, whatever she took (book.Weighed)
        # what became of storms at this picture: (enemy, "begins", "breaks_off", "wins" or "fails", units, their Press)
        self.storms = []
        # what she makes of the storms that run at this picture: (enemy, their Press, the men, how she reckons it will go step for step
        # - only when they begin -), for her record: there it is held against what comes of it (ai/eye/foretold.py)
        self.foretold = []
        # since the start of the match: assassins who set off, who fell, the houses they felled by kind, and the lords
        self.tally = {"sent": 0, "lost": 0, "razed": {}, "lords": 0}
        self.takings = takings.Takings()  # and what those bring who are at an enemy

    @property
    def out(self):
        """The assassins who are on a strike."""
        return {nr for those in (*self.squads, *self.camps) for nr in those.units}

    @property
    def slaves(self):
        """The slaves who open a castle for them, or wait at her keep to do it: no others have work for these."""
        return {*self.spades, *(nr for crew in self.sappers.values() for nr in crew.units)}

    @property
    def ground(self):
        """The ground to be read anew at every look: where slaves fill in a moat (sappers.Sappers.ground), and the castles at whose
        lord she goes. Otherwise it is read once a month (roads.py). On 29.12.2026 he closed his wall while 53 men were on their
        way to the gap in it, and they went on into it (belege/2026-12-29_partie-1936)."""
        found = [sides for crew in self.sappers.values() if (sides := crew.ground)]
        for press in [squad.storm for squad in self.squads if squad.storm]:
            # only what lies about their way in; the whole castle once that is shut
            around, wide = ([press.entry[-1]], CASTLE) if press.shut else (press.entry, THERE)
            found.append([(min(at) - wide, max(at) + wide) for at in zip(*around, strict=True)])
        return found

    def struck(self):
        """{enemy: how many assassins are out against him}, for her other places."""
        found = {}
        for squad in self.squads:
            found[squad.enemy] = found.get(squad.enemy, 0) + len(squad.units)
        return found

    def _at_call(self, squad):
        """Who of a squad at his castle goes at his lord when it comes to that: all but those who are at blows with a soldier of
        his, or hunt one. In probes 44 and 45 (27.12.2026) one place counted on men of the other one who were hunting, went in,
        found itself alone and left again, four times in 2,000 ticks; and half of the hunters had left their hunt for it
        (belege/2026-12-26_raubzug/sturm_verlauf_44_lord5.txt). Then a whole squad hunted; now those who do not are at call."""
        return [
            nr for nr in squad.units if self.goal.get(nr, ("out",))[0] != "foe" or nr in self.entry
        ]

    def at_hand(self):
        """{enemy: the assassins at his castle who are at call}, for her other places: at his lord they go in together."""
        found = {}
        for squad in self.squads:
            if squad.inside and not squad.declines:
                found.setdefault(squad.enemy, []).extend(self._at_call(squad))
        return found

    def storms_at(self, positions, health):
        """{enemy at whose lord they are: Storming}, for her other places."""
        found = {}
        for squad in self.squads:
            press = squad.storm
            if press:
                there = [nr for nr in squad.units if nr in positions]
                those = Storming(
                    strength(there, health),
                    press.chance,
                    press.runs,
                    press.way[press.last :],
                )
                found[squad.enemy] = (
                    found[squad.enemy].and_(those) if squad.enemy in found else those
                )
        return found

    def on_the_way_to(self, enemy, positions, health, tick, but=None):
        """[(in how many ticks, how many)] of those who are on the way to his castle, without the squad `but`, and of those who hunt
        there: when that is over they are at call again."""
        found = []
        for squad in self.squads:
            there = [nr for nr in squad.units if nr in positions]
            if not there or squad.enemy != enemy:
                continue
            if squad.inside:
                hunt_ = [nr for nr in there if nr in squad.party and self._hunts(squad, nr)]
                if hunt_:
                    found.append((max(0, squad.done - tick), strength(hunt_, health)))
            elif squad is not but:
                far = apart(positions[raid.middle_of(there, positions)], squad.gather)
                found.append((far * WALK, strength(there, health)))
        return found

    def _hunts(self, squad, nr):
        """Whether he is out for one of his soldiers, and not waiting for the others of the hunt any more."""
        at_it = squad.prey and squad.wave == "works"
        return bool(at_it) and self.goal.get(nr, ("out",))[0] == "foe" and nr not in self.entry

    def _others(self, s, units=()):
        """{enemy: aims.Others} of all her places without these units."""
        at_him, found = s.get("stormed") or {}, {}
        for enemy, number in (s.get("struck") or {}).items():
            men, gone = (at_him[enemy].men, at_him[enemy].chance) if enemy in at_him else (0, 0.0)
            found[enemy] = aims.Others(max(0, number - men), gone)
        for squad in self.squads:
            if set(units) & set(squad.units):
                continue
            men, gone = found.get(squad.enemy, aims.NOBODY)
            if squad.storm:
                gone = 1 - (1 - gone) * (1 - squad.storm.chance)
            else:
                men += strength(squad.units, s.get("health", {}))
            found[squad.enemy] = aims.Others(men, gone)
        return {enemy: aims.Others(round(men), gone) for enemy, (men, gone) in found.items()}

    def front(self, s):
        """All that of them as her other places have to know it (Front). Whoever the picture does not show any more has fallen: he
        stays in his squad until she looks after it the next time (_look), and that may be later than this."""
        positions, health = s["positions"], s.get("health", {})

        def worth(units):
            return strength([nr for nr in units if nr in positions], health)

        out = {}
        for squad in self.squads:
            out[squad.enemy] = out.get(squad.enemy, 0) + worth(squad.units)
        beside = {
            enemy: [(tuple(positions[nr]), health.get(nr, FULL)) for nr in units if nr in positions]
            for enemy, units in self.at_hand().items()
        }
        comes = {
            squad.enemy: self.on_the_way_to(squad.enemy, positions, health, s["tick"])
            for squad in self.squads
        }
        storms = self.storms_at(positions, health)
        wounds, opens = dict(self.aims.wounds), tuple(self.sappers)
        declines = tuple(squad.enemy for squad in self.squads if squad.declines)
        home, camps = self._home(s), tuple(self._field(s)[s["me"]])
        meetings = {enemy: tile for enemy, tile in self.aims.meetings.items() if enemy in out}
        tried = {enemy: tuple(plans) for enemy, plans in self.aims.tried.items()}
        his = wounds, comes, opens, declines, home, camps, meetings, tried
        return Front(out, beside, storms, *his)

    def _home(self, s):
        """Who waits at her keep, whom she can raise, and what they are for (joint.Home). The storm she wants all her places for
        stays said while her own part of it is on the way."""
        plan = self.planned[2] if self.planned else None
        aims_ = [plan.more] if plan and plan.more else []
        aims_ += [squad.aim for squad in self.squads if squad.aim and squad.enemy in s["keeps"]]
        says = next((aim.enemy for aim in aims_ if aim.every), None)
        men, ways = strength(self._near(s), s.get("health", {})), self._reaches()
        rate, lords = self.alone.rate, joint.lords(self.alone)
        return joint.Home(men, tuple(s["home"]), s.get("means"), ways, rate, lords, says)

    def _reaches(self):
        """The enemies to whose lords her men find a way without slaves."""
        ways = self.aims.ways.items()
        return tuple(enemy for enemy, (_, _, way) in ways if way and not way.opening)

    def _field(self, s):
        """{place: [joint.Home]} of all who wait in the field for a storm of all her places. Who of her other places stands at a castle
        whose lord has just fallen will wait there, too: that place has not looked since."""
        health, ways = s.get("health", {}), self._reaches()
        camps = dict(s.get("camps") or {})
        for enemy, those in (s.get("beside") or {}).items():
            if those and not self._stands(s, enemy):
                men = sum(left for _, left in those) / FULL
                camps[0] = [*camps.get(0, ()), joint.Home(men, those[0][0], None, ways)]
        camps[s["me"]] = [
            joint.Home(
                strength([nr for nr in camp.units if nr in s["positions"]], health),
                camp.at,
                None,
                ways,
                camp.brings,
                {enemy: camp.brings for enemy in joint.lords(aims.Plan(camp.aim))},
            )
            for camp in self.camps
        ]
        return camps

    @staticmethod
    def _stands(s, enemy):
        """Whether the lord of this enemy still stands."""
        return enemy in s["keeps"] and enemy in s["enemies"]

    def claims(self):
        """The houses they go at, for the slaves of all her places: {house number: 1.0}."""
        return {number: 1.0 for what, number in self.goal.values() if what == "house"}

    def waits(self, s):
        """Her assassins who are not on a strike."""
        out = self.out
        return [nr for nr in s["army"]["melee"] if s["kinds"].get(nr) == ASSASSIN and nr not in out]

    # --- what they set off for, and whom to raise ---

    def plan(self, s):
        """What her men at home do next (aims.Plan), None before the map and the lists are there. Reckoned anew every SURVEY
        ticks, when one of them is gone, when a lord has fallen, when others have set off for an enemy, are at his lord or have
        left him, and when she is told to go at a lord with all of her places."""
        near = self._near(s)
        have = round(strength(near, s.get("health", {})))
        if s.get("houses") is None or s.get("scene") is None:
            return None
        if set(near) <= set(s.get("unsent", ())):
            s = dict(
                s, march=assassin.RUN
            )  # none of them has been sent at an enemy yet, nor has who is still raised
        there = self._others(s)
        stands = (
            {enemy for enemy in s["enemies"] if enemy in s["keeps"]},
            {(enemy, men > 0, gone > 0) for enemy, (men, gone) in there.items()},
            joint.said(s),
        )
        # While her men go at a lord every look counts, and this takes as long as several of them: until that is over, or a lord has
        # fallen, what she has planned holds
        told = self.planned
        if told and self.stood and self.stood[0] == stands[0] and self._storms(s):
            if not told[2].now and 0 <= s["tick"] - told[0] < PLANS:
                return told[2]
        if (
            self.planned is None
            or not 0 <= s["tick"] - self.planned[0] < SURVEY
            or have < self.planned[1]
            or stands != self.stood
        ):
            for camp in self.camps:
                if camp.asked is None or not 0 <= s["tick"] - camp.asked < SURVEY:
                    camp.brings, camp.aim = self._elsewhere(s, camp.units, camp.enemy)
                    camp.asked = s["tick"]
            now = dict(s, opens=self._opens(s), spades=self._spades(s), camps=self._field(s))
            now["soon"] = self.gap
            anew = self._anew_now(s, stands)
            self.alone = self.aims.choose(now, have, there, anew)
            plan = joint.plan(aims, self.aims, now, have, there, self.alone, self.jointly, anew)
            # while there is one whom she has not reckoned for long, the next look goes on with him
            oldest = min((tick for tick, _, _ in self.aims.kept.values()), default=s["tick"])
            self.planned = oldest, have, plan
            self.stood = stands
        return self._hold_down(s, self._small(s, self.planned[2]))

    def _hold_down(self, s, plan):
        """Her plan while men are missing for a lord and everybody waits at her keep: a troop goes at once to his castle and tears down
        whatever gives him room for new people again, or the market where he buys the wood for it. All of it sets out together, as
        many as the best of her aims there asks for, and more than have fallen for one of these that stands. What that holds up of
        his soldiers (raid.hold_up) was lost in the reckoning of what to do meanwhile: there his houses fall with him anyway.
        Five matches of 01.01.2027 at a Saladin (belege/2026-12-31_augen/huetten_und_zuwachs.txt): without a hovel he got 2.4 fighters
        in 1,000 ticks, with two of them 15. In match 13 of that day whoever fell of four was replaced one by one: nine of 14 were
        shot beside the hovel without touching it, and he had 154 fighters at tick 13,500."""
        if plan is None or plan.now or not plan.more or plan.more.what != "lord" or plan.more.every:
            return plan
        enemy = plan.more.enemy
        if aims.felt(s, enemy) >= 1:  # on a human player nobody has measured what it does
            return plan
        fell = [
            self._fell_at(nr, house)
            for nr, house in s["houses"].items()
            if house.owner == enemy and house.holds and not house.burns
        ]
        if not fell:
            return plan
        have = round(strength(self._near(s), s.get("health", {})))
        there = sum(len(squad.units) for squad in self.squads if squad.enemy == enemy)
        few = max(MEN, 1 + max(fell))
        raids = [
            aim
            for aim in self.aims.offered
            if aim.what == "houses" and aim.enemy == enemy and not aim.slaves and aim.men <= have
        ]
        now = max(raids, key=lambda aim: aim.rate, default=None)
        if now is None or there >= few or few > have:
            return plan
        return plan._replace(now=now._replace(men=max(few, now.men)))

    def _storms(self, s):
        """Whether men of hers go at a lord: of this place, or of another one."""
        return any(squad.storm for squad in self.squads) or bool(s.get("stormed"))

    def _opens(self, s):
        """The enemies whose castles slaves are opening: hers, and those of her other places."""
        return {*self.sappers, *(s.get("opens") or ())}

    def _spades(self, s):
        """The slaves at her keep who can open a castle: no raid waits for them (army.Council.spades), and they are not under way to
        one already."""
        gone = {nr for crew in self.sappers.values() for nr in crew.units}
        return [nr for nr in s.get("spades") or () if nr not in gone]

    def offer(self, s):
        """(enemy, how many assassins she wants to have at home, for his "lord" or his "houses") for what is worth waiting
        for them, None when nobody is missing."""
        plan = self.plan(s)
        return (plan.more.enemy, plan.men, plan.more.what) if plan and plan.men else None

    # --- what a peasant is worth where: attack, raid or work (the defence of her keep comes before all of them, army.needs) ---

    @staticmethod
    def _works(s, price=assassin.COSTS):
        """The gold for a tick a peasant brings who stays one: at one of her open workplaces or at the one she would build for him
        ("next"), whichever is more, with the tax he pays ("head"), and with what his price (as an assassin) brings back in her
        castle - as fast as her next building does ("pays", "back"), YIELDS at least."""
        means = s.get("means") or {}
        fast = [1 / means["pays"]] if means.get("pays") else []
        fast += [1 / aims.back(s)] if means.get("back") else []
        costs = price * max([aims.YIELDS, *fast]) if means.get("wants") else 0.0
        there = means.get("jobs", 0.0) / means["open"] if means.get("open") else 0.0
        return costs + max(there, means.get("next", 0.0)) + means.get("head", 0.0)

    @staticmethod
    def _charged(s, aim, missing):
        """The gold for a tick of this aim that her aims have taken off already for what _works holds against it, too (Aims.offers): the
        work that waits while so many are raised, and what their price would bring in her castle. Taken off twice, a raid of one
        man was worth 0.57 gold a tick instead of 0.61 (the checker of 30.12.2026)."""
        gold = aims.holds_up(s, missing)
        if aim.what == "houses" and (s.get("means") or {}).get("wants"):
            gold += aims.rent(missing, aim.work, within=aims.back(s))
        return gold / max(1.0, aim.work + aim.waits)

    def _fights(self, s, plan):
        """The gold for a tick each of the men brings who are missing for what this plan waits for. A lord counts by what he can still do
        her harm with (aims.presses): one who raises nobody any more can wait while her castle grows. And his worth is spread over the
        time the lords of her recorded matches still stood from this tick on ("stands"), when she reckons with less: at tick 500 of match
        20261230T142528Z she reckoned that a Wolf falls within 1,989 ticks of setting off, he fell after tick 15,000, and until then all
        her gold went into 55 assassins and none into an inn."""
        missing = max(1, plan.men - round(strength(self._near(s), s.get("health", {}))))
        gain = plan.gain + self._charged(s, plan.more, missing)
        if plan.more.what == "lord":
            takes = max(1.0, plan.more.work + plan.more.waits)
            stands = (s.get("means") or {}).get("stands") or 0.0
            gain *= takes / max(takes, stands) * aims.presses(s, plan.more.enemy)
            return aims.HELD * gain / missing
        return self.takings.paid(plan.more.enemy, gain / missing)

    def first(self, s):
        """Whether the next peasant is to fight: when he brings more for a tick so (_fights) than at work (_works). It is weighed anew for
        everyone who comes (the owner's word of 30.12.2026: attack, defence, raid or work, each time against each other, work as a rule).
        In match 20261230T154958Z only what the men cost was held against a lord, not the work they were missing at: every peasant who
        came between ticks 254 and 1,414 became an assassin, 24 of them for 1,440 gold. At tick 1,202 she had 5 people, 42 places in her
        houses and 14 empty workplaces, and from tick 4,030 to 6,031 her castle stood still at 67 people
        (belege/2026-12-30_partie-nizar3). `s["means"]`: the gold her castle has a use for ("wants"), how many workplaces are "open", and
        the gold all of them together would bring in a tick ("jobs").
        And what he would bring at a workplace she has yet to put up ("next"). Without that a strike fed itself: every peasant became an assassin, so no workplace was built, so work was worth 0.000 gold a tick. With 40,000 gold
        against a Saladin on 01.01.2027 she had 25 people and 182 fighters at tick 11,200 and had torn down five buildings of his
        (belege/2026-12-31_augen/saladin1_samurai.txt); without a strike she had 579 people at tick 45,000."""
        plan = self.plan(s)
        return bool(plan and plan.men) and self._fights(s, plan) > self._works(s)

    def weighs(self, s):
        """What the next peasant would bring in a tick, for her record: {"work", and "lord" or "houses" when men are missing for one}."""
        plan = self.plan(s)
        fights = {plan.more.what: round(self._fights(s, plan), 4)} if plan and plan.men else {}
        return {"work": round(self._works(s), 4), **fights}

    def _long(self, s, plan):
        """Whether the men who are missing for a lord come only from what her castle has no use for: then it takes long until all of them
        are there. When all of her places go at him together the others wait for hers."""
        lord = plan.men and plan.more.what == "lord" and not plan.more.every
        if not lord or round(strength(self._near(s), s.get("health", {}))) >= plan.men:
            return False
        return self._fights(s, plan) <= self._works(s)

    def _anew_now(self, s, stands):
        """The enemies she reckons anew for her plan at this look: the one she has not looked at for longest, those of whom something has
        changed since, and the one they are about to set off for. One plan against all of them took her seconds, and the game went on
        meanwhile (aims.Aims.choose)."""
        kept, was = self.aims.kept, self.stood
        anew = {self.sure} - {None}
        self.sure = None
        if was is None or was[2] != stands[2]:
            return None
        anew |= {enemy for enemy, _, _ in was[1] ^ stands[1]}
        old = [enemy for enemy in kept if enemy in stands[0] and enemy not in anew and kept[enemy][0] < s["tick"]]
        if old and not anew:
            anew.add(min(old, key=lambda enemy: (kept[enemy][0], enemy)))
        return anew

    def _small(self, s, plan):
        """Her plan while the men for a lord come only so: those who are there go at the houses where he raises and feeds his men, in small
        parties one after the other, and as many more are raised for that as bring more there than at work - by what those who were there
        have really brought, the longer they were there the more (takings.py)."""
        if not self._long(s, plan) or plan.now and plan.now.what == "lord":
            return plan
        have, works = round(strength(self._near(s), s.get("health", {}))), self._works(s)
        raids = [aim for aim in self.aims.offered if aim.what == "houses" and not aim.slaves]
        now = max((a for a in raids if a.men <= have), key=lambda a: a.rate, default=None)
        has = now.rate if now else 0.0

        def left_over(aim):
            missing = aim.men - have
            each = (aim.rate + self._charged(s, aim, missing) - has) / missing
            return missing * (self.takings.paid(aim.enemy, each) - works)

        left = {aim: left_over(aim) for aim in raids if aim.men > have}
        more = max(left, key=left.get, default=None)
        if more and left[more] > 0:
            return aims.Plan(now, more, more.men, more.rate - has, 0, more.rate)
        return plan._replace(now=now)

    def wants_slaves(self, s):
        """(enemy, how many slaves she wants to have at home, to open his castle, how many stand there), None when none is missing."""
        plan = self.plan(s)
        if not plan or not plan.slaves:
            return None
        enemy = next(aim.enemy for aim in (plan.more, plan.now) if aim and aim.slaves)
        return enemy, plan.slaves, len(self._spades(s))

    def waits_against(self):
        """The enemy against whom those at her keep wait for more, None when they wait for nobody."""
        plan = self.planned[2] if self.planned else None
        return plan.more.enemy if plan and (plan.men or plan.slaves) else None

    def _near(self, s):
        """Those who wait at her keep or out at her farms (`s["posted"]`, lookout.py), the nearest first."""
        positions, home, posted = s["positions"], s["home"], s.get("posted") or ()
        near = [nr for nr in self.waits(s) if nr in posted or apart(positions[nr], home) <= JOIN]
        return sorted(near, key=lambda nr: (apart(positions[nr], home), nr))

    # --- what they do ---

    def told(self):
        """What happened at the picture before has been said. Also when she decides nothing at this one: at every view without the
        list of units the end of a storm was said and learnt once more (the thirteenth checker, 27.12.2026)."""
        self.sent, self.waves, self.hunts, self.storms, self.thoughts = [], [], [], [], []
        self.freed, self.lanes, self.foretold, self.weighed = [], [], [], []
        self.thinks = False

    def _next_to_think(self, squad):
        """Whether it is this squad's turn to think at this look: one does at each, those first who were put off at the last one. To
        think took her up to a second for each squad (belege/2026-12-30_partie-nizar4, blick_messen.py), and with all of them at
        one look nobody got out of the arrows for as long as that lasted."""
        first = squad.waited or not any(other.waited and other.inside for other in self.squads)
        squad.waited = self.thinks or not first
        self.thinks = self.thinks or first
        return not squad.waited

    def decide(self, s):
        """[(units, verb, what or where, reason, enemy)] for everybody who is on a strike."""
        self.told()
        if s.get("houses") is None or s.get("scene") is None:
            return []  # without the lists or the map everybody goes on with what he was told last
        self.gap = s["tick"] - self.looked if self.looked is not None else 0
        self.soon = math.ceil(self.gap / assassin.RUN) + 1
        self.ahead = min(AHEAD_AT_MOST, max(AHEAD, self.soon))
        self.looked = s["tick"]
        self._sees_him_march(s)
        self._wounded(s)
        self._fell_waiting(s)
        self._look(s)
        self._beaten(s)
        if not self.begun:
            self._adopt(s)
            self.begun = True
        self._set_off(s)
        self._join(s)
        orders = self._open(s)
        for squad in self.squads:  # those who go on to the next enemy are added at the end
            orders += self._lead(s, squad)
        orders += [self._waits_there(s, camp) for camp in self.camps]
        self._who_waits(s)
        self._weave(s)
        return orders

    def _weave(self, s):
        """Who walks out of sight, or to where he waits for the others, turns every other tile while he is under fire (weave.py).
        Between two of her looks he would stand on each of these tiles: her quick hand leads him from one to the next
        (hands.Press.weave)."""
        known, self.weaves = self.weaves, {}
        for nr, (what, _) in self.goal.items():
            tiles, here = tuple(map(tuple, self.tiles.get(nr, ()))), s["positions"].get(nr)
            if nr in self.entry:  # on his way to the tile where he waits for the others, and no farther
                last = tuple(self.path[nr][-1])
                tiles = tiles[: tiles.index(last) + 1] if last in tiles else ()
            elif what != "out":
                tiles = ()
            if len(tiles) < 2 or here is None or apart(here, tiles[-1]) <= 1:
                continue
            if apart(here, tiles[-1]) <= THERE and s["scene"]().hidden(tuple(here)):
                continue
            if nr in known and known[nr][0] == tiles:
                self.weaves[nr] = known[nr]
            else:
                # with no turn to make he is led all the same: somebody may hold him up on his way
                turns = weave.corners(s["scene"](), tiles, 1 if nr % 2 else -1)
                self.weaves[nr] = tiles, turns or [tiles[-1]]

    def _wounded(self, s):
        """What her men have taken off his lord since the last look, as her quick hand has counted it (`s["blows"]`)."""
        for enemy, lord in (s.get("enemy_lords") or {}).items():
            ticks = (s.get("blows") or {}).get(lord, 0)
            if ticks:
                taken = round(ticks * FIGHT["melee"][ASSASSIN][LORD])
                self.aims.wounds[enemy] = self.aims.wounds.get(enemy, 0) + taken

    def _adopt(self, s):
        """She has come into a match with assassins in the field already: whoever stands nearer to an enemy keep than to hers
        is on a strike there."""
        keeps, positions, out = s["keeps"], s["positions"], {}
        for nr in self.waits(s):
            near = min(
                (place for place in s["enemies"] if place in keeps),
                key=lambda place: (apart(positions[nr], keeps[place]), place),
                default=None,
            )
            if near and apart(positions[nr], keeps[near]) < apart(positions[nr], s["home"]):
                out.setdefault(near, []).append(nr)
        for enemy, units in sorted(out.items()):
            here = positions[raid.middle_of(units, positions)]
            if apart(here, keeps[enemy]) <= CASTLE:
                self.squads.append(Squad(units, enemy, [here], s["tick"], inside=True))
            else:
                self.squads.append(self._squad(s, units, enemy))

    def _squad(self, s, units, enemy, aim=None, onward=False):
        """These assassins on the way to an enemy."""
        route, walk = self._route(s, units, enemy, aim)
        return Squad(units, enemy, route, s["tick"], walk=walk, aim=aim, onward=onward)

    def _set_off(self, s):
        """Those who wait at her keep set off when that brings more than to wait for others (aims.py), or as soon as those are
        there for whom it was worth waiting. Not while everybody is needed at her keep (army.py says so: "held_at_home"; without
        that word, while an enemy stands there) - then they fight there -, and not while an
        army comes at her that would take her keep without them. When it is his moat they need slaves for, these wait for
        nothing else once there are enough of her men."""
        near, health = self._near(s), s.get("health", {})
        self.spades = []
        held = s.get("held_at_home", s["me"] in s["threats"])
        if held:
            self.camps = []  # they come home, too
        if not (near or self.camps) or held:
            return
        have, plan = round(strength(near, health)), self.plan(s)
        aim = self._due(s, plan, have)
        # Who is raised while others are on their way there follows them at once, by the same reckoning: she does not think anew for
        # every man. Until 29.12.2026 he was sent to her farms until the next one, mostly away from the enemy and for up to 370
        # ticks (belege/2026-12-29_partie-1936, lesen_2.txt)
        follows = aim is not None and plan.now is None and have < plan.men and self.forward is not None
        follows = follows and s["tick"] - self.forward < SURVEY
        if aim is not None and self.planned[0] < s["tick"] and not follows:
            self.planned, self.sure = None, aim.enemy  # once more as things stand now, before they go
            plan = self.plan(s)
            aim = self._due(s, plan, have)
        self._break_camps(s, plan, aim)
        if not near:
            return
        if aim is None:
            if plan.slaves and have >= plan.men:
                self.spades = self._spades(s)[: plan.slaves]
            return
        # who is there beyond those it takes waits for the next aim - or comes along when there is none
        go = near
        if plan.now is None or plan.more:
            go = next(
                (
                    near[:number]
                    for number in range(1, len(near))
                    if round(strength(near[:number], health)) >= aim.men
                ),
                near,
            )
        if battle.outmatched_at_home(s, go, FIGHT):
            return
        if aim.slaves:
            opening = self.aims.way(s, aim.enemy, s["home"]).opening
            units = self._spades(s)[: aim.slaves]
            crew = self.sappers[aim.enemy] = sappers.Sappers(s, aim.enemy, units, opening)
            self.lanes.append((aim.enemy, "goes", units, crew))
        squad = self._squad(s, go, aim.enemy, aim)
        if plan.now is None and have < plan.men and not follows:
            self.forward = s["tick"]  # these go ahead of the others (_due)
        waits = plan.now and plan.more and plan.more.what == "lord"
        if waits and plan.more.enemy == aim.enemy and not self._long(s, plan):
            squad.then = plan.more
        self.squads.append(squad)
        self.sent.append(squad)
        self.tally["sent"] += len(squad.units)
        if follows:  # that many fewer are missing now
            left = plan.men - round(strength(go, health))
            self.planned = self.planned[0], 0, plan._replace(men=left)
        else:
            self.planned = None

    def _due(self, s, plan, have):
        """What those at home set off for now (aims.Aim), None while they wait for more of them or for slaves.
        Who waits for more men against a lord does not wait at home: at every new reckoning those who are there set off for the
        tile before his castle where all of hers gather, and wait there for the others (_later counts who is still coming and
        whom she raises). So the way is behind them when the last one is raised. On 29.12.2026 28 of them waited at her keep, 553
        ticks in the middle and 1382 at most, and then walked for some 1370 ticks
        (DD-Berichte/SAI/belege/2026-12-29_partie-1557). Not when slaves have to open his castle first, not when all of her
        places go at once - those are counted where they stand (joint.py) -, not when she can raise the others at once, and not
        when nobody comes to her fire any more."""
        if plan.now or not plan.more:
            return plan.now
        there = have >= plan.men and len(self._spades(s)) >= plan.slaves
        if plan.more.every:  # all of her places at once
            out = self._others(s).get(plan.more.enemy, aims.NOBODY).men
            there = joint.all_there(dict(s, camps=self._field(s)), plan.more, have, out)
            return plan.more if there else None
        # only while the others take time to come: whom she can raise at once goes with them, and for men who never come
        # nobody stands before his castle
        ahead = plan.more.what == "lord" and not (plan.slaves or plan.more.slaves)
        ahead = ahead and not self._long(s, plan)  # then it takes long until they are there
        # how long: reckoned here from what she has (aims.wait) - a plan carries that time only for some of its aims, and on
        # 29.12.2026 her men waited at her keep in a whole match because this looked at the plan's own field
        times = [ticks for ticks in (plan.more.waits, aims.wait(s, plan.men - have)) if ticks > 0]
        ahead = ahead and bool(times) and min(times) < math.inf
        return plan.more if there or ahead else None

    def _break_camps(self, s, plan, aim):
        """Those to whom a lord has fallen go at the next one together with all who are at her keeps, as soon as all of them are enough
        (`aim`: what these set off for now). Until then they wait. When no such storm is worth it they go on to what brings most for
        them alone, and without that they are her fighters at home again.
        Until 27.12.2026 every squad went on by itself, for houses as a rule, or walked home. In the probes 41, 44, 46 and 47 the two
        castles stood 64 tiles apart, 27 to 49 of her men lived when the first lord fell, and the second one fell 5,700 to 10,850 ticks
        later (k133_nach_dem_ersten_lord.py in belege/2026-12-27_klettern)."""
        if plan.more and plan.more.every and aim is None:
            return
        for camp in self.camps:
            goes = camp.aim
            if aim and aim.every:
                goes = aim._replace(men=round(strength(camp.units, s.get("health", {}))))
            if goes:
                self._onward(s, camp.units, goes)
        self.camps = []

    def _open(self, s):
        """What the slaves do who open a castle for them (sappers.py): [(units, verb, where, reason, enemy)]. They go in as soon as
        most of her men who are out against him stand out of sight at his castle, or have waited there for the others. When
        the lane is through these think at once of what to do with it. And when nobody of them is left there is nothing to
        open it for."""
        orders, tick = [], s["tick"]
        for enemy, crew in list(self.sappers.items()):
            squads = [squad for squad in self.squads if squad.enemy == enemy]
            men = sum(len(squad.units) for squad in squads)
            there = sum(len(squad.units) for squad in squads if self._hides(s, squad))
            if there and crew.meets is None:
                crew.meets = tick
            ready = there and (there >= march.TOGETHER * men or tick - crew.meets >= WAIT)
            begun = crew.begun
            orders += [(*one, enemy) for one in (crew.lead(s, ready) if squads else ())]
            if begun is None and crew.begun is not None:
                self.lanes.append((enemy, "begins", list(crew.units), crew))
            if squads and not crew.done:
                continue
            if crew.done:
                tried, opened = self.aims.lanes.get(enemy, (0, 0))
                self.aims.lanes[enemy] = [tried + 1, opened + (crew.done == "open")]
            self.lanes.append((enemy, crew.done or "shut", list(crew.units), crew))
            self.freed += crew.units
            del self.sappers[enemy]
            self.aims.ways.pop(enemy, None)  # his castle is not as it was
            self.planned = None
            for squad in squads:
                squad.next = min(squad.next, tick)
        return orders

    @staticmethod
    def _hides(s, squad):
        """Whether a squad waits at his castle: most of it out of sight, or it has tried to for long enough."""
        if not squad.inside:
            return False
        scene, positions = s["scene"](), s["positions"]
        hidden = sum(scene.hidden(positions[nr]) for nr in squad.units)
        return hidden >= march.TOGETHER * len(squad.units) or s["tick"] >= squad.next + WAIT

    def _join(self, s):
        """Squads that have gathered at the same castle become one: the more go in at once, the less it costs each of them.
        Whoever comes to those who are at his lord already goes in with them."""
        first = {}
        for squad in sorted(self.squads, key=lambda squad: squad.storm is None):
            key = squad.enemy, False
            if not squad.inside or (squad.storm and key in first):
                continue
            # A hunt has its own gathering deadline. Joining it to the house
            # wave would bar everyone else from thinking until the hunt ends.
            if squad.hunts and squad.prey and not (key in first and first[key].storm):
                key = squad.enemy, True
            other = first.setdefault(key, squad)
            if other is not squad:
                other.units += squad.units
                if squad.prey:
                    other.done = max(other.done, squad.done) if other.prey else squad.done
                other.prey |= squad.prey
                other.party |= squad.party
                other.next, other.poor = min(other.next, s["tick"] + RESTS), False
                if other.wave is None or (other.wave == "works" and squad.wave == "gathers"):
                    # Their wave goes on in the squad they come to. Until 29.12.2026 it was lost where that one had none: in a match
                    # of that day four men stood beside the barracks and three other houses for up to 560 ticks, and nobody ever
                    # told them to begin (belege/2026-12-29_partie-2243)
                    other.wave, other.tree, other.hunts = squad.wave, squad.tree, squad.hunts
                    other.limit, other.rate = squad.limit, squad.rate
                self.squads.remove(squad)

    def _look(self, s):
        """What has become of them and of their goals since the picture before."""
        alive, tick, positions = set(s["army"]["melee"]), s["tick"], s["positions"]
        for squad in self.squads:
            left = [nr for nr in squad.units if nr in alive]
            if squad.wave in ("works", "gathers") and not squad.hunts:
                assigned = [nr for nr in squad.units if self.goal.get(nr, (None,))[0] == "house"]
                if assigned and not alive.intersection(assigned):
                    # The last attacker fell. Compare the remaining targets
                    # with the whole free force before assigning individuals.
                    squad.wave, squad.next = None, tick
            self.tally["lost"] += len(squad.units) - len(left)
            if not squad.storm:
                self.takings.lost(squad.enemy, (len(squad.units) - len(left)) * assassin.COSTS)
            squad.units = left
            if squad.storm and not left:
                self._ends(s, squad, "fails")
        self.squads = [squad for squad in self.squads if squad.units]
        there = {nr: squad.enemy for squad in self.squads if not squad.storm for nr in squad.units}
        hopes = {nr: self._hoped(s, squad.aim) for squad in self.squads for nr in squad.units}
        self.takings.look(tick, there, positions, s.get("people") or {}, s["keeps"], hopes=hopes)
        for enemy in set(self.aims.meetings) - {squad.enemy for squad in self.squads}:
            del self.aims.meetings[enemy]
        for camp in self.camps:
            left = [nr for nr in camp.units if nr in alive]
            self.tally["lost"] += len(camp.units) - len(left)
            camp.units = left
        self.camps = [camp for camp in self.camps if camp.units]
        self.avoided = {goal: until for goal, until in self.avoided.items() if tick < until}
        for number in {number for what, number in self.goal.values() if what == "house"}:
            men = [nr for nr, his in self.goal.items() if his == ("house", number)]
            was, now = self.house[number], s["houses"].get(number)
            gone = now is None or (now.kind, now.corner) != (was.kind, was.corner)
            fallen = sum(nr not in alive for nr in men)
            if fallen and not gone:
                self.fell[number] = now.kind, now.corner, self._fell_at(number, now) + fallen
            if gone:
                self.vain.pop(number, None)
                self.fell.pop(number, None)
                beside = any(nr in positions and off(positions[nr], was) <= 2 for nr in men)
                if beside and was.owner in s["keeps"]:
                    # by their blows: one of them stood at it, and it has not gone with his lord
                    self.tally["razed"][was.kind] = self.tally["razed"].get(was.kind, 0) + 1
                    self.takings.took(was.owner, was.felt(aims.felt(s, was.owner)).razed)
            if gone or now.burns:
                self._free(men)
        out = self.out
        self._free([nr for nr in self.goal if nr not in out])
        for nr in sorted(out):
            what, aim = self.goal.get(nr, ("out", None))
            if nr not in s["idle"] or nr in self.entry:  # that is, he waits for the wave
                self.still.pop(nr, None)
                continue
            since = self.still.setdefault(nr, tick)
            if what == "house" and tick - since >= VAIN:
                self._in_vain(nr, aim, tick)
            elif what == "foe" and tick - since >= STUCK:
                self.avoided[self.goal[nr]] = tick + AVOIDED
                self._free([nr])

    @staticmethod
    def _hoped(s, aim):
        """The gold for a tick that was reckoned for each of the men who went at houses, before their price (Aims.offers)."""
        if aim is None or aim.what != "houses" or not aim.men:
            return 0.0
        return aim.gold / max(1.0, aim.work) / aim.men + aims.rent(1, 1, within=aims.back(s))

    def _fell_at(self, number, house):
        """How many have fallen for this house, and it still stands: so many were not enough, and the next time more of them go
        together. In match 20270101T022057Z she reckoned with one man for a hovel beside three archers. Four went there between
        tick 6,761 and 12,598, each of them alone, all four fell, and the hovel stood for 15,250 ticks."""
        kind, corner, men = self.fell.get(number, (None, None, 0))
        return men if (kind, corner) == (house.kind, house.corner) else 0

    def _in_vain(self, nr, number, tick):
        """He stands before a house and gets no blow in: another side of it, or another house. After three of them nobody goes
        there for a while."""
        tried = self.vain.setdefault(number, [])
        tried.append(self.path[nr][-1])
        if len(tried) >= CHECKED:
            self.avoided["house", number] = tick + AVOIDED
            del self.vain[number]
        self._free([nr])

    def _beaten(self, s):
        """An enemy whose lord has fallen while they were out against him: nothing of his is left. They wait there until she has
        reckoned what they do next (_break_camps)."""
        gone = [squad for squad in self.squads if not self._stands(s, squad.enemy)]
        for squad in gone:
            if squad.storm:
                self.tally["lords"] += squad.storm.beside is not None
                self._ends(s, squad, "wins")
            self.squads.remove(squad)
            self._free(squad.units)
            here = s["positions"][raid.middle_of(squad.units, s["positions"])]
            self.camps.append(Camp(squad.units, squad.enemy, here))
            # she may have reckoned for this picture already, without them (offer)
            self.planned = None

    @staticmethod
    def _waits_there(s, camp):
        """The order of those who wait where a lord has fallen: all of them at one tile where nobody sees them."""
        scene = s["scene"]()
        if not scene.hidden(camp.at):  # who waits unseen stays where he is: they do not walk about before every soldier of his
            camp.at = tuple(scene.out(camp.at, PRICE)[-1])
        return sorted(camp.units), "move", camp.at, "strike_holds", camp.enemy

    # --- how soon his lord has fallen, from here ---

    @staticmethod
    def _means(s):
        """What each of her places raises new men with (aims.over)."""
        homes = (s.get("homes") or {}).values()
        found = [s.get("means"), *(home.means for home in homes)]
        return [means for means in found if means]

    def _anew(self, s, enemy, men=0.0):
        """In how many ticks his lord has fallen and she is as strong again as before when she begins anew: with as many men as is
        best by what she and her other places have reckoned for their keeps last (aims.Aims.tried, `s["tried"]`): so all of them
        find the same. So many of them are there already, and those who stand at her keeps come along. Some of those who wait there
        fall in the meantime (_worn). It takes STRONGER times as many as are there: what no more of them would do from her keep,
        these do from here, and sooner. Until 27.12.2026 any number would do: in team probe 64 she had 59 men at the Wolf's, 30 of
        them ran in, and the other 29 left him at that very look."""
        if self.anew.get("tick") != s["tick"]:
            self.anew = {"tick": s["tick"]}
        key = enemy, round(men, 1)
        if key not in self.anew:
            if enemy not in self.aims.tried:
                self.aims.storms(s, enemy, s["home"], 0)
            means, homes = self._means(s), (s.get("homes") or {}).values()
            falls = men * self._worn(enemy) / FULL
            men += strength(self._near(s), s.get("health", {})) + sum(home.men for home in homes)
            there, found = [joint.Home(0, (), one) for one in means], []
            plans = [*self.aims.tried.get(enemy, ()), *(s.get("tried") or {}).get(enemy, ())]
            for many, work, chance, lost in plans:
                if many < STRONGER * key[1]:
                    continue
                waits = joint.ready(many - men, there, COSTS, aims.PAYS_BACK, falls)
                waits = min(waits, aims.again(means, many - men, falls))
                found.append(aims.over(means, waits, work, chance, lost))
            nothing = math.inf if plans else aims.PAYS_BACK
            self.anew[key] = min(found, default=nothing)
        return self.anew[key]

    def _worn(self, enemy):
        """The health each of those who wait at his castle loses in a tick, by what they have lost there since they came: she begins with
        what it was in earlier matches (WEARS), and that weighs as much as so many ticks of theirs (MAN_TICKS)."""
        lost, stood = self.worn.get(enemy, (0.0, 0.0))
        return (WEARS * MAN_TICKS + lost) / (MAN_TICKS + stood)

    def _fell_waiting(self, s):
        """What those have lost since the look before who waited at a castle then, for a storm or for something to do (_worn)."""
        since, waited = self.waited
        health, positions = s.get("health", {}), s["positions"]
        for enemy, those in waited.items():
            lost, stood = self.worn.get(enemy, (0.0, 0.0))
            has = {nr: health.get(nr, FULL) if nr in positions else 0.0 for nr in those}
            lost += sum(max(0.0, had - has[nr]) for nr, had in those.items())
            self.worn[enemy] = lost, stood + len(those) * (s["tick"] - since)

    def _who_waits(self, s):
        """Those who wait at a castle after this look, for the next one (_fell_waiting). When nobody of hers is there any more, what it cost
        to wait there is forgotten."""
        there = {}
        for squad in self.squads:
            if squad.inside:
                these = there.setdefault(squad.enemy, {})
                if not squad.storm:
                    waits = (nr for nr in squad.units if self.goal.get(nr, ("out",))[0] == "out")
                    these |= {nr: s.get("health", {}).get(nr, FULL) for nr in waits}
        self.waited = s["tick"], there
        self.worn = {enemy: found for enemy, found in self.worn.items() if enemy in there}

    def _over(self, s, enemy, reckoned, troop, begins=0.0, dear=False):
        """The same when these go at him in so many ticks (`reckoned`: aims.Aims.expect of that): when he does not fall to them she
        begins anew. `dear`: who falls counts at the last lord, too, for the owner wants as few losses as possible. Only where she
        chooses between now, later and another way in: a storm that is being won nobody leaves for that. Without it 87 went at the last
        one with a chance of 0.56 and 69 losses reckoned, while 69 more were on their way (match 20270101T021216Z)."""
        _, chance, lost, ticks = reckoned
        men = sum(left for _, left in troop) / FULL
        # whoever falls of those to whom he falls is raised anew - when another lord stands, or when she weighs one storm against another
        # (`dear`)
        free = aims.last(s, enemy) and not dear
        fallen = 0.0 if free else max(0.0, lost - (1 - chance) * men)
        until = begins + ticks + aims.again(self._means(s), fallen)
        return until + (1 - chance) * self._anew(s, enemy) if chance < 1 else until

    def _pays(self, s, enemy, reckoned, troop, begins=0.0, kept=None):
        """Whether he falls sooner when these go at him than when they are kept for a stronger storm. `kept`: when only so many of them can
        be: the men of another place have gone in already."""
        men = sum(left for _, left in (troop if kept is None else kept)) / FULL
        # To keep them is never worse than to begin anew without them. _anew alone does not know that: with these men there it asks for
        # a stronger storm, and where she has reckoned none, or only a far one, to lose them seemed sooner than to keep them. In a
        # match of 29.12.2026 five of seven storms began with no chance at all (belege/2026-12-29_partie-mauer)
        kept_for = min(self._anew(s, enemy, men), self._anew(s, enemy))
        return self._over(s, enemy, reckoned, troop, begins) < kept_for

    def _elsewhere(self, s, units, enemy):
        """(The gold for a tick, the aims.Aim) of what brings most for these men at any other enemy from where they are; (0, None) when
        nothing does. Where some of them have just been it is no more for a man than they found there: from afar it looks
        better, and so they ran to and fro between two castles without tearing anything down."""
        here, found = tuple(s["positions"][raid.middle_of(units, s["positions"])]), []
        others = self._others(s, units)
        s = dict(s, means=None, anew=self._means(s))  # these men and nobody else
        have = max(1, round(strength(units, s.get("health", {}))))
        for place in s["enemies"]:
            if place != enemy and place in s["keeps"]:
                when, men, rate = self.found.get(place, (-math.inf, 1, 0.0))
                most = rate * have / men if s["tick"] - when < AVOIDED else math.inf
                for aim in self.aims.offers(s, place, here, have, others.get(place, aims.NOBODY)):
                    # so many more of them may bring down a lord whom those could not
                    known = aim.what == "houses" or have <= men
                    found.append((min(aim.rate, most) if known else aim.rate, aim))
        return max(found, key=lambda one: (one[0], one[1].rate), default=(0.0, None))

    def _onward(self, s, units, aim):
        """These go on from one castle to the next."""
        squad = self._squad(s, units, aim.enemy, aim, onward=True)
        self.squads.append(squad)
        self.sent.append(squad)

    def _free(self, units):
        for nr in list(units):
            for his in (
                self.goal,
                self.path,
                self.tiles,
                self.there,
                self.back,
                self.entry,
                self.still,
                self.charges,
                self.works,
            ):
                his.pop(nr, None)
            self.razes.discard(nr)

    def _send(self, nr, goal, path=(), tiles=(), back=(), there=()):
        """He goes at this from now on: over these stations, that is over these tiles, and out of sight over those. `there`: the tiles to
        where he waits for the others first."""
        self._free([nr])
        self.goal[nr], self.there[nr] = goal, list(there)
        self.path[nr], self.tiles[nr], self.back[nr] = list(path), list(tiles), list(back)

    def _houses(self, s, enemy):
        """The houses of his that may be torn down: they stand, no lord is near and nobody has stood before them in
        vain. Each is worth what he feels of it. Until 27.12.2026 only a wave was reckoned so: in team probe 61 thirty of 63 men who
        should have gone at Saladin tore down farms of his for 2,500 ticks, one here and one there."""
        lords, part = list(s["lord_tiles"].values()), aims.felt(s, enemy)
        return {
            nr: house if part == 1 else house.felt(part)
            for nr, house in s["houses"].items()
            if house.owner == enemy
            and house.kind != raid.CAMP
            and not house.burns
            and ("house", nr) not in self.avoided
            and all(off(lord, house) > LORDS_REACH for lord in lords)
        }

    def _foes(self, s):
        """The enemy fighters they may go at: {unit: tile}. Nobody who stands beside his lord, and no shooter near him: they
        stand on the keep, and nobody has got at one of them there."""
        lords, kinds = list(s["lord_tiles"].values()), s["hostile_kinds"]
        return {
            nr: tile
            for nr, tile in s["hostile"].items()
            if kinds.get(nr) in FIGHT["health"]
            and kinds[nr] != LORD
            and nr not in s.get("unreachable", ())
            and ("foe", nr) not in self.avoided
            and all(
                apart(tile, lord) > (INSIDE if kinds[nr] in SHOOTERS else LORDS_REACH)
                for lord in lords
            )
        }

    def _lead(self, s, squad):
        """The orders of one squad."""
        houses = self._houses(s, squad.enemy)
        # a house his lord has come to is nobody's goal any more, nor is one of the enemy they come from
        self._free(
            [
                nr
                for nr in squad.units
                if self.goal.get(nr, ("foe",))[0] == "house" and self.goal[nr][1] not in houses
            ]
        )
        if squad.storm and squad.storm.runs:
            self._puts_out(s, squad)
        else:
            self._meet(s, squad)
        self._gathers(s, squad)
        if not squad.inside:
            self._on_the_way(s, squad, houses)
        if squad.inside:
            self._at_his_castle(s, squad, houses)
        orders, loose = {}, []
        for nr in squad.units:
            if nr in self.goal:
                orders.setdefault(self._step(s, nr, squad), []).append(nr)
            else:
                loose.append(nr)
        found = squad.stations(s["positions"], loose, THERE, self._leads(s, squad), self.soon)
        for station, men in found.items():
            orders.setdefault(("move", station, "strike_gathers"), []).extend(men)
        return [
            (sorted(men), verb, aim, why, squad.enemy) for (verb, aim, why), men in orders.items()
        ]

    def _step(self, s, nr, squad):
        """(verb, what or where, reason) for a man of this squad with a goal: from station to station, and then to work."""
        (what, aim), here = self.goal[nr], s["positions"][nr]
        way, storm_ = self.path[nr], squad.storm
        self.charges.pop(nr, None)
        if nr in self.works:
            until, house = self.works[nr]
            waits = storm_ and not storm_.runs and s["tick"] < until
            if waits and house in s["houses"] and not s["scene"]().marks(tuple(here)):
                return "raze", house, "strike_house"
            del self.works[nr]
        if what == "foe" and not way:
            return "attack", aim, "strike_guards"
        while len(way) > 1 and (apart(here, way[0]) <= self.ahead or self._past(nr, here, way[0])):
            if what == "lord" and self._fire_shortcut(s, here, way[0], way[1]):
                break
            del way[0]
        if nr in self.entry:
            stations, _, start = self.entry[nr]
            near = len(way) == 1 and apart(here, way[0]) <= self.ahead
            if near and stations and self._fire_shortcut(s, here, way[0], stations[0]):
                near = False
            # the look nearest to his turn is his turn: waiting for the one after it made him late by up to a whole look
            if start is None or s["tick"] + self.gap / 2 < start or not near:
                return "move", way[0], "strike_waits" if near else "strike_covers"
            way = self.path[nr] = stations
            del self.entry[nr]
        if what == "foe":
            # he may have come at them: whoever is near enough goes at him from where he is
            if len(way) > 1 and apart(here, s["hostile"].get(aim, way[-1])) > HELP:
                return "move", way[0], "strike_hunts"
            return "attack", aim, "strike_hunts"
        if what == "lord":
            if len(way) > 1:
                return "move", way[0], "strike_lord"
            door = storm_ and storm_.door
            if door and door[0] in s["houses"] and door[1].cost(here) is None:
                return "raze", door[0], "strike_lord"  # he is still outside
            # The last stretch he goes the game's way: to wherever his lord stands by then. Who has not been sent at an enemy since he
            # was raised runs, and he does so until he hears the order to strike: her quick hand gives it to him before the lord
            # (hands.Press). Over a wall no order to walk leads him
            stands = s["lord_tiles"].get(squad.enemy)
            if stands and way and here != way[0] and s.get("scene") is not None:
                scene = s["scene"]()
                if scene.area_heat and scene.area_cost(here, stands, attack=True) > scene.area_cost(here, way[0]):
                    return "move", way[0], "strike_lord"
            runs = nr in s.get("unsent", ()) and storm_ and not storm_.over
            if runs and stands and apart(here, stands) > STRUCK_FROM:
                self.charges[nr] = tuple(stands)
                return "move", self.charges[nr], "strike_lord"
            return "attack", aim, "strike_lord"
        if what == "out":
            if len(way) > 1 or apart(here, way[0]) > THERE:
                return "move", way[0], "strike_leaves"
            return "move", way[0], "strike_holds" if squad.over else "strike_waits"
        if nr not in self.razes:
            if way and not march.comes_to(here, way, self.house[aim], nr in s["idle"], self.ahead):
                return "move", way[0], "strike_covers"
            self.razes.add(nr)
        return "raze", aim, "strike_house"

    @staticmethod
    def _fire_shortcut(s, here, station, onward):
        """Whether issuing the next move from here would take more fire than reaching the station first."""
        if here == station or s.get("scene") is None:
            return False
        scene = s["scene"]()
        if not scene.area_heat:
            return False
        direct = scene.area_cost(here, onward)
        if not direct:
            return False
        return direct > (
            scene.area_cost(here, station) + scene.area_cost(station, onward)
        )

    def _past(self, nr, here, station):
        """Whether one who turns on his way (_weave) has gone by this station of it: he does not come over its tile."""
        tiles = self.weaves.get(nr, ((), ()))
        if not tiles[1] or tuple(station) not in tiles[0]:
            return False
        near = min(range(len(tiles[0])), key=lambda n: (apart(tiles[0][n], here), -n))
        return near >= tiles[0].index(tuple(station))

    # --- the way there ---

    def _meeting(self, s, enemy, units, every=0):
        """The tile on which all of hers gather who go at this lord, those of her other places, too (aims.Aims.meeting): so all of them
        go at him from one point and hear one order. The first of her places that sends somebody chooses it, the others take it; when
        there are two after all, the one of the place with the lowest number counts. When his soldiers have come near to it, or no
        way in leads from it any more, it is chosen anew. None when there is none: then each gathers where its own way comes in
        sight. `every`: all her places have agreed on this storm, so whoever waits at their keeps comes, too."""
        lord, tick = s["lord_tiles"].get(enemy), s["tick"]
        if lord is None or enemy in self.sappers:
            return None
        scene, known, now = s["scene"](), self.aims.meetings, (enemy, s.get("gone", 0))
        told = {place: tiles.get(enemy) for place, tiles in (s.get("meetings") or {}).items()}
        told[s["me"]] = known.get(enemy)
        for _, tile in sorted(told.items()):
            if tile and scene.quiet(tile) and self.aims.way_in(scene, tile, lord):
                tile = self._nearer(s, enemy, units, every, tile, known.get(enemy))
                break
        else:
            if tick < self.nowhere.get(now, 0):
                return None
            tile = self._gathering(s, enemy, units, every)
            self.chosen[enemy] = tick
        known.pop(enemy, None)
        if tile:
            known[enemy] = tile
        else:
            self.nowhere[now] = tick + PLANS
        return tile

    def _gathering(self, s, enemy, units, every):
        """The best tile for all who come to gather on (aims.Aims.meeting), None without one. The tiles it looked at, each with the way
        in from there, go into the book."""
        men, starts = self._comers(s, enemy, units, every)
        tile = self.aims.meeting(s, enemy, starts, men)
        looked = [
            self._way(s["scene"](), (book.TO, tuple(at)), entry, -costs, men)
            for at, entry, costs in self.aims.spots
        ]
        if looked:
            best = next((n for n, way in enumerate(looked) if way.goal[1] == tile), None)
            self.weighed.append(book.Weighed(sorted(units), enemy, looked, best))
        return tile

    def _nearer(self, s, enemy, units, every, tile, own):
        """The tile they gather on, or a better one nearer to his lord: every PLANS ticks she looks for it anew. On 30.12.2026 she had
        chosen it for nine men, 49 tiles before him, and 37 set off from there 7,800 ticks later; by then there was one 34
        tiles before him (belege/2026-12-30_partie-heimweg, wann_gewaehlt.txt and platz_40.txt)."""
        tick, lord = s["tick"], s["lord_tiles"][enemy]
        if tile != own or tick < self.chosen.setdefault(enemy, tick) + PLANS:
            return tile
        self.chosen[enemy] = tick
        found = self._gathering(s, enemy, units, every)
        nearer = found and apart(found, lord) < apart(tile, lord) - aims.SAME
        # and nobody goes on waiting where a shooter has got a line to him since
        return found if nearer or (found and not s["scene"]().covered(tile)) else tile

    def _comers(self, s, enemy, units, every):
        """(How many go at this lord, the tiles from where they come): these, her other squads out against him, those of her other places
        at his castle, and who waits for this storm somewhere else (joint.with_her). Those near to each other come from one tile, and
        the tile from which most of them come is the first."""
        positions, mates = s["positions"], self._mates(s, enemy)
        squads = [squad.units for squad in self.squads if squad.enemy == enemy]
        groups = [those for those in (units, *squads) if those]
        found = [(tuple(positions[raid.middle_of(its, positions)]), len(its)) for its in groups]
        found += [(tuple(tile), 1) for tile, _ in mates]
        others = [home for home in joint.with_her(s, enemy) if every and home.men >= 1]
        found += [(tuple(home.at), home.men) for home in others]
        starts = {}
        for tile, men in found:
            near = next((other for other in starts if apart(tile, other) <= THERE), tile)
            starts[near] = starts.get(near, 0) + men
        there = {nr for those in groups for nr in those}
        number = round(len(there) + len(mates) + sum(home.men for home in others))
        return number, sorted(starts, key=lambda tile: -starts[tile])[:COMERS]

    def _route(self, s, units, enemy, aim=None):
        """The stations on the way to the tile where they gather, and its tiles: the one on which all of hers gather who go at his lord
        (_meeting), else the last tile out of sight on the way to him, or to the nearest of his houses. From there they think
        again (_think)."""
        here = tuple(s["positions"][raid.middle_of(units, s["positions"])])
        scene, houses, keep = s["scene"](), self._houses(s, enemy), s["keeps"][enemy]
        opening = self.sappers[enemy].plan if enemy in self.sappers else None
        way = None
        if not houses or (aim and aim.what == "lord"):
            self._meeting(s, enemy, units, aim.every if aim else 0)
            way = self.aims.way(s, enemy, here, opening)
        if way:
            return scene.stations(way.walk, PRICE, cover.STAGE) or [way.walk[-1]], way.walk
        if not houses:
            return [here], [here]
        doors = [
            min(sides, key=lambda side: (apart(side[1], here), side[1]))[1]
            for sides in map(scene.sides, houses.values())
            if sides
        ]
        way = scene.march(here, doors, keep)
        if way:
            way = way[: aims.unseen(scene, scene.ahead(way)) + 1]
        else:  # walls all around: as near as they come to him
            tree = scene.tree(here, PRICE)
            near = [tile for tile in tree.reached() if scene.hidden(tile)] or [here]
            way = tree.way(min(near, key=lambda tile: (apart(tile, keep), tile)))
        return scene.stations(way, PRICE, cover.STAGE) or [here], way

    def _leads(self, s, squad):
        """Which station of its way a man of this squad is told to go to (march.March.stations): the last one to which the game leads him
        from where he is for hardly more than over those between (cover.MORE). With an order for each of them they stood at every
        station until her next look, and needed 15 to 29 ticks a tile instead of 12 (belege/2026-12-27_klettern, probes 39 to 42)."""
        known = []

        def leads(here, at):
            for tile, first, to in known:
                if first == at and apart(tile, here) <= SAME:
                    return to
            scene, route, walk = s["scene"](), squad.route, squad.walk

            def costs(tiles):
                return scene.costs(tiles, PRICE)

            first, to = scene.way(ASSASSIN, here, route[at]), len(route) - 1
            there, begin = costs(first.tiles) if first else math.inf, walk.index(route[at])
            while to > at:
                way = scene.way(ASSASSIN, here, route[to])
                most = cover.MORE * (there + costs(walk[begin : walk.index(route[to]) + 1]))
                if way and costs(way.tiles) <= most:
                    break
                to = at + (to - at) // 2
            known.append((here, at, to))
            return to

        return leads

    def _gathers(self, s, squad):
        """On which tile they gather as things stand at this look: that of all of hers (_meeting), when they go at his lord themselves
        or others of hers do. Whoever is on the way to another one goes there from where he is."""
        lord = squad.aim and squad.aim.what == "lord"
        others = (squad.enemy in tiles for tiles in (s.get("meetings") or {}).values())
        known = squad.enemy in self.aims.meetings or any(others)
        if squad.storm or not (lord or (squad.inside and known)):
            return
        squad.meeting = self._meeting(s, squad.enemy, squad.units, squad.aim.every if lord else 0)
        if squad.meeting is None or squad.meeting == squad.gather:
            return
        if squad.inside:
            squad.route, squad.walk, squad.at = [squad.meeting], [squad.meeting], {}
        else:
            self._anew_on_the_way(s, squad)

    def _anew_on_the_way(self, s, squad):
        """Another way to his castle, from where they are now."""
        again = self._squad(s, squad.units, squad.enemy, squad.aim)
        squad.route, squad.walk, squad.at, squad.planned = again.route, again.walk, {}, s["tick"]
        if again.far < squad.far:  # who gets no nearer goes in as he is, sooner or later
            squad.far, squad.sent = again.far, s["tick"]

    def _on_the_way(self, s, squad, houses):
        """Until they are all where they gather. Who goes for his houses and comes by one where nobody sees him tears it down; on
        the way to his lord they lose no time, and when they are near they go straight on at him."""
        positions = s["positions"]
        near = min(apart(positions[nr], squad.gather) for nr in squad.units)
        if near <= NEARLY and not squad.asked and squad.aim and squad.aim.what == "lord":
            squad.asked = True
            if self._straight_on(s, squad):
                return
        if s["tick"] - squad.planned >= PLANS and near > NEARLY:
            self._anew_on_the_way(s, squad)  # he has built on since they set off
        by = {
            nr: house
            for nr, house in houses.items()
            if any(off(positions[man], house) <= NEAR_BY for man in squad.units)
            and not (squad.aim and squad.aim.what == "lord")
        }
        if by:
            scene = s["scene"]()
            by = {
                nr: house
                for nr, house in by.items()
                if any(scene.hidden(tile) for _, tile in scene.sides(house))
            }
            most = len(squad.units) - math.ceil(march.TOGETHER * len(squad.units))
            self._next(s, squad, by, NEAR_BY, most)
        there = [nr for nr in squad.units if nr not in self.goal]
        squad.inside = squad.gathered(positions, s["tick"], there, THERE, WAIT, WALK)
        squad.next = s["tick"]  # from now on they wait until most of them are out of sight
        alone = not squad.meeting and near <= NEARLY
        if not squad.inside and alone and not s["scene"]().hidden(squad.gather):
            # his soldiers walk about, and he gets more of them: who waits there for the others is seen by now
            squad.back_to(s["scene"]().out(squad.gather, PRICE))

    def _straight_on(self, s, squad):
        """Whether they go on at his lord without a halt where they wanted to gather. She thinks of it while they still walk, with
        all of them from where each of them is: when that brings more than to wait for those who come later, everybody goes
        on to the last tile out of sight, and there the first ones wait until most of them are there (_press). In probe 24
        (27.12.2026) two troops stood before his castle for 550 and 600 ticks while she reckoned, and it grew."""
        enemy, (lord, unit) = squad.enemy, self._his_lord(s, squad.enemy)
        men = [nr for nr in squad.units if nr not in self.goal]
        if lord is None or not men or enemy in self.sappers:
            return False
        scene, keep = s["scene"](), s["keeps"][enemy]
        around = keep, max(FIELD_ROUND, apart(squad.gather, keep) + THERE)
        press = self._storm(s, squad, scene, squad.gather, around, unit, lord, men)
        if press is None or not self._pays(s, enemy, press.reckoned, press.men, press.meets, press.all[0]):
            return False
        if press.reckoned[1] < LIKELY or not self._again(s, enemy, unit, press.all[0]):
            return False
        nothing = Wave({}, 0.0, 0.0, 0.0, {})
        if press.brings < self._later(s, squad, nothing, press, men):
            return False
        squad.inside = True
        self._go_at_him(s, squad, scene, press, men)
        return True

    @staticmethod
    def _guards(s, enemy):
        """How many fighters stand at his castle."""
        return sum(((s.get("defence_kinds") or {}).get(enemy) or {}).values())

    def _again(self, s, enemy, unit, troop):
        """Whether these may begin a storm at this lord. After she has left him because it did not pay, only with more men than those
        were, or when he has fewer fighters than then. In a match of 29.12.2026 the same 24 men began five storms at one lord
        between ticks 3136 and 5450 and left each of them, the last two after 15 and 20 ticks: up to his keep and down again,
        and it burnt there (DD-Berichte/SAI/belege/2026-12-29_partie-1725/stuerme.txt)."""
        before = self.left_him.get(unit)
        men = round(sum(left for _, left in troop) / FULL)
        return before is None or men > before[0] or self._guards(s, enemy) < before[1]

    def _his_lord(self, s, enemy):
        """(The tile his lord stands on, his number in the list of units) - (None, None) when nobody gets at him."""
        lord, unit = s["lord_tiles"].get(enemy), (s.get("enemy_lords") or {}).get(enemy)
        if not lord or not unit or unit in s.get("unreachable", ()):
            return None, None
        return (None, None) if ("lord", unit) in self.avoided else (lord, unit)

    # --- at his castle ---

    def _at_his_castle(self, s, squad, houses):
        """Out of sight they think of what to do next, and whoever has nothing to do goes there."""
        tick, positions = s["tick"], s["positions"]
        if squad.storm:
            self._press(s, squad)
        # when another place of hers goes at his lord they come along at once
        stormed = squad.enemy in (s.get("stormed") or ())
        if stormed and not squad.called and not squad.storm and self._at_call(squad):
            squad.called = True
            self._think(s, squad, houses)
        squad.called = squad.called and stormed
        squad.declines = squad.called and not squad.storm
        if squad.wave == "gathers":
            self._begin(s, squad)
        # who has hunted goes out of sight again, to the others
        if squad.wave == "works" and not squad.hunts:
            self._next(s, squad, houses)
        at_work = squad.storm or any(self.goal.get(nr, ("",))[0] == "house" for nr in squad.units)
        if squad.wave and not at_work and not squad.prey:
            squad.wave, squad.next, squad.hunts = None, tick + RESTS, False
        # while some are at work at houses they go on thinking of his lord. While slaves of hers wait for them to open his castle, or are
        # at it, they stay out of sight
        crew = self.sappers.get(squad.enemy)
        opens = crew and (crew.waits or crew.begun is not None)
        # and while they gather for a wave: on 29.12.2026 she did not weigh a storm for 1,200 ticks
        busy = squad.wave == "storms" or (squad.wave == "gathers" and squad.hunts)
        if not busy and tick >= squad.next and not opens:
            scene = s["scene"]()
            free = [nr for nr in squad.units if self.goal.get(nr, ("out",))[0] == "out"]
            unseen = scene.quiet if squad.meeting else scene.hidden
            hidden = sum(unseen(positions[nr]) for nr in free)
            ready = hidden >= march.TOGETHER * len(free) or tick >= squad.next + WAIT
            if ready and self._next_to_think(squad):
                self._think(s, squad, houses)
        if squad.inside:
            self._rest(s, squad)

    def _think(self, s, squad, houses):
        """What brings most for their time from here: all of them at his lord now, those who are at work at his houses, too; the best
        wave at his houses; either of the two when those are there who are still coming, with the wave in the meantime; or
        another enemy. When nothing does they stay where nobody sees them and think again later. The men of her other places
        who are at this castle are counted, too: when one of them begins all of them go."""
        tick, positions, enemy = s["tick"], s["positions"], squad.enemy
        squad.next, squad.poor = tick + WAVES, True
        men = self._at_call(squad)
        free = [nr for nr in men if self.goal.get(nr, ("out",))[0] == "out"]
        if not men:
            return
        scene, keep = s["scene"](), s["keeps"][enemy]
        middle = raid.middle_of(free or men, positions)
        root = tuple(positions[middle])
        # some are at work already at what stood beside the way, and those of her other places at theirs
        taken = {nr for nr, chance in s.get("claimed", {}).items() if chance >= 1} | set(
            self.claims()
        )
        sides = {
            nr: [side for side in scene.sides(house) if side[1] not in self.vain.get(nr, ())]
            for nr, house in houses.items()
            if nr not in taken
        }
        wanted = [[tile for _, tile in tiles] for tiles in sides.values() if tiles]
        wanted += [[positions[nr]] for nr in men]
        lord, unit = self._his_lord(s, enemy)
        around, his = (keep, max(FIELD_ROUND, apart(root, keep) + THERE)), {}
        if free and not squad.wave:
            found = self._prey(s, scene, enemy)
            pursued = self.shot_at.union(*(other.prey for other in self.squads))
            his = {nr: tile for nr, tile in found.items() if nr not in pursued}
            wanted += [scene.strikes_at(tile) for tile in his.values()]
        tree = scene.tree(root, PRICE, wanted, within=around) if not squad.wave else None
        wave_ = (
            self._wave(s, scene, tree, sides, houses, free, enemy)
            if tree
            else Wave({}, 0.0, 0.0, 0.0, {})
        )
        press = self._storm(s, squad, scene, root, around, unit, lord, men) if lord else None
        thought = Thought(sorted(men), press)
        self.thoughts.append((enemy, thought))
        if lord and press is None:  # one who is shut in may not keep the others from it
            other = max(men, key=lambda nr: (apart(positions[nr], root), nr))
            root = tuple(positions[other])
            press = thought.press = self._storm(s, squad, scene, root, around, unit, lord, men)
        kept = press and (press.all[0][: press.all[1]] if squad.called else press.all[0])
        pays = press and self._pays(s, enemy, press.reckoned, press.men, press.meets, kept)
        pays = pays and (squad.called or (press.reckoned[1] >= LIKELY and self._again(s, enemy, unit, press.all[0])))
        if squad.called and pays:
            thought.does = "storm"
            self._go_at_him(s, squad, scene, press, men)
            return
        now = press.brings if pays else 0.0
        then = self._later(s, squad, wave_, press, men) if press else 0.0
        by_wave = wave_.gain / wave_.ticks if wave_.count else 0.0
        at_them, hunted = (
            self._hunt(s, squad, scene, tree, his, press, free) if his else (0.0, None)
        )
        thought.now, thought.later, thought.wave, thought.hunt = now, then, by_wave, at_them
        thought.comes = self._coming(s, squad)
        # his houses fall with him: what they bring by themselves lets him wait only as far as he may live on
        lives = 1 - press.reckoned[1] if press else 1.0
        if squad.wave:  # they go on with that, or all of them go at his lord
            if now > max(then, lives * self._at_work(s, squad, houses)):
                thought.does = "storm"
                self._go_at_him(s, squad, scene, press, men)
            return
        best, leave = (
            max(now, then, by_wave, at_them),
            self._can_leave(s, scene, squad, free or men),
        )
        worth = max(1, round(strength(men, s.get("health", {}))))
        if middle in leave:  # what those find who are shut in tells nothing about his castle
            self.found[enemy] = tick, worth, best
        away = None
        if leave and len(free) == len(squad.units) and enemy not in self._opens(s):
            there, away = self._elsewhere(s, leave, enemy)
            thought.elsewhere = there
        if away and there > best:
            thought.does = "leave"
            # they come back only for more than this
            self.found[enemy] = tick, max(1, round(strength(leave, s.get("health", {})))), best
            self._turn(s, squad, leave, away)
        elif now > 0 and now >= max(then, lives * by_wave, at_them):
            thought.does = "storm"
            self._go_at_him(s, squad, scene, press, men)
        elif hunted and at_them > max(then, by_wave):
            thought.does = "hunt"
            self._go_hunting(s, squad, scene, tree, hunted, free)
        elif wave_.count and self._covered(enemy, wave_):
            # her shooters are at those of his who would hit them there: they go in when these are gone
            thought.does, squad.poor, squad.next = "covered", False, tick + RESTS
        elif wave_.count:
            thought.does = "wave"
            self._go_in(s, squad, scene, tree, wave_, houses, free)
        else:
            squad.poor = then <= 0
            if middle in leave:
                # from afar his houses looked worth it. For so many they are not: that tells nothing about more of them. Until
                # 01.01.2027 it did, and three who were left over there kept 69 at her keep (match 20270101T015335Z)
                until, men_there = self.aims.bare.get(enemy, (0, 0))
                self.aims.bare[enemy] = tick + AVOIDED, max(worth, men_there if until > tick else 0)

    def _covered(self, enemy, wave_):
        """Whether this wave brings more for its time when it waits until her shooters have shot his down (escort.py). It cannot
        save more than it would have lost."""
        ticks, saves = self.covered.get(enemy, (0.0, 0.0))
        saves = min(saves, wave_.lost * GOLD)
        return saves > 0 and (wave_.gain + saves) / (ticks + wave_.ticks) > wave_.gain / wave_.ticks

    def _at_work(self, s, squad, houses):
        """The gold for a tick those of them bring who are at work at his houses."""
        at = {}
        for nr in squad.units:
            what, number = self.goal.get(nr, ("out", None))
            if what == "house" and number in houses:
                at.setdefault(number, []).append(self._until(nr, s["positions"][nr]))
        return sum(
            houses[number].razed / max(1, felled(arrivals, blows_for(houses[number]))[0])
            for number, arrivals in at.items()
        )

    def _coming(self, s, squad):
        """[(in how many ticks, how many)]: who is still coming to the castle this squad is at, hers and those of her other places,
        and those she raises for it."""
        enemy, health = squad.enemy, s.get("health", {})
        coming = self.on_the_way_to(enemy, s["positions"], health, s["tick"], but=squad)
        coming += (s.get("comes") or {}).get(enemy, ())
        plan = self.planned[2] if self.planned else None
        if plan and plan.more and plan.more.enemy == enemy:
            walk = apart(s["home"], s["keeps"][enemy]) * WALK
            coming.append((plan.more.waits + walk, plan.men))
        return coming

    def _later(self, s, squad, wave_, press, men, but=()):
        """The most gold for a tick there is when all of those go at his lord who will be there by then: the ones on the way to
        this castle, hers and those of her other places, and those she raises for it; whoever of her other places is there now
        goes in with them. What a wave brings in the meantime counts, and whom it costs is gone. `but`: with these soldiers of
        his gone - then it may be worth it without anybody more, too."""
        enemy, tick = squad.enemy, s["tick"]
        coming = self._coming(s, squad)
        if but:
            coming.append((0.0, 0))
        best, more = 0.0, 0.0
        everyone, hers = press.all
        left = everyone[: max(0, len(men) - math.ceil(wave_.lost / FULL))]
        left += everyone[hers:]
        # what falls in the wave does not fall with him any more: all it takes from him, whatever it costs her
        taken = wave_.gain + GOLD * wave_.lost
        for ticks, number in sorted(coming):
            more += number
            # from where they wait all of them still have to come to where the way in begins, as they would now (_by): those who are at
            # call already, too. Until 01.01.2027 that was left out here: with 117 men and a chance of 1.0 waiting looked twice as good
            # as going, for 4,000 ticks, while he raised 60 more (belege/2026-12-31_augen/saladin5_samurai.txt)
            waits = max(ticks, wave_.ticks)
            begins = waits + press.whole
            castle = self.aims.castle(
                s, enemy, press.entry, tick + begins, but=but, pace=self._pace(s, men)
            )
            worn = self._worn(enemy) * waits
            troop = [(at, has - worn) for at, has in left if has > worn] + castle.fresh(round(more))
            reckoned = self.aims.expect(castle, troop, 0.0)
            over = self._over(s, enemy, reckoned, troop, begins, dear=True)
            if over < self._anew(s, enemy):  # else these men would be of no use to her
                best = max(best, (wave_.gain + press.worth - taken) / over)
        return best

    # --- a few of them at some of his soldiers ---

    def _prey(self, s, scene, enemy):
        """{unit: tile} of his soldiers who stand on the ground at his castle, and not beside his lord."""
        keep, lord, found = s["keeps"][enemy], self._lord(s, enemy), {}
        for nr, tile in s["hostile"].items():
            if apart(tile, keep) <= CASTLE and apart(tile, lord) > LORDS_REACH:
                known = nr in s.get("unreachable", ()) or ("foe", nr) in self.avoided
                if not known and scene.on_ground(tile):
                    found[nr] = tile
        return found

    def _hunt(self, s, squad, scene, tree, his, press, men):
        """(the gold for a tick, the hunt.Hunt) of the group of his soldiers that brings most: what they are worth by themselves, or
        together with the storm at his lord that comes after it, without them. As many go as it takes; the others wait."""
        health = [s.get("health", {}).get(nr, FULL) for nr in men]
        lord, best = self._lord(s, squad.enemy), (0.0, None)
        found = hunt.hunts(scene, tree, lord, his, s["hostile_kinds"], health, self.aims.luck)
        looked = []
        for one in found[:HUNTS]:
            rate = one.gain / one.ticks
            if press:
                rate = max(rate, self._later(s, squad, one, press, men, one.falls))
            if rate > best[0]:
                best = rate, one
            goal = book.TARGET, one.at[0]
            looked.append(book.Way(goal, one.way, one.lost / FULL, one.ticks, None, rate))
        if looked:
            at = next((n for n, one in enumerate(found) if one is best[1]), None)
            self.weighed.append(book.Weighed(sorted(men), squad.enemy, looked, at))
        return best

    def _go_hunting(self, s, squad, scene, tree, found, men):
        """As many of them as it takes, those who are nearest, to the last tile out of sight on the way to these soldiers of his, and
        from there at them together, each at another one as far as there are so many (_begin, _step). The others stay on the
        tile where all of hers gather. In probe 67 (27.12.2026) all 27 of one place went after two archers. When its storm began 1,300
        ticks later they stood on 15 tiles, up to 24 apart (belege/2026-12-26_raubzug/trupp_67_vor_dem_sturm.txt)."""
        way, last, longest = found.way, found.last, 0
        near = sorted(men, key=lambda nr: (apart(s["positions"][nr], way[last]), nr))
        party = near[: found.men]
        stations = scene.stations(way[last:], PRICE * len(party), math.inf, len(party))
        stations = stations or [way[-1]]
        for at, nr in enumerate(party):
            there = through(tree, tuple(s["positions"][nr]), way[: last + 1])
            longest = max(longest, len(there))
            goal, to_it = ("foe", found.at[at % len(found.at)]), scene.stations(there, PRICE)
            self._send(nr, goal, to_it or [way[last]], way[last:], way[last:][::-1], there)
            self.entry[nr] = [list(stations), len(way) - last, None]
        self.hunts.append((squad.enemy, sorted(party), found))
        self._apart(squad, party)
        squad.wave, squad.tree, squad.poor, squad.prey = "gathers", tree, False, set(found.falls)
        squad.party = set(party)
        squad.limit = s["tick"] + int(1.5 * longest * PACE) + RESTS
        squad.done, squad.hunts = s["tick"] + found.ticks, True

    def _apart(self, squad, party):
        """Only these stay in the squad; the others become one of their own, which goes on thinking of his lord and his houses, and _join
        puts them together again when the hunt is over. Until 30.12.2026 all of them counted as hunters: in a match of that day four men hunted, and
        27 stood on one tile as two squads for 1,900 ticks, each of the two too few for his lord
        (belege/2026-12-30_partie-nizar4, meuchler_4.txt)."""
        others = [nr for nr in squad.units if nr not in party]
        if others:
            band = copy.copy(squad)
            band.units, band.poor = others, False
            squad.units = [nr for nr in squad.units if nr in party]
            self.squads.append(band)

    @staticmethod
    def _can_leave(s, scene, squad, units):
        """Those of them who can walk back to where they have gathered for this castle. Who has climbed over his walls is shut in behind
        them, for no order to walk leads over a wall."""
        at, keep = {nr: tuple(s["positions"][nr]) for nr in units}, s["keeps"][squad.enemy]
        far = max(apart(tile, keep) for tile in (squad.gather, *at.values())) + THERE
        around = keep, max(FIELD_ROUND, far)
        back = scene.tree(squad.gather, PRICE, [[tile] for tile in at.values()], within=around)
        return [nr for nr in units if back.cost(at[nr]) is not None]

    def _turn(self, s, squad, units, aim):
        """These go on from this castle to the next aim. Whoever cannot leave stays and thinks of what to do there."""
        self._free(units)
        if len(units) < len(squad.units):
            squad.units, squad.next = [nr for nr in squad.units if nr not in units], s["tick"]
            return self._onward(s, units, aim)
        route, walk = self._route(s, units, aim.enemy, aim)
        squad.__init__(units, aim.enemy, route, s["tick"], walk=walk, aim=aim, onward=True)
        self.sent.append(squad)
        return None

    # --- all of them at his lord ---

    def _storm(self, s, squad, scene, root, around, unit, lord, men, anew=False):
        """What it brings when all of these go at his lord (Press): from the tile on which all of hers gather (_meeting), as the game leads
        them from there. Where there is none, from `root` on, on the way that costs all of them together least: on foot, or over his walls when
        that brings more or none leads to him on foot; None when no way does. When those of another place have gone in already these go in with them:
        from the same last tile out of sight, or on their own way from another side, whatever brings more for its time. In
        probe 44 (27.12.2026) eleven who stood 29 tiles from his keep walked half around his castle to that tile, and he had
        fallen before they were there. `anew`: they are on their way in already and look for another one from where they are
        (_regather): nobody goes back to that tile."""
        beside, positions, enemy = scene.strikes_at(lord), s["positions"], squad.enemy
        at_him, meets = (s.get("stormed") or {}).get(enemy), None if anew else squad.meeting
        if meets:
            around = around[0], max(around[1], apart(meets, around[0]) + THERE)
        # each shooter shoots at one of them: the fire on the way costs them once, the time costs every one of them
        near = {tuple(positions[nr]) for nr in men if apart(positions[nr], around[0]) <= around[1]}
        led = (
            self.aims.way_in(scene, meets, lord) if meets and not (at_him and at_him.runs) else None
        )
        if led:
            here = [[tile] for tile in sorted(near)]
            tree = scene.tree(meets, PRICE * len(men), here, within=around, men=len(men))
            found = [self._from_near(s, squad, scene, tree, unit, lord, men, led, 0)]
            if scene.ahead(led) != led:
                # The game leads them over his walls. A gap farther off may cost them less: they are told to walk there, and get the
                # order to attack behind it. On 29.12.2026 34 men climbed one after the other into his archers, 25 of them fell, and
                # the next 24 walked in through the open east side (belege/2026-12-29_partie-wolf5)
                goals = [beside, *here]
                tree = scene.tree(meets, PRICE * len(men), goals, within=around, men=len(men))
                ends = [tile for tile in beside if tree.cost(tile) is not None]
                if ends:
                    way = tree.way(min(ends, key=lambda tile: (tree.cost(tile), tile)))
                    found.append(self._from_near(s, squad, scene, tree, unit, lord, men, way, 0))
            return self._best_way(squad, men, found)
        entry = at_him.entry if at_him and apart(at_him.entry[-1], lord) <= aims.MOVED else []
        wanted = [beside, *([tile] for tile in sorted(near)), *([tile] for tile in entry[:1])]
        found = []
        for climbs in (False, True):
            tree = scene.tree(
                root, PRICE * len(men), wanted, within=around, climbs=climbs, men=len(men)
            )
            ends = [tile for tile in beside if tree.cost(tile) is not None]
            if not ends:
                continue
            way = tree.way(min(ends, key=lambda tile: (tree.cost(tile), tile)))
            # where a way on foot leads to him the game takes them over a wall only for a house behind it
            if found and (scene.ahead(way) == way or not self._door(s, scene, way, men, enemy)):
                continue
            ways = self._ways_in(scene, tree, way, entry)
            for one in ways:
                found.append(self._from_near(s, squad, scene, tree, unit, lord, men, *one))
        if anew and found:
            found += self._other_ways(s, squad, scene, root, found, men)
        return self._best_way(squad, men, found)

    def _best_way(self, squad, men, found):
        """Of these storms (Press) the one that brings most for its time, None of none. All of them go into the book."""
        best = max(found, key=lambda press: press.brings, default=None)
        if found:
            looked = [
                book.Way((book.TARGET, press.lord), press.way, falls, ticks, chance, press.brings)
                for press in found
                for _, chance, falls, ticks in [press.reckoned]
            ]
            self.weighed.append(book.Weighed(sorted(men), squad.enemy, looked, found.index(best)))
        return best

    @staticmethod
    def _way(scene, goal, tiles, counts, men=1):
        """A way of so many of her men, for the book (book.Way)."""
        falls = scene.costs(tiles, 0.0, men) / FULL
        return book.Way(goal, tiles, falls, PACE * (len(tiles) - 1), None, counts)

    def _other_ways(self, s, squad, scene, root, known, men):
        """The same storm (`known`: one Press or more) through each of the other entrances to his castle, reckoned as a whole."""
        enemy, positions, found = squad.enemy, s["positions"], []
        lord, keep = s["lord_tiles"][enemy], s["keeps"][enemy]
        here = sorted({tuple(positions[nr]) for nr in men})
        ways_ = [through(press.tree, root, press.way) for press in known]
        for tile, led in self.aims.entrances(s, enemy, root, ways_):
            far = max(apart(keep, at) for at in [tile, *here]) + THERE
            goals = [[at] for at in here]
            # at the price of entrances(): by another one they walked there through the very gap they are to go around
            tree = scene.tree(tile, aims.HURRY, goals, within=(keep, far))
            found.append(self._from_near(s, squad, scene, tree, known[0].lord, lord, men, led, 0))
        return found

    def _from_near(self, s, squad, scene, tree, unit, lord, men, way, last):
        """The storm on this way for which they draw up on its last tile where nobody shoots at them, the one with the number `last`
        or one behind it. They may be seen there: they stand there only until most of them have come up, not while the
        others are still on their way from her keep (aims.gatherings) - and whoever is shot at there goes in at once
        (_press). On 29.12.2026 24 men drew up 36 tiles of way before him, though nobody could shoot at them up to
        the gap in his wall, 14 tiles before him, and they came to him one after the other (belege/2026-12-29_partie-wolf5, letzter_punkt.txt)."""
        near = self._draws_up(s, squad, scene, way, last)
        return self._by(s, squad, scene, tree, unit, lord, men, way, near)

    def _draws_up(self, s, squad, scene, way, last):
        """The number of the tile of this way on which they draw up (_from_near)."""
        near, ahead, his, lost = last, scene.ahead(way), list(s["hostile"].values()), 0.0
        # nor behind the gap in his wall: he may close it while they are on their way there
        gap = self.aims.narrows(scene, way, s["lord_tiles"][squad.enemy], his)
        # who climbs hears the order to attack before the wall, all of them at once
        for n in range(last, len(ahead) - (self.ahead if len(ahead) < len(way) else 0)):
            x, y = way[n]
            lost += PACE * scene.harm(way[n]) if n > last else 0.0
            if lost > ARROW:
                break
            if any(scene.harm((x + a, y + b)) for a in (-1, 0, 1) for b in (-1, 0, 1)):
                continue  # behind the next wall there may be cover again
            if any(apart((x, y), at) <= 2 * aims.GAP for at in his):
                break  # and not among his men, whoever they are, as at the entrances (aims.entrances)
            if (x, y) == gap:
                break
            near = n
        return near

    @staticmethod
    def _ways_in(scene, tree, way, entry):
        """[(a way to his lord, the number of its last tile out of sight)]: this one, and the one those of another place are on."""
        # they gather before the first wall they climb: from its foot on they are told to attack
        last = max((n for n, step in enumerate(scene.ahead(way)) if scene.hidden(step)), default=0)
        ways = [(way, last)]
        to_them = tree.way(entry[0]) if entry and tree.cost(entry[0]) is not None else []
        if to_them and scene.ahead(to_them) == to_them:  # else they would climb to get there
            # in sight nobody waits for the others: whoever is shot at goes in at once (_press)
            ways = ways if scene.hidden(way[last]) else []
            ways.append((to_them + entry[1:], len(to_them) - 1))
        return ways

    def _enough(self, s, squad, drawn_up, draws, over=math.inf):
        """Whether those who have drawn up already bring him down sooner by themselves, with what they lose raised anew, than all of them
        do after the wait for the last ones (`over`: the ticks that takes). The others come behind them and do not count: so nobody
        goes in one by one. `drawn_up`: [(the step of the way he is at, his health)]; `draws`: as for aims.Aims.castle."""
        press, enemy = squad.storm, squad.enemy
        if not drawn_up:
            return False
        castle = self.aims.castle(s, enemy, press.entry, s["tick"], pace=self._pace(s, squad.units), draws=draws)
        alone = self._over(s, enemy, self.aims.expect(castle, drawn_up, press.worth), drawn_up)
        return alone < min(over, self._anew(s, enemy))

    def _by(self, s, squad, scene, tree, unit, lord, men, way, last):
        """The storm of these on this way to him (Press), the tile with the number `last` the last one of it out of sight. They go in
        when the last of them is there - and of those of her other places who are at call at his castle: as far as each of them
        has still to go more than from that tile."""
        enemy, health, pace = squad.enemy, s.get("health", {}), self._pace(s, men)
        entry = scene.as_led(way, lord, last, self.ahead)[last:]
        over = len(scene.ahead(entry)) < len(entry)
        mates, to_him = self._mates(s, enemy), None
        far = [self._left(s, squad, tree, nr, way[: last + 1])[2] for nr in men]
        if mates:
            to_him, reach = scene.to_go(entry[-1], climbs=over), set(scene.strikes_at(lord))
            far += [-self._gone(entry, to_him, tile, reach) for tile, _ in mates]
        troop = [(0, health.get(nr, FULL)) for nr in men] + [(0, left) for _, left in mates]
        worth, best = aims.prize(s, enemy, self.aims.stopped(s, enemy)), None
        for steps in self._first_there(far):
            meets = steps * pace
            first = [at <= steps for at in far]
            those = [man for man, comes in zip(troop, first, strict=True) if comes]
            castle = self.aims.castle(s, enemy, entry, s["tick"] + meets, pace=pace, draws=True)
            reckoned = self.aims.expect(castle, those, worth)
            brings = worth / max(1.0, self._over(s, enemy, reckoned, those, meets, dear=True))
            likely = reckoned[1] >= LIKELY  # with fewer of them than that takes no storm begins, however soon they are there
            if best is None or (likely, brings) > best[:2]:
                best = likely, brings, meets, those, sum(first[: len(men)]), castle, reckoned
        _, brings, meets, those, hers, castle, reckoned = best
        press = Press(unit, entry, castle, those, reckoned, worth, self.aims.full(s, enemy))
        press.way, press.last, press.ticks, press.hers = way, last, meets + reckoned[3], hers
        press.all, press.whole, press.brings = (troop, len(men)), max(far) * pace, brings
        press.tree, press.over, press.far, press.meets = tree, over, to_him, meets
        press.foot = len(scene.ahead(entry))
        return press

    @staticmethod
    def _first_there(far):
        """How many tiles those still have to go for whom the others wait, all of them first: whoever has farther comes behind, and the
        storm is reckoned without him. `far`: what each of them has to go. Until 30.12.2026 all of them waited for the last man at call,
        however far off he was: at the last lord of a match, with seven men around him, 28 to 42 of hers stood for 1,440 ticks, and
        a storm that took 573 was reckoned at 1,600 (belege/2026-12-30_partie-nizar4, zwischenstand.txt)."""
        row, found = sorted(far), [max(far)]
        for share in CORES:
            steps = row[math.ceil(share * len(row)) - 1]
            if steps < found[-1] - THERE:
                found.append(steps)
        return found

    @staticmethod
    def _mates(s, enemy):
        """[(tile, health)] of the men of her other places who are at this enemy's lord or go along when it comes to that."""
        return (s.get("beside") or {}).get(enemy, ())

    @staticmethod
    def _crews(s, enemy):
        """{place: the health of these together}, for each of her other places."""
        return dict((s.get("crews") or {}).get(enemy, {}))

    @staticmethod
    def _left(s, squad, tree, nr, way):
        """(The stations one of them still has before this way begins, the tiles he walks from there to its end, how many tiles all
        of that is). Whom the tree does not reach is still on the way on which they set off: he goes to where they gather."""
        here = tuple(s["positions"][nr])
        if tree.cost(here) is not None:
            tiles = through(tree, here, way)
            return [], tiles, len(tiles)
        stations = squad.route[squad.at.get(nr, 0) :]
        far = sum(apart(*two) for two in zip([here, *stations], stations, strict=False))
        return stations, way, far + len(way)

    @staticmethod
    def _pace(s, men):
        """The ticks these need for a tile on the way to a lord: they run when most of them have not been sent at an enemy since they
        were raised."""
        fresh = sum(nr in s.get("unsent", ()) for nr in men)
        return assassin.RUN if 2 * fresh > len(men) else PACE

    def _walled(self, s, squad, scene):
        """Those of a storm who have a wall before them that was not there when they chose their way."""
        press = squad.storm
        ahead = len(scene.ahead(press.entry))
        if ahead >= press.foot:
            return []
        on_foot = scene.to_go(press.entry[-1], climbs=False)
        behind = [cost for tile in press.entry[ahead:] if (cost := on_foot.cost(tile)) is not None]
        within = max(behind, default=-1)
        tile = press.entry[min(ahead, len(press.entry) - 1)]
        press.barred = tile, "gate" if scene.map.kind[weave.ways.cell(tile)] in weave.ways.GATES else "wall"
        costs = {nr: on_foot.cost(tuple(s["positions"][nr])) for nr in squad.units}
        return [nr for nr in squad.units if costs[nr] is None or costs[nr] > within]

    def _regather(self, s, squad, scene, men, why, more_than=0.0):
        """Whether these go at his lord on another way than the one they are on, or gather for it on another tile. It is chosen from
        where they stand and weighed like the first one: who stands on it, who shoots at it from his walls and towers, what burns
        there, and how long it takes - a gap in his wall is no better than to climb or to leave him when it leads into his
        men. Only when it brings more for its time than `more_than`, and more than to leave him."""
        press, positions, enemy = squad.storm, s["positions"], squad.enemy
        lord, keep = s["lord_tiles"][enemy], s["keeps"][enemy]
        root = tuple(positions[raid.middle_of(men, positions)])
        around = keep, max(FIELD_ROUND, apart(root, keep) + THERE)
        again = self._storm(s, squad, scene, root, around, press.lord, lord, men, anew=True)
        if again is not None:
            self._after_the_way_out(s, squad, scene, men, again)
        if again is None or again.brings <= more_than or again.entry == press.entry:
            return False
        # Nobody waits for the others in a fire. The way begins where they stand, and where no tile further on will do they gather
        # there: on 30.12.2026 32 men in the burning pitch behind his wall, 100 health a tick for each of them
        # (belege/2026-12-30_partie-raubzug, schuss_oder_feuer.txt)
        if scene.area_fire(again.way[again.last]):
            return False
        if not self._pays(s, enemy, again.reckoned, again.men, again.meets, again.all[0]):
            return False
        limit = squad.limit
        again.went, again.turned, again.turn = press.went, press.turned + 1, why
        again.barred = press.barred if why == "walled" else None
        again.again = s["tick"] + SURVEY
        self._go_at_him(s, squad, scene, again, men, "turns")
        if why == "seen":  # whoever is seen again and again does not go from tile to tile for ever
            squad.limit = min(limit, squad.limit)
        return True

    def _after_the_way_out(self, s, squad, scene, men, again):
        """The storm they would go to instead (`again`), reckoned with those who are left when they have come out of the one they are
        in, and at the price of the others. Until 30.12.2026 it was weighed as if all of them stood before his castle already, as
        they are now: 43 men who were in his fire turned round five tiles before a lord, and 13 of them came out of it
        (belege/2026-12-30_partie-raubzug, verlust_nach_befehl.txt)."""
        press, health = squad.storm, s.get("health", {})
        if press.far is None:
            press.far = scene.to_go(press.entry[-1], climbs=press.over)
        reach = set(scene.strikes_at(press.entry[-1]))
        troop = [(self._gone(press.entry, press.far, s["positions"][nr], reach), health.get(nr, FULL)) for nr in men]
        lost = self.aims.castle(s, squad.enemy, press.entry, s["tick"], pace=self._pace(s, men)).leaving(troop)
        if not lost:
            return
        # who has least left falls first
        left, still = [], lost
        for at, his in sorted(again.men, key=lambda man: man[1]):
            taken = min(his, still)
            still -= taken
            if his > taken:
                left.append((at, his - taken))
        gold, chance, falls, ticks = self.aims.expect(again.castle, left, again.worth) if left else (0.0, 0.0, 0.0, 0.0)
        again.reckoned = gold - aims.GOLD * lost, chance, falls + lost / FULL, ticks
        again.brings = again.worth / max(1.0, self._over(s, squad.enemy, again.reckoned, again.men, again.meets))

    def _go_at_him(self, s, squad, scene, press, men, how="begins"):
        """To the last tile out of sight on the way to him, all of them, and from there on together (_press). Before they set off the
        other entrances to his castle are weighed, too: that takes too long for every look. With men of her other places they all go
        the way these have agreed on."""
        alone = not self._mates(s, squad.enemy) and not squad.called
        if how == "begins" and alone:
            root = tuple(s["positions"][raid.middle_of(men, s["positions"])])
            others = self._other_ways(s, squad, scene, root, [press], men)
            press = self._best_way(squad, men, [press, *others]) if others else press
        begins = how == "begins"
        way, last, tree, longest = press.way, press.last, press.tree, 0
        last = self._safe(s, scene, way, last, men) if begins else last
        press.door = self._door(s, scene, way, men, squad.enemy)
        within, known = self._in(scene, way[last:], len(men)), {}
        lefts = {nr: self._left(s, squad, tree, nr, way[: last + 1]) for nr in men}
        razing = {nr: self.goal[nr][1] for nr in men if nr in self.razes and nr in self.goal}
        walks = {}
        sides = {} if press.lures else self._own_sides(s, squad, scene, way, last, lefts)
        if begins:
            sides = {nr: (his, self._safe(s, scene, his, at, [nr])) for nr, (his, at) in sides.items()}
        waits, spots = {}, {}
        for nr in men:
            waits.setdefault(tuple(sides[nr][0][sides[nr][1]] if nr in sides else way[last]), []).append(nr)
        for tile, those in waits.items():
            spots.update(self._spots(s, scene, tile, those, way[-1] if press.lures else None))
        for nr in men:
            if nr in sides:
                his, at = sides[nr]
                walks[nr], longest = at, max(longest, at)
                to_it = [*(scene.stations(his[: at + 1], PRICE) or [his[at]])[:-1], spots[nr]]
                self._send(nr, ("lord", press.lord), to_it, his[at:], his[at:][::-1], his[: at + 1])
                self.entry[nr] = [list(self._in(scene, his[at:], 1)), len(his) - at, None]
                continue
            stations, tiles, far = lefts[nr]
            walks[nr], longest = far, max(longest, far)
            if tiles[0] not in known:
                known[tiles[0]] = scene.stations(tiles, PRICE) or [way[last]]
            there, stations = [*stations, *tiles], [*stations, *known[tiles[0]][:-1], spots[nr]]
            self._send(nr, ("lord", press.lord), stations, way[last:], way[last:][::-1], there)
            self.entry[nr] = [list(within), len(way) - last, None]
        for nr, house in razing.items():  # whoever has time until the last of them is there goes on with his house
            if walks[nr] < longest:
                self.works[nr] = s["tick"] + (longest - walks[nr]) * PACE, house
        squad.storm, squad.wave, squad.tree, squad.poor = press, "storms", tree, False
        press.went.update(men)
        squad.prey, squad.hunts = set(), False
        squad.limit = s["tick"] + int(1.5 * max(longest * PACE, press.meets)) + RESTS
        self.storms.append((squad.enemy, how, sorted(men), press))

    @staticmethod
    def _safe(s, scene, way, last, men):
        """The number of the tile of this way on which they wait for the others: the last one up to `last` where no shooter who walks up
        to them has them before him at once (cover.Scene.safe). `last` itself when they stand there already, or when there is none:
        16 men were told to wait 25 tiles from an archer, where two of hers were hit in match 20261230T154958Z."""
        if all(apart(tuple(s["positions"][nr]), way[last]) <= THERE for nr in men):
            return last
        return next((n for n in range(last, -1, -1) if scene.safe(way[n])), last)

    @staticmethod
    def _spots(s, scene, tile, men, before=None):
        """{man: the tile where he waits for the others}: ABREAST of them on the last tile out of sight, the others on tiles beside it
        where it costs no more to stand. READ in the game's code (0x0052F260): of men on one tile each sets off later than the one
        before him. On 30.12.2026 41 men stood on one tile and came to a lord over 376 ticks, one after the other (match
        20261230T142528Z); that is what storm.late reckons.
        `before`: where his lord stands, when they are to be seen there and draw his guards out: then they stand abreast on any tiles
        from which these see them (LURES) or no farther off than this one, those where least hits them first. An arrow hits
        one of them wherever they stand, a flame all on its tile: in match 20270101T061052Z 120 stood on three tiles before his
        wall, and 82 burnt."""
        link, most, found, todo = scene.map.link, scene.harm(tile), {tile: 0}, [tile]
        seen = not scene.hidden(tile)
        for here in todo:
            if len(found) * ABREAST >= len(men) and before is None:
                break
            for d, (dx, dy) in enumerate(weave.ways.STEPS):
                other = here[0] + dx, here[1] + dy
                if other in found or not link[weave.ways.cell(here)] >> d & 1 or apart(other, tile) > FROM_IT:
                    continue
                if before or scene.harm(other) <= most and (seen or scene.hidden(other)):
                    found[other] = 0
                    todo.append(other)
        if before:
            far = max(LURES, apart(tile, before))
            near = [here for here in todo if apart(here, before) <= far and not scene.burns(here)]
            todo = sorted(near, key=lambda here: (scene.harm(here), apart(here, tile))) or [tile]
        spots, at = {}, s["positions"]
        found = dict.fromkeys(todo[: math.ceil(len(men) / ABREAST)], 0)
        room = max(ABREAST, math.ceil(len(men) / max(1, len(found))))
        for nr in sorted(men, key=lambda nr: (apart(at[nr], tile), nr)):
            free = [spot for spot, there in found.items() if there < room]
            spots[nr] = min(free, key=lambda spot: apart(spot, at[nr]))
            found[spots[nr]] += 1
        return spots

    def _own_sides(self, s, squad, scene, way, last, lefts):
        """{man: (his own way in to the lord, the number of its tile where he waits)} for each whom it costs more health and time to
        walk to the others and in with them than to go in from the side he is on. They set off so that all of them come to
        the lord at once (_press). `lefts`: man -> what _left says of him."""
        many, own = len(lefts), {}

        def costs(alone, together):
            """What it costs one of them: up to where he waits by himself, from there on with all of them, and an arrow hits one."""
            return scene.costs(alone, PRICE) + scene.costs(together, PRICE * many, many) / many

        here = {nr: tuple(s["positions"][nr]) for nr, (stations, _, _) in lefts.items() if not stations}
        here = {nr: tile for nr, tile in here.items() if apart(tile, way[last]) > THERE}
        if not here:
            return own
        keep, found, those = s["keeps"][squad.enemy], {}, {}
        around = keep, max(FIELD_ROUND, *(apart(tile, keep) for tile in here.values())) + THERE
        tree = scene.tree(way[-1], PRICE, [[tile] for tile in sorted(set(here.values()))], within=around)
        for nr, tile in here.items():
            if tree.cost(tile) is None:
                continue
            if tile not in found:
                his = tree.way(tile)[::-1]
                at = max((n for n, step in enumerate(his) if scene.hidden(step)), default=0)
                found[tile] = his, self._draws_up(s, squad, scene, his, at)
            his, at = found[tile]
            both = costs(lefts[nr][1], way[last:]), costs(his[: at + 1], his[at:])
            if both[0] > both[1] + ALIKE:
                own[nr] = his, at
            those.setdefault(tile, ([], both))[0].append(nr)
        goal = book.TO, tuple(way[-1])
        for tile, (men, both) in those.items():
            tiles = [*lefts[men[0]][1], *way[last + 1 :]], found[tile][0]
            looked = [
                self._way(scene, goal, his, -cost) for his, cost in zip(tiles, both, strict=True)
            ]
            self.weighed.append(
                book.Weighed(sorted(men), squad.enemy, looked, int(men[0] in own))
            )
        return own

    def _door(self, s, scene, way, men, enemy):
        """(A house of his behind the walls on this way to him, the ground there): told to tear it down they climb, and once they are
        within they are told to attack him. None where that order leads them over the walls by itself, as it mostly does. But
        the game looks for a way on foot first, and a gate of his that stands open farther off is one: they go all the way
        around to it, it shuts before them, and they stand outside (k14_haus_als_ziel.txt)."""
        ahead = scene.ahead(way)
        here = ahead[-1 - min(self.ahead, len(ahead) - 1)]  # there they get the order: _step()
        led = scene.led(here, s["lord_tiles"][enemy]) if len(ahead) < len(way) else None
        if led is None or led.climbs:
            return None
        within, doors = scene.tree(way[-1], PRICE), []
        for number, house in self._houses(s, enemy).items():
            around = scene.spread(house, len(men))
            # too near to a wall some of them would be sent to a tile outside
            if around and all(within.cost(tile) is not None for tile in around):
                around.sort(key=lambda tile: (apart(tile, here), tile))
                doors.append((apart(around[0], here), number, around[0], around[-1]))
        for _, number, *ends in sorted(doors)[:DOORS]:
            if all(led and led.climbs for led in (scene.led(here, end) for end in ends)):
                return number, within
        return None

    @staticmethod
    def _in(scene, way, men):
        """The stations on the way in to his lord: as few as can be. From the last but one on they have the order to attack him, and
        whoever has it goes on by himself when somebody has held him up (storm.py). Before a wall that is the last one: only
        that order leads them over it."""
        ahead = scene.ahead(way)
        if len(ahead) < len(way):
            return [*scene.stations(ahead, PRICE * men, math.inf, men), way[-1]]
        return scene.stations(way, PRICE * men, math.inf, men) or [way[-1]]

    def _press(self, s, squad):
        """One look at a storm. On the last tile out of sight they wait until most of them stand there (march.TOGETHER), and then all
        of them go in: so they come at him together. Who is shot at there before that steps out of it (_steps_out). Until 29.12.2026 she reckoned at every look whether waiting for those behind
        brought him down sooner. In a match of that day it said no as soon as one man stood on a tile - one who waited there
        for a house: 23 men who marched in a row 19 tiles long got their orders at him one by one over 296 ticks, and they
        came within two tiles of him over 376 ticks (DD-Berichte/SAI/belege/2026-12-29_partie-1557, the checker's
        doc_numbers.py). They go in at once when somebody shoots at one of them there, when
        those of her other places have gone in, or when the others have not come by the time their way allows (Squad.limit).
        Then the storm
        is played on from where each of them stands, against whoever stands there now: they go on as long as that is worth
        more than to leave. The men of her other places count as they did when these set off: all who are at call, whether they
        have set off themselves by now or not, until that place says they stay out of it (Squad.declines). In probe 46 (27.12.2026)
        they counted from when they had set off: 13 men began a storm for 43, left it before the other 30 had begun theirs, and
        those left it, for they were alone now."""
        press, tick, positions = squad.storm, s["tick"], s["positions"]
        press.went.update(squad.units)
        lord, unit = s["lord_tiles"].get(squad.enemy), press.lord
        if lord is None or unit in s.get("unreachable", ()):
            return self._break_off(s, squad)
        scene, health = s["scene"](), s.get("health", {})
        others = (s.get("stormed") or {}).get(squad.enemy)
        mates, reach = self._mates(s, squad.enemy), set(scene.strikes_at(lord))
        press.mates = self._crews(s, squad.enemy)
        shut_out = self._walled(s, squad, scene)
        if shut_out and not press.shut:
            press.shut = True  # at the next look she knows the rest of his walls, too
            return None
        if shut_out and tick >= press.again:
            press.again = tick + SURVEY
            if self._regather(s, squad, scene, shut_out, "walled"):
                return None
            if len(shut_out) == len(squad.units):
                press.why = "walled"
                return self._break_off(s, squad)
        beside = sum(tuple(positions[nr]) in reach for nr in squad.units)
        # Who stands beside him may be at blows with a soldier of his. In probe 23 she thought she had taken 84,480 health off a lord
        # who had lost 63,280
        foes = s.get("fights")
        at_him = beside if foes is None else sum(foes.get(nr) == unit for nr in squad.units)
        # whoever has come to him since the last look has struck him already: half of that time on average
        since, number = press.beside or (press.looked, 0)
        press.looked = tick
        if s.get("blows") is None and since is not None and number + at_him:
            blows = (number + at_him) / 2 * (tick - since) * FIGHT["melee"][ASSASSIN][LORD]
            wounds = self.aims.wounds
            wounds[squad.enemy] = wounds.get(squad.enemy, 0) + round(blows)
        press.left = self.aims.health(s, squad.enemy)
        if beside or press.beside:
            press.beside = tick, at_him
        if not press.runs:
            if apart(lord, press.entry[-1]) > aims.MOVED:  # he has gone somewhere else
                press.why = "moved"
                return self._break_off(s, squad, 0)
            # only who goes at his lord: one who waits on a tile of his own for a house is not on their last tile
            waits = [nr for nr in squad.units if nr in self.entry and self.goal.get(nr, (None,))[0] == "lord"]
            there = [nr for nr in waits if apart(positions[nr], self.path[nr][-1]) <= self.ahead]
            late = tick >= squad.limit or (others and others.runs)
            if not (there or late):
                return None
            seen = any(scene.marks(positions[nr]) for nr in there)
            at_once = late or seen
        if press.far is None:
            press.far = scene.to_go(press.entry[-1], climbs=press.over)
        troop = [
            (self._gone(press.entry, press.far, positions[nr], reach), health.get(nr, FULL))
            for nr in squad.units
        ]
        theirs = [(self._gone(press.entry, press.far, tile, reach), left) for tile, left in mates]
        troop += theirs
        pace, drawn_up = self._pace(s, squad.units), []
        if not press.runs:
            drawn_up = [one for nr, one in zip(squad.units, troop, strict=False) if nr in there]
            drawn_up += [one for one in theirs if one[0] >= -THERE]
        # else nobody waits for his guards (_lure)
        draws = not (press.runs or beside or squad.called or (others and others.runs))
        if not (press.runs or at_once):
            # most of them stand where they go in from: hers on their last tile out of sight, and the men of her other places
            # as near to him as that tile is - two places come at him together, too
            if len(drawn_up) < march.TOGETHER * (len(waits) + len(theirs)):
                # they wait - but not for a storm that is not worth it even when the last of them is there
                late = max((-at for at, _ in troop if at < 0), default=0) * pace
                then = self.aims.castle(s, squad.enemy, press.entry, tick + late, pace=pace, draws=draws)
                all_there = [(max(at, 0), left) for at, left in troop]
                brings = self.aims.expect(then, all_there, press.worth)
                over = self._over(s, squad.enemy, brings, all_there, late)
                enough = self._enough(s, squad, drawn_up, draws, over)
                if not enough and over >= self._anew(s, squad.enemy):
                    self.left_him[unit] = round(sum(left for _, left in troop) / FULL), self._guards(s, squad.enemy)
                    return self._break_off(s, squad, stands=(then, all_there))
                if not enough:
                    return None
        castle = self.aims.castle(s, squad.enemy, press.entry, tick, pace=pace, draws=draws)
        brings = self.aims.expect(castle, troop, press.worth)
        press.chance, press.costs, press.lasts = brings[1:4]
        press.stands = castle, dict(zip(squad.units, troop, strict=False)), theirs
        if not press.runs and seen and not late:
            few = len(drawn_up) < march.TOGETHER * (len(waits) + len(theirs))
            few = few and not self._enough(s, squad, drawn_up, draws)
            # Who was seen where he waited and has gone to another tile for it is not sent to a third one when he is seen there, too. In match
            # 20270101T032137Z 112 men turned four times in 1,400 ticks, 34 to 50 tiles from a lord with 65 men, and went home then
            if few and tick >= press.again and press.turn != "seen":
                press.again = tick + SURVEY
                # One of the first is seen while most of them still walk. Until 29.12.2026 all of them went in then, from wherever they
                # were: 42 men began a storm of which 41 were more than 45 tiles away, left it 174 ticks later, and stood about
                # before his castle for 2,200 more (belege/2026-12-29_partie-1936, mauer.txt)
                now = press.worth / max(1.0, self._over(s, squad.enemy, brings, troop))
                if self._regather(s, squad, scene, squad.units, "seen", now):
                    return None
            if few and not press.lures and self._steps_out(s, scene, there):  # who is to draw his guards out is to be seen
                return None
        leaves = max(castle.leaving(troop), self._caught(s, squad.units, lord)) / FULL
        stay = sum(left for _, left in troop) / FULL - leaves
        # who falls on the way out is raised anew, too - when another lord stands
        gone = 0.0 if aims.last(s, squad.enemy) else leaves
        anew = aims.again(self._means(s), gone) + self._anew(s, squad.enemy, stay)
        # who stands at him already stays while it burns on the way down: there he would lose more than up here
        stays = beside and getattr(castle, "burns", None)
        over = self._over(s, squad.enemy, brings, troop)
        if not stays and over >= anew:
            # who cannot get out falls when they leave him, too
            shut_in = sum(health.get(nr, FULL) for nr in self._shut_in(s, scene, squad.units))
            if shut_in:
                free = max(0.0, min(stay, leaves + stay - shut_in / FULL))
                anew = aims.again(self._means(s), gone) + self._anew(s, squad.enemy, free)
        if not stays and over >= anew:
            if press.runs and not beside and not press.turned:
                if self._regather(s, squad, scene, squad.units, "costs"):
                    return None
            self.left_him[unit] = round(sum(left for _, left in troop) / FULL), self._guards(s, squad.enemy)
            return self._break_off(s, squad, stands=(castle, troop))
        if press.runs:
            self.foretold.append((squad.enemy, press, list(squad.units), None))
        if not press.runs:
            if draws and self._guarded(s, lord):
                if not press.lures:
                    # Out here they lose nobody: they wait until he marches off himself. On 01.01.2027 they went, too, while his gates stood
                    # open because nobody was near. These shut before them: 5 of 106 swordsmen came out at five such times, and
                    # 121 of 180 at the seven after he had marched off (belege/2026-12-31_augen/heraus.txt, those who stood near him)
                    if tick - self.marched.get(squad.enemy, -math.inf) >= OPEN_FOR:
                        return None
                    return self._lure(s, squad, scene, lord)
                # When he marches off while they wait all his gates open, and the month begins anew. In match 20270101T055238Z they had
                # stood before shut gates from tick 12,670 on, these opened at 13,500, and 500 ticks later they left him as 21 came out
                press.held = tick if press.held is None else max(press.held, self.marched.get(squad.enemy, 0))
                if tick - press.held < PLANS:
                    return None
                press.why = "guarded"
                self.left_him[unit] = round(sum(left for _, left in troop) / FULL), self._guards(s, squad.enemy)
                return self._break_off(s, squad, stands=(castle, troop))
            press.runs = True
            press.castle, press.men = castle, troop
            middle = len(aims.HIDDEN) // 2
            course = castle.course(troop, self.aims.luck[middle], aims.HIDDEN[middle])
            self.foretold.append((squad.enemy, press, list(squad.units), course))
            press.hers = len(squad.units)
            press.until = tick + 2 * brings[3] + STUCK
            # who takes longest sets off first, so that all of them come to him at once
            press.arrives = tick + self._last_one(s, squad, waits, there, castle, troop, late)
            for nr in waits:
                self.entry[nr][2] = press.arrives - self.entry[nr][1] * self._own_pace(s, press, nr)
            press.until = max(press.until, press.arrives + STUCK)
        elif beside:
            press.until = tick + STUCK
        elif tick > press.until:
            self.avoided["lord", unit], press.why = tick + AVOIDED, "stuck"
            return self._break_off(s, squad)
        ways_out = {}
        for nr in squad.units:
            if nr in self.entry and self.entry[nr][2] is not None and scene.marks(positions[nr]):
                self._under_fire(s, scene, press, nr, ways_out)
            if self.goal.get(nr, ("out",))[0] != "lord" and nr not in self.detours:
                # he has come later, was at one of his fighters or houses when they began, or waited for a wave
                near = min(apart(positions[nr], tile) for tile in press.entry) <= CLOSE
                there = [] if near else through(squad.tree, tuple(positions[nr]), press.way)
                stations = self._in(scene, there, len(squad.units)) if there else []
                self._send(nr, ("lord", unit), stations, there)
                self._in_time(s, scene, press, nr, stations, len(there))
        return None

    def _own_pace(self, s, press, nr):
        """The ticks this one needs for a tile of the way in: over a wall he is told to attack, and then he walks (_step)."""
        return PACE if press.over else self._pace(s, [nr])

    def _still_to_go(self, s, nr):
        """How many tiles it still is to the tile on which he waits for the others. Until his turn comes he walks onto it, so these
        count for who is nearly there, too: without them one of 13 came 48 ticks after the others (zufallsstuerme.py)."""
        here, waits = tuple(s["positions"][nr]), tuple(self.path[nr][-1])
        way = self.there.get(nr) or [waits]
        if apart(here, way[-1]) <= max(1, apart(waits, way[-1])):  # where they are drawn up, several beside the last tile of the way
            return apart(here, waits)
        at = min(range(len(way)), key=lambda n: (apart(way[n], here), -n))
        return apart(way[at], here) + len(way) - 1 - at

    def _last_one(self, s, squad, waits, there, castle, troop, at_once=False):
        """In how many ticks the last one comes to his lord for whom the others wait. Everybody counts with all of his way, also with what
        is left of it to his last tile out of sight, and with his own pace. For who is not on that tile yet (`there`: who is) the others
        wait as far as his lord falls sooner so, and not at all when they have waited long enough or those of another place of
        hers go in (`at_once`). Until 02.01.2027 only the way from that tile on counted, and as soon as one was seen all of them went: in
        match 20270102T155848Z (tick 9,512) two near him were, the others were still 9 to 33 tiles from where they
        should wait, and came one after the other over 741 ticks."""
        press, takes, late = squad.storm, {}, {}
        paces = {nr: self._own_pace(s, press, nr) for nr in waits}
        for nr in waits:
            rest = self._still_to_go(s, nr)
            takes[nr] = (rest + self.entry[nr][1]) * paces[nr]
            if nr not in there:
                late[nr] = rest * paces[nr]
        drawn = max((takes[nr] for nr in waits if nr not in late), default=0)
        behind = sorted(nr for nr in late if takes[nr] > drawn)
        if drawn and (at_once or not behind):
            return drawn
        if not drawn:
            drawn = min(takes.values())
        at = {nr: n for n, nr in enumerate(squad.units)}
        best = None
        for wait in sorted({0, *(takes[nr] - drawn for nr in behind)}):
            # the others stand still for so long, and who is behind comes nearer meanwhile
            then = list(troop)
            for nr in behind:
                steps, left = troop[at[nr]]
                then[at[nr]] = min(0, steps + wait / paces[nr]) if steps < 0 else steps, left
            brings = self.aims.expect(castle, then, press.worth)
            over = self._over(s, squad.enemy, brings, then, wait, dear=True)
            if best is None or over < best[0]:
                best = over, wait
        return drawn + best[1]

    def _under_fire(self, s, scene, press, nr, ways_out):
        """He is shot at while he waits for his turn: he goes out of it when he is there in time, and comes to the lord when he would have
        come. Where he finds no way out he stays as long as he lives until then. Only who would fall before that goes in now. Until
        02.01.2027 everybody under fire went in at once: in a match of that day two who stood 13 and 16 tiles from a lord did so 450
        ticks before the others and fell before these had set off (match 20270102T155848Z, tick 9,512 to 9,989). `ways_out`: {tile: the way
        out of the fire from there}, for all of them at this look."""
        tick, here, (_, tiles, start) = s["tick"], tuple(s["positions"][nr]), self.entry[nr]
        waits = tuple(self.path[nr][-1])
        if start <= tick or (here != waits and not scene.marks(waits)):  # he goes in already, or is on his way out of it
            return
        if here not in ways_out:
            ways_out[here] = scene.out(here, PRICE)
        way, pace = ways_out[here], self._own_pace(s, press, nr)
        aside = len(way) - 1
        further = press.far.cost(tuple(way[-1])) if aside else None
        if further is not None and tick + aside * pace <= start + (tiles - further) * pace:
            self.entry[nr][1:] = further, start + (tiles - further) * pace
            self.path[nr], self.there[nr] = scene.stations(way, PRICE) or [way[-1]], way
        elif scene.harm(here) * (start - tick) >= s.get("health", {}).get(nr, FULL):
            self.entry[nr][2] = tick

    def _in_time(self, s, scene, press, nr, stations, tiles):
        """Who joins a storm that is under way waits where he stands until he comes to his lord with the others, not before them."""
        here = tuple(s["positions"][nr])
        straight = press.far.cost(here)  # `tiles` goes back to where the two ways part, but he walks straight to him
        tiles = tiles if straight is None else straight
        if press.arrives is None or not tiles:
            return
        start = press.arrives - tiles * self._own_pace(s, press, nr)
        if start > s["tick"] and not scene.marks(here):
            self.entry[nr] = [list(stations) or [press.entry[-1]], tiles, start]
            self.path[nr] = [here]

    def _lure(self, s, squad, scene, lord):
        """They go on to where his guards see them (LURES), before the first wall on their way, and draw them out there: up on his keep these stand
        one beside the other, and hers come up to them one behind the other. Where that wall stands farther out they go in from a
        nearer tile (_within_sight)."""
        press, positions, men = squad.storm, s["positions"], list(squad.units)
        way, keep = press.way, s["keeps"][squad.enemy]
        open_to_him = range(press.last, max(press.last + 1, len(scene.ahead(way))))
        seen = [n for n in open_to_him if AROUND < apart(way[n], lord) <= LURES]
        at = min(seen, key=lambda n: (scene.harm(way[n]), n), default=open_to_him[-1])
        closer = None if seen else self._within_sight(s, squad, scene, lord)
        if closer:
            way, at = closer, 0
        root = tuple(positions[raid.middle_of(men, positions)])
        around = keep, max(FIELD_ROUND, apart(root, keep) + THERE)
        near = {tuple(positions[nr]) for nr in men if apart(positions[nr], keep) <= around[1]}
        wanted = [[way[at]], *([tile] for tile in sorted(near))]
        tree = scene.tree(root, PRICE * len(men), wanted, within=around, men=len(men))
        again = self._by(s, squad, scene, tree, press.lord, lord, men, way, at)
        again.went, again.turned, again.turn, again.lures = press.went, press.turned, "seen", True
        again.again = s["tick"] + SURVEY
        self._go_at_him(s, squad, scene, again, men, "lures")

    def _within_sight(self, s, squad, scene, lord):
        """The way in to his lord from a tile where his guards see them (LURES) and which they reach with his gates shut, that where least
        hits them: None when there is none. In match 20270101T062540Z 129 waited 25 tiles from him at the foot of his outer wall, and not one of
        his 21 swordsmen came out."""
        men, at, keep = list(squad.units), s["positions"], s["keeps"][squad.enemy]
        root = tuple(at[raid.middle_of(men, at)])
        tree = scene.tree(root, PRICE * len(men), within=(keep, max(FIELD_ROUND, apart(root, keep) + THERE)), men=len(men))
        near = [tile for tile in tree.reached() if AROUND < apart(tile, lord) <= LURES and not scene.burns(tile)]
        near.sort(key=lambda tile: (scene.harm(tile), tree.cost(tile), tile))
        return next(filter(None, (self.aims.way_in(scene, tile, lord) for tile in near[: aims.TRIES])), None)

    def _sees_him_march(self, s):
        """Note the day an enemy begins an attack of his own (MARCHES): from then on his gates stand open."""
        tick, now, kinds = s["tick"], s["hostile"], s["hostile_kinds"]
        self.ranks.append((tick, dict(now)))
        while len(self.ranks) > 1 and self.ranks[1][0] <= tick - SPAN:
            self.ranks.pop(0)
        since, before = self.ranks[0]
        if tick - since < SPAN:
            return
        gone = [at for nr, at in before.items() if kinds.get(nr) not in STRONG and nr in now and apart(now[nr], at) > STRIDE]
        for place in s["enemies"]:
            keep = s["keeps"].get(place)
            if keep and sum(apart(at, keep) <= CASTLE for at in gone) >= MARCHES:
                self.marched[place] = tick

    @staticmethod
    def _guarded(s, lord):
        """Whether more of his strong fighters stand around his lord than they can beat on the way up to him (GUARDED)."""
        kinds = s["hostile_kinds"]
        near = (nr for nr, tile in s["hostile"].items() if kinds.get(nr) in STRONG and apart(tile, lord) <= AROUND)
        return sum(1 for _ in near) > GUARDED

    @staticmethod
    def _caught(s, men, lord):
        """The health that is lost of those who stand so near to his lord that hardly any of them comes out again (CAUGHT)."""
        positions, health = s["positions"], s.get("health", {})
        return FALL * sum(health.get(nr, FULL) for nr in men if apart(positions[nr], lord) <= CAUGHT)

    @staticmethod
    def _shut_in(s, scene, men):
        """Those of them who are shot at where they stand and find no way out of it: they have climbed over a wall of his. In match
        20270101T023810Z 99 left a storm inside his castle for 14 who had fallen. They waited there, each on his tile, and in 1,800
        ticks his archers shot 70 of them."""
        found, known = [], {}
        for nr in men:
            here = tuple(s["positions"][nr])
            if here not in known:
                known[here] = bool(scene.marks(here)) and len(scene.out(here, PRICE)) < 2
            if known[here]:
                found.append(nr)
        return found

    def _steps_out(self, s, scene, there):
        """Whoever of these is shot at where he waits for the others of a storm goes out of it and waits there: whether anybody can.
        Until 30.12.2026 all of them went in as soon as one was seen: two who waited on a side of their own were shot at while 6 of 40
        stood where the others gathered, and these came to the lord one after the other over 346 ticks
        (belege/2026-12-30_partie-nizar3, losgehen.txt and ankunft.txt)."""
        found = False
        for nr in there:
            here = tuple(s["positions"][nr])
            if not scene.marks(here):
                continue
            way = scene.out(here, PRICE)
            if len(way) < 2:
                continue
            self.entry[nr][1] += len(way) - 1  # so much longer is his way in now
            self.path[nr], self.there[nr] = scene.stations(way, PRICE) or [way[-1]], way
            found = True
        return found

    @staticmethod
    def _gone(entry, far, here, reach):
        """Which step of the way in (`entry`) somebody on this tile is at: that of its nearest tile, less the tiles he has to go more
        than from there (`far`: cover.to_go); so it is below 0 for who is still behind the first one. Who strikes his lord, from
        whichever side (`reach`: cover.strikes_at), has come all the way - who stands under him before the wall of his keep has
        not. The game does not lead all of them the way she reckoned with. In probe 17 (27.12.2026) three of 13 went around the
        other side of his castle. She counted them by how far they were from the first tile, as farther behind with every step
        they took, and left a storm she was winning."""
        if tuple(here) in reach:
            return len(entry) - 1
        near = min(range(len(entry)), key=lambda n: (apart(entry[n], here), -n))
        near = entry.index(entry[near])
        left, from_there = far.cost(here), far.cost(entry[near])
        if left is None or from_there is None:
            return near - apart(entry[near], here)
        return near + int(from_there - left)

    def _break_off(self, s, squad, rests=RESTS, stands=None):
        """They leave: it costs more to go on than it brings. `stands`: the storm.Storm and the men of this look, when that is why."""
        self._ends(s, squad, "breaks_off", stands)
        self._free(squad.units)
        squad.wave, squad.next = None, s["tick"] + rests

    def _ends(self, s, squad, how, stands=None):
        """A storm is over. One that was played to its end tells her how things went against what she had reckoned, and so does one
        she breaks off because it goes badly (`stands`: how it stood): as it would have ended (aims.ended).
        When his lord has fallen her other place may have seen it before this one. Then its men wait in the field already (Camp) and
        are nobody's to call: they count as at the last look. Until 28.12.2026 all of them counted as fallen: in 22 pairs of storms
        won by both places the one that looked later learnt a luck 0.82 higher in the middle (k239_lehre_echt.py in
        belege/2026-12-27_klettern/skripte), and that made her afraid of the next lord."""
        press, squad.storm = squad.storm, None
        if press.runs and (how == "fails" or (how == "wins" and press.beside) or stands):
            left = FULL * strength(squad.units, s.get("health", {}))
            mates = self._crews(s, squad.enemy)
            if how == "wins":
                # a place that has seen it before this one has nobody at call there any more: its men count as at the last look
                mates = {**press.mates, **{place: its for place, its in mates.items() if its}}
            left += sum(mates.values())
            lost = max(0.0, sum(his for _, his in press.men) - left)
            lord = press.left if how == "fails" else 0.0
            fought = lost > 0 or not stands  # who leaves before anybody was hurt has learnt nothing of what it costs
            if stands:
                lord, lost = self.aims.ended(*stands, lost)
            # when those of another place have stayed out of it, that is another storm than the one she had reckoned
            if fought and squad.enemy not in s.get("declined", ()):
                press.luck = self.aims.learn(press.castle, press.men, lord, lost)
        self.storms.append((squad.enemy, how, sorted(squad.units), press))

    # --- wave after wave at his houses ---

    def _wave(self, s, scene, tree, sides, houses, men, enemy):
        """The best wave at his houses (Wave): who goes at which one, from which side of it, and from which tile out of sight.
        `count` is empty when it costs more than it brings."""
        offers, roads = {}, {}
        gone = aims.felt(s, enemy) * self.aims.stopped(s, enemy)
        for number, tiles in sides.items():
            blows, few = blows_for(houses[number]), self._fell_at(number, houses[number]) + 1
            best = self._best(scene, tree, tiles, PRICE, blows * ROUND, max(MEN, few))
            for at, tile in enumerate(best):
                way = tree.way(tile)
                last = max((n for n, step in enumerate(way) if scene.hidden(step)), default=0)
                roads[number, at] = way, last
            lines = [
                ([scene.marks(tile) for tile in way[:last:-EACH]][::-1], scene.marks(way[-1]))
                for way, last in (roads[number, at] for at in range(len(best)))
            ]
            far = [roads[number, at][1] * PACE for at in range(len(best))]
            house = houses[number]
            offer = wave.Offer(house.razed, blows, lines, far, house.same, few)
            offers[number] = offer.after(gone)
        health = sum(s.get("health", {}).get(nr, FULL) for nr in men)
        found = wave.plan(offers, len(men), health, scene.fire, assassin.steps, GOLD, LEAST)
        return Wave(*found, roads)

    def _go_in(self, s, squad, scene, tree, found, houses, men):
        """Each of a wave to his last tile out of sight, those who are nearest to it."""
        positions, ways, men = s["positions"], found.roads, list(men)
        tasks = [(number, at) for number, n in found.count.items() for at in range(n)]
        tasks.sort(key=lambda task: (-ways[task][1], task))
        longest, going = 0, []
        for number, at in tasks:
            way, last = ways[number, at]
            man = min(men, key=lambda nr: (apart(positions[nr], way[last]), nr))
            men.remove(man)
            going.append(man)
            there = through(tree, tuple(positions[man]), way[: last + 1])
            longest = max(longest, len(there))
            self._send(
                man,
                ("house", number),
                scene.stations(there, PRICE) or [way[last]],
                way[last:],
                way[last:][::-1],
                there,
            )
            self.house[number] = houses[number]
            stations = scene.stations(way[last:], PRICE) or [way[-1]]
            self.entry[man] = [stations, len(way) - last, None]
            looked = [self._way(scene, (book.BUILDING, number), way_, None) for (nr, _), (way_, _) in ways.items() if nr == number]
            self.weighed.append(book.Weighed([man], squad.enemy, looked, at))
        self.waves.append((squad.enemy, sorted(going), found.count, found.gain))
        squad.wave, squad.tree, squad.poor, squad.hunts = "gathers", tree, False, False
        squad.rate = found.gain / found.ticks
        # whoever has not come by the time his way takes is not waited for. Until 29.12.2026 it was half as long again: that day the
        # first of eight stood beside his house for 990 ticks, for two who never came, while the enemy raised 15 men
        squad.limit = s["tick"] + longest * PACE + RESTS

    def _begin(self, s, squad):
        """When all but a few of them stand at their last tile out of sight they go in, those with the longest way first: they
        are at their houses at the same time. At once when somebody shoots at one who waits there. Before that who loses less by
        going in alone than by waiting (_alone); who goes at soldiers waits for the others."""
        tick, positions = s["tick"], s["positions"]
        waits = [nr for nr in squad.units if nr in self.entry and self.entry[nr][2] is None]
        there = [nr for nr in waits if apart(positions[nr], self.path[nr][-1]) <= AHEAD]
        if not waits:
            squad.wave = "works"
            return
        scene = s["scene"]()
        found_out = any(scene.marks(positions[nr]) for nr in there)
        go = waits
        if len(there) < march.TOGETHER * len(waits) and tick < squad.limit and not found_out:
            go = [] if squad.hunts else self._alone(s, squad, scene, waits, there)
            if not go:
                return
        far = max(self.entry[nr][1] for nr in [nr for nr in there if nr in go] or go)
        for nr in go:
            self.entry[nr][2] = tick + max(0, far - self.entry[nr][1]) * PACE
        if len(go) == len(waits):
            squad.wave = "works"

    def _alone(self, s, squad, scene, waits, there):
        """Who of those at their last tile (`there`) goes in without the others. A shooter shoots at one man at a time, so together
        they lose less (wave.py) - but whom nobody sees on his way loses nothing by going at once, and for the others it is weighed:
        the health that costs more against what the wave would have brought while they wait."""
        lines = {nr: self._line(s, scene, nr) for nr in waits}
        go = [nr for nr in there if not any(lines[nr])]
        left = [nr for nr in there if nr not in go]
        if left:
            late = [nr for nr in waits if nr not in there]

            def costs(men):
                return sum(wave.Fire(scene.fire, [lines[nr] for nr in men]).steps())

            more = GOLD * (costs(left) + costs(late) - costs(left + late))
            if more <= squad.rate * len(left) / len(waits) * (squad.limit - s["tick"]):
                go += left
        return go

    def _next(self, s, squad, houses, near=None, most=None):
        """Those with nothing to do while the others are at work: each takes the house that brings most for his time, less the
        fire it costs all of them more than when he leaves now. `near`: only houses so many tiles from him. `most`: so many of
        them at a time have a goal."""
        tick, positions = s["tick"], s["positions"]
        free = [
            nr
            for nr in squad.units
            if self.goal.get(nr, ("out",))[0] == "out"
            and tick - self.rests.get(nr, tick - RESTS) >= RESTS
        ]
        most = len(squad.units) if most is None else most
        busy = sum(self.goal.get(nr, ("out",))[0] != "out" for nr in squad.units)
        if not free or not houses or busy >= most:
            return
        scene = s["scene"]()
        fire = wave.Fire(
            scene.fire,
            [
                self._before(s, scene, nr)
                for nr in squad.units
                if nr in self.goal and nr not in free
            ],
        )
        drawn = 0
        for who in fire.marks[:DRAWN]:
            drawn |= scene.shoot(who)
        share = 1 / (1 + busy)
        blows = {number: blows_for(house) for number, house in houses.items()}
        coming, taken = {}, set()
        for nr, (what, number) in self.goal.items():
            if what == "house":
                coming.setdefault(number, []).append(self._until(nr, positions[nr]))
                taken.update(self.tiles[nr][-1:])
        ways = {}  # (man, house) -> (ticks to it, tiles to it, tiles out from there, the shooters step by step)
        groups, home = together(free, positions)[:GROUPS], {}
        for men in groups:
            here = tuple(positions[men[0]])
            order = sorted(houses, key=lambda nr, at=here: (off(at, houses[nr]), nr))
            order = order[: LOOKED_AT + len(men)]
            order = [nr for nr in order if near is None or off(here, houses[nr]) <= near]
            sides = {
                nr: [
                    side
                    for side in scene.sides(houses[nr])
                    if side[1] not in taken and side[1] not in self.vain.get(nr, ())
                ]
                for nr in order
            }
            wanted = [[tile for _, tile in tiles] for tiles in sides.values() if tiles]
            tree = scene.tree(here, PRICE, wanted, FIELD, drawn=drawn, share=share)
            home[men[0]] = [scene.marks(tile) for tile in self._out_of(scene, squad, here)[::EACH]]
            for number in order:
                best = self._best(scene, tree, sides[number], PRICE, blows[number] * ROUND, 1)
                if not best:
                    continue
                way = tree.way(best[0])
                back = self._out_of(scene, squad, best[0], way)
                line = [scene.marks(tile) for tile in way[::EACH]], scene.marks(best[0])
                leave = [scene.marks(tile) for tile in back[::EACH]]
                for nr in men:
                    ways[nr, number] = (len(way) - 1) * PACE, way, back, line, leave, men[0]

        def brings(nr, number):
            """Gold for a tick of this man when he goes at this house, too."""
            if self._fell_at(number, houses[number]) > len(coming.get(number, ())):
                return 0.0
            ticks, _, _, (way, at), leave, first = ways[nr, number]
            falls, brought = felled([*coming.get(number, ()), ticks], blows[number])
            if brought[-1] < min(LEAST, blows[number]):
                return 0.0
            line = way + [at] * steps_of(falls - ticks) + leave
            hurt = sum(map(scene.fire, line[: len(line) - len(leave)])) * wave.STEP
            lives = min(1.0, s.get("health", {}).get(nr, FULL) / max(hurt * share, 1.0))
            costs = fire.more(line) - fire.more(home[first])
            gold = houses[number].razed * brought[-1] / blows[number] * lives - GOLD * costs
            return gold / (falls + 1)

        rates, given = {pair: brings(*pair) for pair in ways}, 0
        while rates and busy < most and given < GOALS:
            nr, number = max(rates, key=lambda pair: (rates[pair], pair))
            if rates[nr, number] <= 0:
                break
            his = sorted(((rate, pair) for pair, rate in rates.items() if pair[0] == nr), reverse=True)
            looked = [
                self._way(scene, (book.BUILDING, pair[1]), ways[pair][1], rate)
                for rate, pair in his[: book.BEST]
            ]
            self.weighed.append(book.Weighed([nr], squad.enemy, looked, 0))
            ticks, way, back, (marks, at), leave, _ = ways[nr, number]
            falls, _ = felled([*coming.get(number, ()), ticks], blows[number])
            fire.add(marks + [at] * steps_of(falls - ticks) + leave)
            self._send(nr, ("house", number), scene.stations(way, PRICE) or [way[-1]], way, back)
            self.house[number] = houses[number]
            coming.setdefault(number, []).append(ticks)
            busy, given = busy + 1, given + 1
            rates = {pair: brings(*pair) for pair in rates if pair[0] != nr}
        for men in groups:
            if near is None and given < GOALS:
                self.rests.update(
                    {nr: tick for nr in men if self.goal.get(nr, ("out",))[0] == "out"}
                )

    @staticmethod
    def _best(scene, tree, sides, price, ticks, number):
        """The best of these [(harm in a tick, tile)] for so many men: from which it costs least to tear the house down in so
        many ticks, the way there counted in. The first of them are looked at exactly."""
        found = sorted(
            (tree.cost(tile) + ticks * (price + harm), tile)
            for harm, tile in sides
            if tree.cost(tile) is not None
        )[: max(CHECKED, number)]
        found = [
            (tree.cost(tile) + ticks * (price + scene.exactly(tile)), tile) for _, tile in found
        ]
        return [tile for _, tile in sorted(found)[:number]]

    @staticmethod
    def _out_of(scene, squad, tile, came=None):
        """The tiles of the way out of sight from this one: the way of the wave back, or the one he came."""
        for way in (
            squad.tree.way(tile) if squad.tree and squad.tree.cost(tile) is not None else None,
            came,
        ):
            if way:
                last = max((n for n, step in enumerate(way) if scene.hidden(step)), default=None)
                if last is not None:
                    return way[last:][::-1]
        return scene.out(tile, PRICE, waits=False)

    def _before(self, s, scene, nr):
        """The shooters who see this man at each step from now on, as far as his goal goes and out of there again."""
        return [] if nr in self.entry else self._line(s, scene, nr)

    def _line(self, s, scene, nr):
        """The same for one who stands at his last tile out of sight still."""
        (what, aim), here = self.goal[nr], tuple(s["positions"][nr])
        if what == "foe":
            return [scene.marks(here)] * FIGHTS
        tiles = self.tiles[nr]
        at = min(range(len(tiles)), key=lambda n: (apart(tiles[n], here), -n))
        line = [scene.marks(tile) for tile in tiles[at::EACH]]
        if what == "house":
            mates = sum(goal == (what, aim) for goal in self.goal.values())
            work = blows_for(s["houses"][aim]) * ROUND / mates
            line += [scene.marks(tiles[-1])] * steps_of(work)
        return line + [scene.marks(tile) for tile in self.back[nr][::EACH]]

    def _until(self, nr, here):
        """In how many ticks a man with a house begins to strike it."""
        if nr in self.razes:
            return -ROUND / 2
        way, ticks = [here, *self.path[nr]], 0
        if nr in self.entry:
            way += self.entry[nr][0]
        for one, other in zip(way, way[1:], strict=False):
            ticks += apart(one, other) * PACE
        return ticks

    def _rest(self, s, squad):
        """Those with nothing to do go to the tile on which all of hers gather before this castle, all of them onto that one. Where there
        is none, or no way leads there, they go out of sight, and somewhere else when somebody sees them there. So does he whom the way
        to that tile costs more than that, in health and time: he stays on his side of the castle and goes at the lord from there
        (_own_sides). Until 30.12.2026 all of them went to that one tile, whatever shot at them on the way, and away from the lord:
        96,500 of the 105,000 health her men lost before the storm of a match, and 15 of 18 men who left were led away from
        him (belege/2026-12-30_partie-heimweg, wer_wohin.txt and weg_vom_lord.txt)."""
        rests, meets = [], squad.meeting
        for nr in squad.units:
            goal = self.goal.get(nr, ("", None))
            if goal[0] in ("house", "lord", "foe") or (meets and goal == ("out", meets)):
                continue
            declined = goal[0] == "out" and meets and self.stays.get(nr) == meets
            if declined and (nr not in s["idle"] or s["scene"]().hidden(tuple(s["positions"][nr]))):
                continue
            if goal[0] == "out" and nr not in s["idle"] and not meets:
                continue
            rests.append((nr, goal[0]))
        if not rests:
            return
        scene = s["scene"]()
        cornered = set(self._cornered(s, squad, scene, self._shut_in(s, scene, [nr for nr, _ in rests])))
        rests = [one for one in rests if one[0] not in cornered]
        back = self._ways_back(s, squad, [nr for nr, _ in rests])
        ways_ = {}  # the tile where some of them stand -> (the way to the others, the way out of sight, whether they take that one, who)
        for nr, what in rests:
            here = tuple(s["positions"][nr])
            if here not in ways_:
                way = back.way(here)[::-1] if back and back.cost(here) is not None else None
                hides = scene.out(here, PRICE)
                far = way and apart(here, meets) > THERE  # who is with them already goes onto their tile
                both = [self._in_all(s, scene, squad, tiles) for tiles in (way, hides)] if far else ()
                stays = bool(far) and both[0] > both[1] + ALIKE
                ways_[here] = way, hides, stays, []
                if far:
                    looked = [
                        self._way(scene, (book.TO, tuple(tiles[-1])), tiles, -cost)
                        for tiles, cost in zip((way, hides), both, strict=True)
                    ]
                    those = ways_[here][-1]
                    self.weighed.append(book.Weighed(those, squad.enemy, looked, int(stays)))
            way, hides, stays, those = ways_[here]
            those.append(nr)
            if not way or stays:
                if stays:
                    self.stays[nr] = meets
                if what == "out" and (nr not in s["idle"] or len(hides) < 2):
                    continue
                way = hides
            self._send(nr, ("out", way[-1]), scene.stations(way, PRICE) or [way[-1]], way)

    def _cornered(self, s, squad, scene, men):
        """Those of these men who cannot get out of his castle (_shut_in) and have something to tear down within reach: they fall where
        they stand if they wait, so each goes at the house that is nearest to him."""
        if not men:
            return []
        houses = self._houses(s, squad.enemy)
        sides = {
            nr: [tile for _, tile in scene.sides(house) if tile not in self.vain.get(nr, ())]
            for nr, house in houses.items()
        }
        sides, trees, sent = {nr: tiles for nr, tiles in sides.items() if tiles}, {}, []
        for nr in men if sides else ():
            here = tuple(s["positions"][nr])
            if here not in trees:
                near = sorted(sides, key=lambda number, at=here: (off(at, houses[number]), number))[:LOOKED_AT]
                tree = scene.tree(here, PRICE, [sides[number] for number in near], FIELD)
                ends = [
                    (tree.cost(tile), number, tile)
                    for number in near
                    for tile in sides[number]
                    if tree.cost(tile) is not None
                ]
                trees[here] = (*min(ends)[1:], tree) if ends else None
            if trees[here] is None:
                continue
            number, tile, tree = trees[here]
            way = tree.way(tile)
            self._send(nr, ("house", number), scene.stations(way, PRICE) or [way[-1]], way, way[::-1])
            self.house[number] = houses[number]
            sent.append(nr)
        return sent

    @staticmethod
    def _in_all(s, scene, squad, tiles):
        """What it costs one man to go over these tiles and, about, from their end on to the lord."""
        lord = s["lord_tiles"].get(squad.enemy)
        return scene.costs(tiles, PRICE) + (PRICE * PACE * apart(tiles[-1], lord) if lord else 0.0)

    @staticmethod
    def _ways_back(s, squad, units):
        """The ways (cover.Tree) from the tile on which all of hers gather to these men of hers, None without such a tile."""
        if not squad.meeting:
            return None
        at, keep = {tuple(s["positions"][nr]) for nr in units}, s["keeps"][squad.enemy]
        far = max(apart(tile, keep) for tile in (squad.meeting, *at)) + THERE
        around, goals = (keep, max(FIELD_ROUND, far)), [[tile] for tile in sorted(at)]
        return s["scene"]().tree(squad.meeting, PRICE, goals, within=around)

    @staticmethod
    def _lord(s, enemy):
        """Where his lord stands: there his shooters gather."""
        return s["lord_tiles"].get(enemy) or s["keeps"][enemy]

    # --- his fighters ---

    def _meet(self, s, squad):
        """Whoever of his fighters has come close to one of them is met by the nearest of them, as many as win against him and
        those with him, until he has fallen or is far off again. Nobody goes in to one who stands near the keep, where all of
        his shooters hit them."""
        positions, kinds, foes = s["positions"], s["hostile_kinds"], self._foes(s)
        lord = self._lord(s, squad.enemy)
        at_lord = set(s["scene"]().strikes_at(lord)) if squad.storm else ()
        far = {
            foe: min(apart(tile, positions[nr]) for nr in squad.units) for foe, tile in foes.items()
        }
        far = {
            foe: tiles
            for foe, tiles in far.items()
            if tiles <= STRIKES or apart(foes[foe], lord) > INSIDE
        }
        # those they hunt who still stand, and have not gone to their lord. When the time is over that this was to take they think anew
        prey = squad.prey = {
            nr
            for nr in squad.prey
            if s["tick"] < squad.done
            and nr in s["hostile"]
            and ("foe", nr) not in self.avoided
            and apart(s["hostile"][nr], lord) > LORDS_REACH
        }
        at_him = {}
        for nr in squad.units:
            what, foe = self.goal.get(nr, (None, None))
            if what == "foe":
                if foe in prey or far.get(foe, HELP + 1) <= HELP:
                    at_him.setdefault(foe, []).append(nr)
                else:
                    self._free([nr])
        met = []
        for foe in sorted((nr for nr in far if far[nr] <= CLOSE), key=lambda nr: (far[nr], nr)):
            met.append(foe)
            tile, those = foes[foe], {}
            mates = [other for other in met if apart(foes[other], foes[foe]) <= HELP]
            for other in mates:
                those[kinds[other]] = those.get(kinds[other], 0) + 1
            want = 1
            if not set(those) <= set(SHOOTERS) and not squad.storm:
                want = math.ceil(SURE * battle.needed(those, ASSASSIN, FIGHT, far=HELP))
            busy = [nr for other in mates for nr in at_him.get(other, ())]
            short = max(want - len(busy), foe not in at_him)
            others = [
                nr
                for nr in squad.units
                if apart(positions[nr], tile) <= HELP
                and not (self.goal.get(nr, ("",))[0] == "foe" and self.goal[nr][1] in at_him)
                and not (foe not in at_him and self._lets_him_come(s, squad, foe, positions[nr]))
                # who has come to his lord strikes at him, whoever strikes at them
                and tuple(positions[nr]) not in at_lord
            ]
            others.sort(key=lambda nr, at=tile: (apart(positions[nr], at), nr))
            for nr in others[:short]:
                self._send(nr, ("foe", foe))
                at_him.setdefault(foe, []).append(nr)
        if prey and squad.wave == "works":
            self._after_them(s, squad, prey, at_him)

    def _puts_out(self, s, squad):
        """While a storm runs nobody turns on his soldiers - but on a fire thrower whose fire costs them more than to fell him does, and
        then as many as that takes (_to_fell). When he has fallen they go on to his lord.
        Until 01.01.2027 two went at each who stood within 11 tiles of one of them, whoever guarded him and whether they came to him or
        not, and nobody at one within INSIDE of his lord. In the two storms in which fire took most (matches 20 and 34 of
        belege/2026-12-31_augen/werfer_befehle.txt) his throwers stood 2 to 12 tiles from him, and not one man was sent at them."""
        press, positions, kinds = squad.storm, s["positions"], s["hostile_kinds"]
        burners = {
            foe: tuple(tile)
            for foe, tile in s["hostile"].items()
            if kinds.get(foe) == BURNER
            and foe not in s.get("unreachable", ())
            and ("foe", foe) not in self.avoided
        }
        at_him = {foe: [] for foe in burners}
        for nr, (foe, before) in list(self.detours.items()):
            if nr in squad.units and foe in burners and self.goal.get(nr) == ("foe", foe):
                at_him[foe].append(nr)
            elif nr in squad.units:
                del self.detours[nr]
                if self.goal.get(nr, ("foe", foe)) == ("foe", foe):
                    self._send(nr, *before)
        self.detours = {nr: one for nr, one in self.detours.items() if nr in positions}
        takes = self._burn(s, squad, burners)
        if not takes:
            return
        at_lord = set(s["scene"]().strikes_at(self._lord(s, squad.enemy)))
        free = {
            nr
            for nr in squad.units
            if self.goal.get(nr, ("",))[0] == "lord"
            and nr not in self.entry
            and tuple(positions[nr]) not in at_lord
        }
        new = 0  # the ways to one of them take 40 ms: to so many (HUNTS) she looks them up in one look, to the others in the next ones
        for foe in sorted(takes, key=lambda foe: (-takes[foe], foe)):
            # nobody is nearer to him than by the straight way: where that is too long already no other is looked for
            near = min((apart(positions[nr], burners[foe]) for nr in free), default=math.inf)
            known = s["tick"] < press.roads.get(burners[foe], (-1,))[0]
            if near * PACE >= press.lasts or (new == HUNTS and not known):
                continue
            new += not known
            sent = self._to_fell(s, squad, burners[foe], takes[foe], at_him[foe], free)
            if sent and not self._spares(press, {*self.detours, *sent}):
                continue
            for nr in sent:
                before = self.goal[nr], self.path[nr], self.tiles[nr], self.back[nr]
                self._send(nr, ("foe", foe))
                self.detours[nr] = foe, before
                free.remove(nr)

    def _spares(self, press, away):
        """Whether the others bring his lord down without these as likely as a storm must (LIKELY), or as likely as with them."""
        if press.stands is None:
            return True
        castle, hers, theirs = press.stands
        rest = [one for nr, one in hers.items() if nr not in away] + theirs
        return bool(rest) and self.aims.expect(castle, rest, press.worth)[1] >= min(LIKELY, press.chance)

    @staticmethod
    def _burn(s, squad, burners):
        """The health each of these fire throwers takes off this squad in a tick: of what somebody loses to all who reach him (BURNS) every
        one of them has an equal part. On walls, towers and keeps nothing burns."""
        scene, takes = s["scene"](), {}
        for nr in squad.units:
            here = tuple(s["positions"][nr])
            far = {foe: apart(here, tile) for foe, tile in burners.items()}
            by = [foe for foe in far if far[foe] <= BURNS[-1][0]]
            if by and scene.takes_fire(here):
                lost = next(lost for tiles, lost in BURNS if min(far.values()) <= tiles)
                for foe in by:
                    takes[foe] = takes.get(foe, 0.0) + lost / len(by)
        return takes

    @staticmethod
    def _roads_to(s, press, tile):
        """The ways to a tile on which a fire thrower stands, as the game leads who is told to attack him: on foot, and over walls only
        from where nobody gets to him on foot."""
        until, *roads = press.roads.get(tile, (-1,))
        if s["tick"] >= until:
            scene = s["scene"]()
            roads = scene.to_go(tile), scene.to_go(tile, climbs=True, far=press.lasts / PACE)
            press.roads[tile] = s["tick"] + SURVEY, *roads
        return roads

    def _to_fell(self, s, squad, tile, takes, at_him, free):
        """Who of the `free` goes at the fire thrower on this tile besides those who are `at_him`: as many as bring most, nobody when it
        brings nothing. It brings the fire he would throw (`takes` in a tick) from when he has fallen until the storm is over. It
        costs what his guards take off them, and the storm lasts longer without them. Nobody goes at one who is walled in or stands on
        a tower nobody climbs, or to whom the way is too long."""
        press, positions, health = squad.storm, s["positions"], s.get("health", {})
        on_foot, over = self._roads_to(s, press, tile)
        tiles = {}
        for nr in (*at_him, *free):
            here = tuple(positions[nr])
            cost = on_foot.cost(here)
            cost = over.cost(here) if cost is None else cost
            if cost is not None:
                tiles[nr] = cost
        # those who are on the way to him already come first: others only when these are too few
        row = [nr for nr in at_him if nr in tiles] + sorted(
            (nr for nr in free if nr in tiles), key=lambda nr: (tiles[nr], nr)
        )
        begun, best = len(row) - sum(nr in free for nr in row), (0.0, 0)
        # what it costs them in a tick that one man is missing
        missing = press.costs * FULL / max(1.0, press.lasts) / len(squad.units)
        # of men on one tile each sets off later than the one before him
        comes, on = [], {}
        for nr in row:
            here = tuple(positions[nr])
            rank = on[here] = on.get(here, -1) + 1
            waits = LATER * (rank // 2 + 1) if rank else 0
            comes.append((tiles[nr] * PACE + waits, health.get(nr, FULL)))
        for many in range(max(1, begun), len(row) + 1):
            if comes[many - 1][0] >= press.lasts:
                break
            fight = self._guarded_by(s, tile, sorted(comes[:many]))
            if fight is None:
                continue
            falls, lost = fight
            away = sum(falls + walks for walks, _ in comes[:many])
            brings = takes * (press.lasts - falls) - lost - away * missing
            if brings > best[0]:
                best = brings, many
            if best[1] == begun > 0:
                return []
        return row[begun : best[1]]

    @staticmethod
    def _guarded_by(s, tile, men):
        """(When the fire thrower on this tile falls to these, the health that costs them): [(the tick at which one of them is there, his
        health)], the first one first; None when they fall before he does. They come one by one, and whoever of his stands there or
        reaches them meanwhile strikes at them, his lord, too."""
        table, kinds = FIGHT["melee"], s["hostile_kinds"]
        left, blow = FIGHT["health"][BURNER], table[ASSASSIN][BURNER]
        by = [
            (apart(at, tile), table[kinds[foe]][ASSASSIN])
            for foe, at in s["hostile"].items()
            if kinds.get(foe) in table
        ]
        by += [(apart(at, tile), table[LORD][ASSASSIN]) for at in s["lord_tiles"].values()]
        # as many as come while one man alone would fell him
        within = STRIKES + left / blow / HIS_PACE
        loses = sum(takes for far, takes in by if far <= within)
        there, lost, men = [], 0.0, list(men)
        now = men[0][0]
        while there or men:
            while men and men[0][0] <= now:
                there.append(men.pop(0)[1])
            if not there:
                now = men[0][0]
                continue
            falls = now + left / (blow * len(there))
            dies = now + there[0] / loses if loses else math.inf
            then = min(falls, dies, men[0][0] if men else math.inf)
            lost += loses * (then - now)
            if then == falls:
                return falls, lost
            left -= blow * len(there) * (then - now)
            there[0] -= loses * (then - now)
            if then == dies:
                del there[0]
            now = then
        return None

    @staticmethod
    def _lets_him_come(s, squad, foe, here):
        """Whether he waits in cover for this man of theirs instead of going out to him: he stands where their shooters have a line to,
        her man where none has. What her men lost before the storm they lost mostly in such fights before his walls, 72,920 to 77,380
        health in each of three matches of 30.12.2026 (belege/2026-12-30_partie-probe, wo_getroffen_*.txt). A shooter does not come."""
        if squad.storm or foe in squad.prey or s["hostile_kinds"][foe] in SHOOTERS:
            return False
        there, scene = s["hostile"][foe], s["scene"]()
        return scene.shot(there) and not scene.shot(tuple(here)) and apart(here, there) > STRIKES

    def _after_them(self, s, squad, prey, at_him):
        """Whose man has fallen goes at the next one of those they hunt: at the one with fewest of them at him, the nearest of these."""
        positions = s["positions"]
        for nr in squad.units:
            if nr in squad.party and self.goal.get(nr, ("out",))[0] == "out":
                foe = min(
                    prey,
                    key=lambda his, here=positions[nr]: (
                        len(at_him.get(his, ())),
                        apart(s["hostile"][his], here),
                        his,
                    ),
                )
                self._send(nr, ("foe", foe))
                at_him.setdefault(foe, []).append(nr)
