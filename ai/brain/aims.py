"""What her assassins go at next: one reckoning for all there is to have, and no rule beside it.

What Daniel asked for on 26.12.2026: she is to choose her aims herself, as things are - his lord, his houses, this enemy or the
other one, now or with more men. No rule with a fixed number of ours says when she may go at a lord or with how many. So
everything her men could do next becomes one number: the gold it brings for the time it takes.

  his lord     with him falls all he has: his houses, and the soldiers he has paid for (fortune). And when the last lord has
               fallen she has won, and nothing else she has is there for anything but that: so to all that comes his share of what
               she has herself (prize). He has to fall, whatever it takes. So the only question is how soon that is over: until
               she has the men, one go at him or some of them, and until she has raised those anew who fell for it (over)
  his houses   one wave after the other, what falls there (wave.py), as far as he feels it (felt)
  less         at his houses what the men have cost who fall for it, and for all of them the time they are away: a man has to bring
               back what he has cost within the same time as a house she builds (PAYS_BACK). So nobody goes across the map for a few
               gold
  over         the time until it is done: until she has the men (wait), until they are there, and the storm or the waves

Nobody knows before how a storm goes. So it is played five times, from good luck to bad (LUCK for who stands before him, ON_THE_WAY for
who has yet to get there). He falls about as likely as the last case says in which he does and the first one in which he does not
(likely), and what it costs is the mean of the five. That answers what rules of ours used to say:

  how many    a few fall for nothing, and enough of them lose hardly more: he falls the likelier the more they are, and the time
              she waits for them rises, too. Where the one outweighs the other they set off
  how long    while they wait his castle grows (Storm at the tick they get there): so she does not wait for the last one
  split up    two enemies are worth more than one, as long as there are enough men for both (choose)
  together    men of hers and of her allies who are on the way there or wait there are counted: more of them only bring what they
              add. Who is at his lord already is not: that is over before others get there. So what is to be had then counts as
              far as it is likely to be there still (Others)
  or not      no way in, or a castle that takes more men than she can pay for: then his houses are what is left
  water       where only a moat keeps them from him slaves can open it first (sappers.py): one more storm, with what the slaves
              cost and the time until the lane is there

And every storm that is over tells her how things went (learn): from then on it is one more of the cases she reckons with.

An enemy who has assassins himself may have them at home, and nobody sees them there. So between good luck and bad none of them, a
quarter, half, three quarters and all stand beside his lord (HIDDEN) - until a man of hers is near enough to see for her. And while
she waits for more men he gets more, too: who thinks that he stands still waits for ever, always a few men short.

Nothing here talks to the game. strike.py asks here and leads them, run.py says it."""

import importlib.util
import inspect
import math
import os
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


assassin = _beside("assassin")
emplacement = _beside("emplacement")
garrison = _beside("garrison")
raid = _beside("raid")
sappers = _beside("sappers")
storm = _beside("storm")
units = _beside("units")
wave = _beside("wave")
ways = _beside("ways")
ASSASSIN, LORD, FULL, GOLD = assassin.ASSASSIN, assassin.LORD, assassin.FULL, assassin.GOLD
FIGHT = assassin.FIGHT

# So many times the losses she reckons did the storms cost, from good luck to bad: who can bear 0.94 times of them and still fells his
# lord does it in half of the cases, with the others in 10, 30, 70 and 90 of 100. For a storm that begins and for the rest of one
# that runs, for few men and for many: she reckons with each of them where he stands (storm.Storm.in_file). source: the 37 storms
# of 27.12.2026 at a Wolf or a Saladin, belege/2026-12-27_klicken/kolonne/einzeln_neu_storm.txt: 0.56, 0.80, 0.93, 1.20 and
# 1.46, in the middle 0.81 at the Wolf and 0.97 at Saladin, and 0.81 to 0.99 however many of them stood together. At 447
# looks at 49 storms under way (laufend_neu.txt) the rest cost 0.47, 0.75, 0.94, 1.20 and 1.72 times as much, and with the
# numbers here he fell in 50 of 100 where she says 50 to 70, in 77 where she says 70 to 90 and in 98 where she says more.
# Until 28.12.2026 every man had a tile of his own on the way, and his crossbowmen counted twice: the more men went together the
# darker was what she reckoned, and three tables more made up for it (a storm that runs, a plan, many men)
LUCK = (0.56, 0.8, 0.94, 1.2, 1.5)
# So many times as much for a plan, for a lord whose castle they are not at yet: some are shot at on the way or turn aside, and his castle
# has grown more than she thought. source: own choice SAI 27.12.2026, not measured. The 45 plans of 27.12.2026 say 1.2 to 3.5 where
# this says 0.7 to 2.0 (plan_neu.txt in the same folder), but their men stormed one by one, and she left many of those herself
ON_THE_WAY = 1.3
# LUCK and what she has learnt from her own storms (learn) belong to the reckoning they were measured with: storm.py and
# volley.py. Whoever changes what these come to measures LUCK anew and counts this up: lessons with another number say
# nothing to her any more (run.py lessons), and tests/test_brain_aims.py holds the two files against it. 5 since 28.12.2026
RECKONING = 5
STORM = 750  # source: belege/2026-12-26_raubzug/sturm3_tafel.txt - a storm takes 674 to 836 ticks from the last tile out of sight
# What part of the assassins he can have waits at his keep, in the same five cases: nobody knows, so each is as likely
HIDDEN = (0.0, 0.25, 0.5, 0.75, 1.0)
SEES = (
    20  # source: ai/brain/situation.py ASSASSIN_SEEN - so near to one of her soldiers she sees them
)

# What a soldier has cost who falls with his lord: gold, and his weapons at what the market takes for them (units.py)
FIGHTERS = frozenset(
    {"barracks", "mercenary_post", "cathedral"}
)  # engineers and what they build are not among them
SOLDIER = {kind: units.price(kind) for kind, unit in units.UNITS.items() if unit.raised in FIGHTERS}

# What she has paid for a man has to come back within so many ticks, as for a house of hers. source: ai/brain/economy.py -
# PAYBACK_MONTHS game months
PAYS_BACK = 9600
# What a computer lord feels of the houses that fall: by that part of what they were worth he has fewer soldiers later. source:
# belege/2026-12-26_raubzug/haeuser_und_besatzung_spaet.txt (27.12.2026), 22 matches against a Wolf and a Saladin whom nobody had stormed yet:
# for 100 gold of houses 0.28 soldiers fewer (give or take 0.24) at ticks 8,000 and 10,000 and 0.34 (0.22) after that, and none fewer at
# 5,000; a soldier of theirs is worth 75 gold. His table of soldiers says how many he keeps, not his gold (garrison.py)
FELT = 0.25
# The least gold for a tick a place of hers takes in once it has been built up. source: the same folder,
# was_die_burg_zurueckbringt.txt (27.12.2026): of 28 seats in the team probes 44 to 59 the poorest took in 559 gold from tick 4,000 to 12,000
POOR = 0.07
# What each piece of gold brings in a tick that goes into her castle instead of into men, from 4,800 ticks on
YIELDS = 0.00015  # source: belege/2026-12-26_raubzug/was_die_burg_zurueckbringt.txt (27.12.2026), 28 seats in the team probes 44 to 59
PLANS = 800  # source: own choice SAI 26.12.2026 - a game month: after it the way to a lord is looked for anew
# The health a tick is worth to each of those who go at a lord: fifteen men who bring 5,000 gold in 4,000 ticks miss 0.083 gold each
# for a tick they come later, and a man of 60 gold has 15,000. source: own choice SAI 27.12.2026, reckoned - Daniel's to decide
HURRY = 20.0
# So many steps at most from his lord does she look for a tile to gather on
FAR = 80  # source: own choice SAI 27.12.2026, not measured - Daniel's to decide
# And so many steps beyond the nearest one she has found. Who comes from farther away passes that one on his way to him
BEYOND = 40  # source: own choice SAI 27.12.2026
# Whoever climbs a wall that ends so near to his lord hangs there and strikes nobody: his soldiers stand above him on the keep.
# source: belege/2026-12-27_klicken/klettern_am_lord_starke.txt - at the Wolf's castle thirty men came over a wall three tiles from
# him, in both of two storms. In 98 of 100 looks at those who fought there they had nobody to strike, and he lost nothing; from
# two other sides, over walls 11 and 18 tiles from him, they took 38,000 to 272,000 off him
HANGS = 4
SAME = 4  # source: own choice SAI 27.12.2026 - so many tiles more on the way to one are as good as less
TRIES = 4  # source: own choice SAI 27.12.2026 - so many of the tiles to gather on does she follow the game's way from
# In so many ticks a castle gets half of what it got in as many before (growth). source: belege/2026-12-27_klettern/ergebnisse,
# k69_starke_lords.txt - four matches against a Wolf and a Saladin, asked before tick 3,500 for 1,500, 2,500 and 4,000 ticks ahead: this is
# off by 1.3, 0.8 and 1.3 who fight hand to hand and by 4.4, 5.6 and 5.4 shooters. The pace since her first look, kept up, was off by 3.9, 6.1
# and 10.6, and by 8.9, 12.5 and 17.2, all of them too many: these lords buy most of theirs with the gold they start with
WATCHED = 1600
GAP = 6  # source: own choice SAI 29.12.2026, not measured - a way so near to the narrows of another one takes the same entrance
NARROW = 3  # source: own choice SAI 29.12.2026, not measured - walls within so many tiles make a way narrow
MOVED = 3  # source: own choice SAI 27.12.2026 - and when his lord stands so many tiles from where he stood then
MEN = 4  # source: ai/brain/strike.py MEN - so many men at most at one house
LEAST = 2  # source: the same (LEAST)
# So many steps of a wave under the fire he has at the house, on the way in and on the way out, does she reckon with from afar;
# before his castle the real ways count (strike.py). source: own choice SAI 27.12.2026
SEEN_FOR = 2


class Siege(typing.NamedTuple):
    """A feasible shot plan from a free tent tile. The caller supplies total ticks
    (approach, construction and fire through destruction), and any additional
    gold for ammunition and protection. Tent updates alone are not game ticks.
    """

    kind: int
    place: tuple
    target: int
    reach: int
    cost: float
    work: float

    @classmethod
    def from_site(cls, engines, kind, place, target, work, extra=0):
        engine = engines.KINDS[kind]
        if not engine.stones or work <= 0 or extra < 0:
            raise ValueError("Expected a stone thrower, positive work and nonnegative costs")
        return cls(kind, place, target, engine.reach, engines.price(kind) + extra, work)


class Aim(typing.NamedTuple):
    """Something her men could do next."""

    enemy: int
    what: str  # "lord", "houses" or "siege"
    men: int  # with how many
    gold: float  # what it brings on average, less what it costs; his lord: what he is worth, for its share of the time it takes (over)
    work: float  # the ticks from setting off until it is done
    chance: float = 0.0  # how likely his lord falls
    lost: float = 0.0  # how many of them fall on average
    waits: float = 0.0  # the ticks until she has so many
    slaves: int = 0  # so many slaves go with them, who open his castle first (sappers.py)
    every: int = 0  # with so many of all her places at the same time (joint.py), 0 when these go by themselves
    siege: Siege | None = None

    @property
    def rate(self):
        """Gold for a tick, the waiting counted in."""
        return self.gold / max(1.0, self.work + self.waits)


class Others(typing.NamedTuple):
    """Who of hers and of her allies is out against an enemy already, as those will find it who come later."""

    men: int = 0  # so many will be there with them
    gone: float = 0.0  # how likely he has fallen by then, to those who are at his lord now


class Unseen(typing.NamedTuple):
    """The assassins of an enemy she has seen and who still live as far as she knows (`s["his_assassins"]`, run.py).
    The optional 3rd field `most` is preserved for backward compatibility and ignored in observation-only hiding."""

    all: int  # everywhere, now
    home: int  # of these at his castle: none who are known not to be there
    most: float = math.inf  # legacy 3rd field preserved for backward compatibility


class Way(typing.NamedTuple):
    """The way to a lord: over the tiles `walk` to the last one out of sight, and from there over `entry` to the tile from which
    they reach him. `opening`: what slaves have to do before anybody gets in there (sappers.Opening), None where they do."""

    walk: list
    entry: list
    opening: sappers.Opening | None = None


class Plan(typing.NamedTuple):
    """What her men at home do. `now`: they set off for this, None when it is worth more to wait; `more`: what the others go at,
    who are there beyond that or still have to come; `men`: how many she wants to have at home for all of it, 0 when nobody is
    missing; `gain`: the gold for a tick those who are missing bring; `slaves`: how many of these she wants to have there, 0
    when none is missing; `rate`: the gold for a tick of all of it."""

    now: Aim | None = None
    more: Aim | None = None
    men: int = 0
    gain: float = 0.0
    slaves: int = 0
    rate: float = 0.0


def apart(one, other):
    return max(abs(one[0] - other[0]), abs(one[1] - other[1]))


def fortune(s, enemy, gone=0):
    """The gold an enemy loses with his lord: what his houses are worth to him, and what his soldiers have cost him. `gone`: the worth
    of the soldiers who do not come to him any more already (Aims.stopped)."""
    houses = [
        house
        for house in (s.get("houses") or {}).values()
        if house.owner == enemy and house.kind != raid.CAMP
    ]
    his = sum(house.worth - house.same for house in houses)
    his += max(0, max((house.same for house in houses), default=0) - gone)
    for where in ("defence_kinds", "field_kinds"):
        for kind, number in (s.get(where) or {}).get(enemy, {}).items():
            his += SOLDIER.get(kind, 0) * number
    return his


def prize(s, enemy, gone=0):
    """The gold his lord is worth to her: what falls with him, and his share of all she has herself (`s["stake"]`: her gold, her houses and
    her men) - one of so many lords who stand between her and the end of the match. Without that nobody would go at a lord
    whose houses are all down: nothing falls with him any more, and he builds anew."""
    left = sum(place in s["keeps"] for place in s["enemies"])
    return fortune(s, enemy, gone) + s.get("stake", 0) / max(1, left)


def wait(s, more, slaves=0):
    """In how many ticks she has so many more assassins, and so many more slaves: her gold and the peasants at her fire have to be
    there for them. `s["means"]`: the "gold" she can spend on them, what comes in for a tick ("income"), all peasants at her
    "fire", and the ticks between two who come to her ("arrivals", None while nobody comes). They come before her open
    workplaces: what that costs her holds_up says."""
    more, slaves = max(0, more), max(0, slaves)
    if not more and not slaves:
        return 0.0
    means = s.get("means")
    if not means:
        return math.inf
    short = more * assassin.COSTS + slaves * raid.SLAVE_COSTS - means["gold"]
    men = more + slaves - means["fire"]
    by_gold = 0.0 if short <= 0 else short / means["income"] if means["income"] > 0 else math.inf
    by_men = 0.0 if men <= 0 else men * means["arrivals"] if means["arrivals"] else math.inf
    return max(by_gold, by_men)


def again(means, men, falls=0.0):
    """In how many ticks so many men more are there at these places of hers (`means`, one for each): out of what comes in - the
    workplaces that stand open now are filled by then ("jobs"), and it never stays below POOR - and out of the peasants who
    come. `falls`: so many men a tick fall in the meantime where others wait for them. math.inf when these are more."""
    if men <= 0:
        return 0.0
    gold = sum(max(POOR, one["income"] + one.get("jobs", 0.0)) for one in means) or POOR
    come = sum(1 / one["arrivals"] for one in means if one["arrivals"])
    rate = min(gold / assassin.COSTS, come or math.inf) - falls
    return men / rate if rate > 0 else math.inf


def last(s, enemy):
    """Whether no other lord stands any more: when this one falls the match is won."""
    return not any(place != enemy and place in s["keeps"] for place in s["enemies"])


def missed(s, enemy, men, chance, lost):
    """How many of the `lost` she raises anew after a storm of so many men at this lord (over): all of them. When he is the last one,
    only those who fall for nothing: whoever falls with him is needed no more. Until 28.12.2026 they counted at every lord. In
    nine team probes (28 to 67) 27 to 62 of her men lived when the first lord fell, 59 to 63 tiles from the second one, and he fell
    4,361 to 10,886 ticks after that (zwischen_*.txt in belege/2026-12-27_klettern/daten/marsch)."""
    return min(lost, (1 - chance) * men) if last(s, enemy) else lost


def over(means, waits, work, chance, lost):
    """In how many ticks his lord has fallen and she is as strong again as before, when she goes at him until he falls: in `waits` ticks
    her men are there, one go takes `work`, brings him down with `chance` and costs `lost` men, who are raised anew.
    Until 27.12.2026 a storm was the gold he brings less the gold the men cost who fall, for its time. With an honest chance
    that was next to nothing for a Wolf or a Saladin, and she saved up until tick 10,246 (team probe 58); with him three times as
    dear she went with 44 men at tick 3,555, and at the next lord 8,656 ticks after he had fallen (59). Both places together with all
    the gold they start with, 71 or 72 men at ticks 3,256 to 3,660: he fell by 7,839 in four of four matches (53, 54, 55, 57)."""
    return waits + (work + again(means, lost)) / chance if chance > 0 else math.inf


def presses(s, enemy):
    """What part of his lord's worth (prize) this enemy can still do her harm with: his soldiers, and those who will come to him as long
    as something stands where he raises them (raid.TRAINS). Whoever raises nobody any more has time to fall: then her gold brings more in
    her castle than in men who end the match a few months sooner (the owner's word of 30.12.2026; strike.Strikes.first)."""
    his = sum(
        SOLDIER.get(kind, 0) * number
        for where in ("defence_kinds", "field_kinds")
        for kind, number in (s.get(where) or {}).get(enemy, {}).items()
    )
    houses = (s.get("houses") or {}).values()
    his += sum(
        raid.TRAINS[kind]
        for kind in {house.kind for house in houses if house.owner == enemy} & set(raid.TRAINS)
    )
    whole = prize(s, enemy)
    return min(1.0, his / whole) if whole > 0 else 0.0


def _strict_fairness(s):
    """Whether opponent-identity-based priors (AI lord tables) must be suppressed."""
    return bool(s.get("strict_fairness")) or s.get("fairness_profile") == "fair_human_strict"


def felt(s, enemy):
    """What part of the worth of a house this enemy feels when it falls (FELT): whoever keeps as many soldiers as his gold buys, a human
    player or a SamurAI, all of it. Under strict fairness, never uses named AI lord identity."""
    if _strict_fairness(s):
        return 1.0
    return FELT if (s.get("rulers") or {}).get(enemy) in garrison.TABLES else 1.0


def holds_up(s, more):
    """The gold it costs her that so many more men come before her open workplaces. Whoever is raised is a peasant whom one of these
    would have had, and all of them get theirs by so much later. `s["means"]`: the peasants no work waits for ("idle", less than
    none while workplaces are open), and the gold all of those workplaces together would bring in a tick ("jobs").
    Until 27.12.2026 the workplaces came first, all 17 of her opening: she had her first assassin at tick 1,160 and thirteen at
    tick 1,880, with up to 2,000 gold in her chest from tick 400 on (belege/2026-12-26_raubzug/marsch_zeiten_232e90f7.txt)."""
    means = s.get("means") or {}
    taken = min(more, more - means.get("idle", 0))
    return max(0, taken) * (means.get("arrivals") or 0) * means.get("jobs", 0.0)


def work_lost(s, more, ticks):
    """The gold it costs her that so many more peasants of hers never go to work, over so many ticks: what each of those an open
    workplace waits for would have brought there. Who sits at her fire with nothing to do costs nothing."""
    means = s.get("means") or {}
    taken = max(0, min(more, more - means.get("idle", 0), means.get("open", 0)))
    return taken * means.get("jobs", 0.0) / means["open"] * ticks if taken else 0.0


def back(s):
    """Within how many ticks the gold of a man has to come back: PAYS_BACK - or, while her fighters hold back gold that her castle
    has a use for, as fast as it would come back there (means, "back")."""
    return min(PAYS_BACK, (s.get("means") or {}).get("back") or PAYS_BACK)


def rent(men, ticks, slaves=0, within=PAYS_BACK):
    """What it is worth to her, in gold, to have so many men for so long, and so many slaves: `within` so many ticks (back) they
    bring back what they have cost."""
    return (men * assassin.COSTS + slaves * raid.SLAVE_COSTS) * ticks / within


def unseen(scene, way):
    """Which tile of a way is the last one before somebody sees them. Those who go on from a castle that has fallen may start
    before somebody's eyes."""
    seen = [not scene.hidden(tile) for tile in way]
    if False not in seen:
        return 0
    first = seen.index(False)
    return seen.index(True, first) - 1 if True in seen[first:] else len(way) - 1


def climbs(entry):
    """The last tile where they hang at a wall on this way in, None where it leads over none. `entry` as Scene.paced() has it: whoever
    climbs stands on the same tile more than once."""
    pairs = zip(entry, entry[1:], strict=False)
    return next((one for one, two in reversed(list(pairs)) if one == two), None)


def stuck(entry, lord):
    """Whether this way in ends over a wall right before his lord (HANGS)."""
    wall = climbs(entry)
    return wall is not None and apart(wall, lord) <= HANGS


def gatherings(scene, trees, lord, end=None, men=1):
    """The tiles where they are well off to gather before a storm, the best first. Nobody sees them there, no shooter hits anybody
    on them and nobody strikes there, and what a man loses from his start to there and from there to his lord is as little as can
    be: the first on the way of her choice (`trees`: a Tree of these ways for every tile from which some of them come - all have
    one to it, and the longest counts), the other on the shortest one: on foot to `end`, the tile beside him where such a way
    ends, and without one over his walls, for so the game leads whoever is told to attack him. From where that way ends in a wall
    right before him nobody gathers (HANGS). Of tiles that are as good as one another (SAME) the nearest to him comes first: there
    they wait for each other. `men`: so many go in together, and an arrow hits one of them.
    Until 27.12.2026 a tile was good enough to which no shooter had a free line at that look. In the team probes 53 and 54 the men
    who had felled Saladin went for such a one 11 tiles from the Wolf. In front of his castle they turned back, all 15 of his
    shooters had them in sight by then and kept them there: 44 men lost 188,000 of 424,000 health in 420 ticks. In probe 55 they
    gathered out of sight: one of 50 men fell in 1,300 ticks, and the Wolf fell to them. Whoever was nearer than 24 tiles to one of
    his soldiers in the 800 ticks before loses eight times as much where he waits, 28 to 30 tiles from them, as who was not
    (warten_nach_naehe.txt, wartende_53.txt and sturm_55_wolf.txt in belege/2026-12-26_raubzug)."""
    go = scene.to_go(end) if end else scene.to_go(lord, climbs=True, far=FAR)
    if getattr(go, "order", None) is not None:
        cells = go.order
    else:
        cells = [
            cell
            for _, cell in sorted(
                (go.costs[cell], cell) for cell, done in enumerate(go.done) if done == 1
            )
        ]
    go_costs, go_before = go.costs, go.before
    go_costs_raw = getattr(go_costs, "_mv", go_costs)
    go_before_raw = getattr(go_before, "_mv", None)
    ahead, found, most = {}, [], math.inf
    level = scene.level
    fights_get = scene.fights.get
    heat_get = scene.heat.get
    aim_obj = getattr(scene, "aim", None)
    who_overridden = scene._who_overridden() if hasattr(scene, "_who_overridden") else True
    fast_harm = (
        aim_obj is not None and not who_overridden and getattr(aim_obj, "_takes_exact", False)
    )
    if fast_harm:
        if aim_obj._takes_snap != getattr(
            sys.modules.get("samurai_cover"), "TAKES", aim_obj._takes_snap
        ):
            aim_obj._sync_takes()
            fast_harm = bool(aim_obj._takes_exact)
    takes_tenths = aim_obj._takes_tenths if fast_harm else None
    has_shot_at = aim_obj._has_shot_at if (aim_obj is not None and not who_overridden) else None
    surely = getattr(sys.modules.get("samurai_cover"), "SURELY", None)
    if surely is None:
        fast_harm = False
    lx, ly = lord
    wide = ways.WIDE
    pace = assassin.PACE
    inv_men = 1.0 / men
    single_tree = trees[0] if len(trees) == 1 else None
    single_costs_raw = (
        getattr(single_tree.costs, "_mv", single_tree.costs) if single_tree is not None else None
    )
    single_done = single_tree.done if single_tree is not None else None
    for cell in cells:
        far = go_costs_raw[cell]
        if far > most:
            break
        if go_before_raw is not None:
            to = go_before_raw[cell]
            if to < 0:
                ahead[cell] = 0.0
                continue
        else:
            to = go_before[cell]
            if to is None:
                ahead[cell] = 0.0
                continue
        lvl = level[cell]
        if fast_harm:
            hits_h = surely[lvl] * (takes_tenths[cell] / 10.0) if lvl else 0.0
            harm = hits_h + fights_get(cell, 0.0) + heat_get(cell, 0.0)
        else:
            harm = scene._harm(cell)
        steps = far - go_costs_raw[to]
        if steps > 1:
            to_x = to % wide - 2
            to_y = to // wide - 2
            dx = to_x - lx
            if dx < 0:
                dx = -dx
            dy = to_y - ly
            if dy < 0:
                dy = -dy
            hangs = (dx if dx >= dy else dy) <= HANGS
        else:
            hangs = False
        if hangs:
            ahead[cell] = math.inf
            continue
        a_val = ahead[to] + steps * pace * (HURRY + harm * inv_men)
        ahead[cell] = a_val
        if not lvl and not harm and a_val < math.inf:
            is_shot = has_shot_at(cell) if has_shot_at is not None else bool(scene.who[cell])
            if not is_shot:
                if single_tree is not None:
                    if single_done[cell] == 1:
                        found.append(
                            (
                                single_costs_raw[cell] + a_val,
                                far,
                                (cell % wide - 2, cell // wide - 2),
                            )
                        )
                        if far + BEYOND < most:
                            most = far + BEYOND
                elif all(tree.done[cell] == 1 for tree in trees):
                    found.append(
                        (
                            max(tree.costs[cell] for tree in trees) + a_val,
                            far,
                            (cell % wide - 2, cell // wide - 2),
                        )
                    )
                    if far + BEYOND < most:
                        most = far + BEYOND
    least = min(found, default=(0.0,))[0] + SAME * assassin.PACE * HURRY
    found.sort(key=lambda one: (max(one[0], least), one[1], one[2]))
    return [tile for _, _, tile in found]


def likely(ends):
    """How likely his lord falls, as the cases of luck tell it that were played. `ends`: for each of them, from good luck to bad, what
    was left at its end - of the men when he fell, as a part of their health, and of him, as a part below 0, when he did not.
    Somewhere between the last case with which he falls and the first one with which he does not it turns, and how near to either
    of them these two parts say.
    Until 27.12.2026 only the number of these cases counted: 0, 20, 40 ... of 100, and four slaves of his more or less were 20 of 100. Of
    the 25 storms that day which did not bring down a Wolf or a Saladin she had left eight after 126 to 846 ticks with nobody lost
    (sturm_verlassen.txt in belege/2026-12-27_klicken)."""
    many, fell = len(ends), sum(end > 0 for end in ends)
    if 0 < fell < many:
        above, below = ends[fell - 1], -ends[fell]
        turns = above / (above + below) if above + below > 0 else 0.5
    elif fell:  # with every one of them: how far beyond the last one, by how fast it gets worse from the one before to it
        slope = ends[-2] - ends[-1]
        turns = min(0.5, ends[-1] / slope) if slope > 0 else 0.5
    else:
        slope = ends[0] - ends[1]
        turns = 1 - min(0.5, -ends[0] / slope) if slope > 0 else 0.5
    return max(0.0, min(1.0, (fell - 0.5 + turns) / many))


def reaches(way, pace=assassin.PACE):
    """The ticks until they stand at the end of the `walk` of a Way with nothing between them and his lord but himself: until they are
    there, with `pace` ticks for a tile, and until slaves have opened his castle."""
    return max((len(way.walk) - 1) * pace, way.opening.ticks if way.opening else 0.0)


NOBODY = Others()


class Aims:
    """What there is to have, reckoned at one picture (army.py says what is in it); and what she has learnt."""

    def __init__(self, learnt=None, frozen=False):
        # her own storms: so many times the losses she had reckoned; caller's list is kept when given so her seats learn together
        self.learnt = [] if learnt is None else learnt
        self.frozen = bool(frozen)
        self.ways = {}  # enemy -> (tick, where his lord stood, the Way from her keep or None)
        self.over = {}  # enemy -> the meeting tile that Way leads over, None without one
        self._ways_rev = {}  # enemy -> (road_ref, road_uid, road_rev) when self.ways[enemy] was cached
        # enemy -> [(tick, how many who fight hand to hand, how many shooters)] stood at his castle: all she has seen in the last
        # WATCHED ticks, and what she saw before that last
        self.looks = {}
        self.bare = {}  # enemy -> until when no wave at his houses is thought worth it from afar: on the spot none was
        self.meetings = {}  # enemy -> the tile on which all of hers gather who go at his lord (meeting)
        # enemy -> the health her own men have taken off his lord. It does not come back: in the game's code only a power of
        # Crusader Extreme gives health back (0x004A36B0, called at 0x00459E40), and in 34 records no wounded soldier got
        # better (belege/2026-12-26_raubzug/wer_heilt.txt). So a storm that fails helps the next one
        self.wounds = {}
        self.trains = {}  # enemy -> which kinds of raid.RECRUITS she has seen at his castle (stopped)
        # enemy -> [how many times slaves of hers have set about opening his castle, how many times it was open then] (opens)
        self.lanes = {}
        self.scenes = None, {}  # a scene, and what she has looked up in it (once)
        self._scenes_rev = None
        self.took = {}  # (enemy, which case of luck) -> how many men his lord took when she reckoned it last (needs)
        # enemy -> [(how many men, the ticks from her keep until it is over, how likely he falls, how many of them that costs)] of
        # the storms at his lord she has reckoned last: what it takes to begin anew (strike.Strikes._anew)
        self.tried = {}
        self.offered = []  # all of them, of every number of men
        self.looked_at = []  # the best of each kind at each enemy when she chose last, the best one first (choose)
        self.under_way = []  # and what those who were out already did to a lord then: how likely he falls to them (Aim)
        # Per-observation memoization caches for `offers()` and `choose()`, auto-cleared when the
        # active scene, road revision, tick, or learned/wound/meeting state advances.
        self._memo_epoch = None
        self._offers_cache = {}
        self._choose_cache = {}

    @staticmethod
    def pace(s, start):
        """The ticks her men need for a tile from there on, up to his lord. `s["march"]`: from her keep (strike.py, plan)."""
        return s.get("march", assassin.PACE) if tuple(start) == tuple(s["home"]) else assassin.PACE

    @property
    def luck(self):
        """Five cases from good luck to bad: of those measured (LUCK) and the storms of her own that are over, each of them one."""
        cases = sorted([*LUCK, *self.learnt])
        return [cases[int((2 * n + 1) * len(cases) / 10)] for n in range(5)]

    @property
    def planned(self):
        """The same for a storm whose men are not at his castle yet (ON_THE_WAY)."""
        return [ON_THE_WAY * case for case in self.luck]

    def stopped(self, s, enemy):
        """The worth of the soldiers who do not come to him any more already: she has seen a house of raid.RECRUITS at his castle, and
        it does not stand now. The others of them stop nobody else."""
        stands = {h.kind for h in (s.get("houses") or {}).values() if h.owner == enemy}
        seen = self.trains.setdefault(enemy, set())
        seen |= stands & raid.RECRUITS.keys()
        return max((raid.RECRUITS[kind] for kind in seen - stands), default=0)

    # --- his lord ---

    def health(self, s, enemy):
        """What his lord has left: what the game gives the lord of this player, less what her men have taken off him - those of this
        place and of her others (`s["wounds"]`)."""
        taken = self.wounds.get(enemy, 0) + (s.get("wounds") or {}).get(enemy, 0)
        # as long as he stands he has something left, whatever she has reckoned
        return max(1.0, self.full(s, enemy) - taken)

    @staticmethod
    def full(s, enemy):
        """The health the game gives the lord of this player (`s["lords_full"]`)."""
        return (s.get("lords_full") or {}).get(enemy, FIGHT["health"][LORD])

    def way(self, s, enemy, start, opening=None):
        """The Way from a tile to his lord, None when there is none. That from her keep is kept for a game month, or until he
        stands somewhere else. Where none leads to him from her keep she looks whether slaves can open one (`s["fills"]`: the
        bridge knows the order for it). `opening`: they are about to do this (sappers.Opening). While all of hers have one tile on
        which they gather (meetings) it leads over that."""
        lord, tick, start = s["lord_tiles"].get(enemy), s["tick"], tuple(start)
        if lord is None:
            return None
        home, meets = start == tuple(s["home"]), None if opening else self.meetings.get(enemy)
        scene = None
        if home and self.over.get(enemy) == meets:
            kept = self.ways.get(enemy)
            if kept and 0 <= tick - kept[0] < PLANS and apart(lord, kept[1]) <= MOVED:
                road = s.get("road")
                if callable(road):
                    road = road()
                if road is None:
                    scene = s["scene"]()
                    road = getattr(scene, "map", None)
                if road is None:
                    if enemy not in self._ways_rev:
                        return kept[2]
                else:
                    cur_sig = (getattr(road, "_uid", id(road)), getattr(road, "_rev", 0))
                    if self._ways_rev.get(enemy) == cur_sig:
                        return kept[2]

        fills = home and s.get("fills")

        def look():
            sc = scene if scene is not None else s["scene"]()
            entry = self.way_in(sc, meets, lord) if meets else None
            there = self._to(sc, start, meets) if entry else None
            if there:
                return Way(there, entry)
            foot = sc.march(start, sc.strikes_at(lord), s["keeps"][enemy], walls=False)
            # his walls are all around him: the way over the first of them on the shortest way only where none is better
            over = None if foot or opening else self.gathered(sc, start, lord)
            if over:
                return over
            if getattr(self.marched, "__func__", None) is Aims.marched:
                return self.marched(
                    s, enemy, start, opening, fills, foot, foot_tried=(foot is None)
                )
            return self.marched(s, enemy, start, opening, fills, foot)

        # several of her questions in one look begin where a squad stands (strike.py)
        key = "way", enemy, start, fills, meets
        sc_for_once = scene if scene is not None else s["scene"]()
        found = look() if opening else self.once(sc_for_once, key, look)
        if home:
            self.ways[enemy], self.over[enemy] = (tick, lord, found), meets
            road_after = getattr(sc_for_once, "map", None)
            if road_after is not None:
                self._ways_rev[enemy] = (
                    getattr(road_after, "_uid", id(road_after)),
                    getattr(road_after, "_rev", 0),
                )
            else:
                self._ways_rev.pop(enemy, None)
        return found

    def _from(self, scene, start):
        """The ways over all the ground from this tile, to somebody who is in a hurry (HURRY)."""
        return self.once(scene, ("tree", start), lambda: scene.tree(start, HURRY))

    def _to(self, scene, start, tile):
        """The tiles of the best of these ways to one tile, None when none leads there."""
        there = self.scenes[1].get(("tree", start)) if self.scenes[0] is scene else None
        there = there or scene.tree(start, HURRY, [[tile]])
        return there.way(tile) if there.cost(tile) is not None else None

    def way_in(self, scene, tile, lord):
        """The game's own way to his lord for those who stand on this tile when they are told to attack him, up to the first one from
        which they reach him. None when none leads to him, or only one into a trap (stuck)."""

        def look():
            led, beside = scene.led(tile, lord), set(scene.strikes_at(lord))
            entry = scene.paced(led.tiles) if led else []
            end = next((n for n, step in enumerate(entry) if step in beside), None)
            return None if end is None or stuck(entry[: end + 1], lord) else entry[: end + 1]

        return self.once(scene, ("in", tile, lord), look)

    def entrances(self, s, enemy, start, known):
        """[(a tile to gather on, the game's own way in from there)] through the entrances to his castle that none of the `known` ways
        takes, the nearest first: another gap in his walls, an open gate on another side. Which of them costs least only the whole
        reckoning says (strike.py, _by): who stands there, who shoots at it from his towers, what burns.
        On 29.12.2026 only the nearest gap was ever looked at, with 40 spearmen in it as with nobody
        (belege/2026-12-29_mauer/engpass.py)."""
        scene, lord = s["scene"](), s["lord_tiles"][enemy]
        tree = self._from(scene, start)
        ends = [tile for tile in scene.strikes_at(lord) if tree.cost(tile) is not None]
        if not ends:
            return []
        go = scene.to_go(min(ends, key=lambda tile: (tree.cost(tile), tile)))
        if getattr(go, "order", None) is not None:
            near_cells = go.order
        else:
            near_cells = [
                cell
                for _, cell in sorted(
                    (go.costs[cell], cell) for cell, done in enumerate(go.done) if done == 1
                )
            ]
        go_done, tree_done = go.done, tree.done
        if getattr(tree, "_topo", None) is not None:
            there_cells = [cell for cell in tree._topo if go_done[cell] == 1]
        else:
            there_cells = [
                cell
                for _, cell in sorted(
                    (tree.costs[cell], cell) for cell in near_cells if tree_done[cell] == 1
                )
            ]
        near_set = set(near_cells)
        his = [tile for nr, tile in s["hostile"].items() if s["hostile_kinds"].get(nr) != LORD]
        shut, found = [self.narrows(scene, way, lord, his) for way in known], []
        go_costs, go_before = go.costs, go.before
        tree_costs, tree_before = tree.costs, tree.before
        step_cost = assassin.PACE * HURRY
        candidates = sorted(
            (tree_costs[cell] + go_costs[cell] * step_cost, go_costs[cell], tile, cell)
            for cell in near_cells
            if tree_done[cell] == 1
            and not scene.level[cell]
            and apart(tile := ways.tile_of(cell), lord) > 2 * GAP
            and not scene._harm(cell)
        )
        wide, size = ways.WIDE, ways.SIZE
        closed_mask = bytearray(ways.CELLS)
        stamped = 0

        def stamp_box(at):
            ax, ay = at
            x0, x1 = max(0, ax - GAP), min(size - 1, ax + GAP)
            y0, y1 = max(0, ay - GAP), min(size - 1, ay + GAP)
            for y in range(y0, y1 + 1):
                base = (y + 2) * wide + 2
                for c in range(base + x0, base + x1 + 1):
                    if c in near_set:
                        closed_mask[c] = 1

        while len(found) < TRIES and all(shut):
            while stamped < len(shut):
                stamp_box(shut[stamped])
                stamped += 1
            # whose way to there or on to his lord leads through one of these
            barred_in, barred_to = closed_mask[:], closed_mask[:]
            for cell in near_cells:
                prev = go_before[cell]
                if prev is not None and barred_in[prev]:
                    barred_in[cell] = 1
            for cell in there_cells:
                prev = tree_before[cell]
                if prev is not None and barred_to[prev]:
                    barred_to[cell] = 1
            tile = next(
                (
                    cand_tile
                    for _, _, cand_tile, cell in candidates
                    if not barred_in[cell] and not barred_to[cell]
                ),
                None,
            )
            if tile is None:
                break
            entry = self.way_in(scene, tile, lord)
            shut.append(self.narrows(scene, tree.way(tile) + (entry or []), lord, his) or tile)
            if entry:
                found.append((tile, entry))
        return found

    @staticmethod
    def narrows(scene, way, lord, his):
        """The tile where a way leads through his walls: the one with most of them around it. In a castle without walls the one with most
        of his men around it; None when there is neither."""
        logic, best = scene.map.logic, (0, 0, None)
        for tile in dict.fromkeys(way):
            if apart(tile, lord) <= 2 * GAP:
                continue
            x, y = tile
            steps = range(-NARROW, NARROW + 1)
            around = [(x + a, y + b) for a in steps for b in steps]
            walls = sum(bool(logic[ways.cell(at)] & ways.WALL) for at in around if ways.on_map(at))
            men = sum(apart(tile, at) <= GAP for at in his)
            if (walls, men) > best[:2]:
                best = walls, men, tile
        return best[2]

    def meeting(self, s, enemy, starts, men):
        """The tile on which so many men gather who come from these tiles and go at this lord together, None when there is none: the one
        from which it costs them least until they are at him, the time until the last of them is there counted in. From there on
        the game leads them, with one order for all: its own way in counts, and not only its length. At one castle the fire on it
        cost a troop 41,000 health from one of these tiles and 75,000 from another (belege/2026-12-27_klicken/treffpunkt_wahl.txt).
        Of tiles that are as good as one another (SAME) it is the nearest to him.

        Until 27.12.2026 each place gathered on a tile of its own, and there within ten tiles of it. In 37 storms of that day the typical man
        stood on a tile with nobody to three others when he heard the order, and the men of two places came to the lord 125 ticks apart.
        Where at least three of four who ever came to him stood around him at once the storm cost 0.72 times what she had reckoned, and
        where fewer than half did 1.16 times. Played anew from one tile 25 tiles before him, with 44 men on average instead of the 73
        of the matches, he fell in 82 of 88 cases instead of 51, and 7 men were lost instead of 22 (belege/2026-12-27_klettern/daten/marsch,
        gesammelt_ende.txt).

        Whoever cannot come to where most of them are (`starts[0]`) does not count: he is shut in behind his walls since a storm that
        was broken off. Until 28.12.2026 one such man left all the others without a tile, and she looked for another one 800 ticks
        later at the earliest (repro6_one_man_shut_in.py in belege/2026-12-27_klicken/pruefer14)."""
        scene, lord = s["scene"](), s["lord_tiles"][enemy]
        most, tried, least, best = self._from(scene, starts[0]), [], math.inf, None
        trees = [most, *(self._from(scene, at) for at in starts[1:] if most.cost(at) is not None)]
        beside = [tile for tile in scene.strikes_at(lord) if trees[0].cost(tile) is not None]
        end = min(beside, key=lambda tile: (trees[0].cost(tile), tile), default=None)
        for tile in gatherings(scene, trees, lord, end, men):
            if any(apart(tile, other) <= MOVED for other in tried):
                continue
            tried.append(tile)
            entry = self.way_in(scene, tile, lord)
            if entry:
                walk = max(tree.cost(tile) for tree in trees)
                costs = men * walk + scene.costs(entry, HURRY * men, men)
                if costs < least - men * SAME * assassin.PACE * HURRY:
                    least, best = costs, tile
            if len(tried) == TRIES:
                break
        return best

    @staticmethod
    def marched(s, enemy, start, opening, fills, foot=None, *, foot_tried=False):
        """The Way over the last tile out of sight on the shortest way to his lord, or over the ground before the water that slaves
        fill in, where that is what it takes. None when neither leads to him. `foot`: the way on foot, when it is known."""
        scene, lord, keep = s["scene"](), s["lord_tiles"][enemy], s["keeps"][enemy]
        beside = scene.strikes_at(lord)
        if foot:
            tiles = foot
        elif (
            foot_tried
            and getattr(getattr(scene.march, "__func__", None), "__qualname__", None)
            == "Scene.march"
        ):
            tiles = scene.march(start, beside, keep, on_foot=False)
        else:
            tiles = scene.march(start, beside, keep)
        if tiles:
            opening = None
        else:
            if opening is None and fills:
                opening = sappers.opening(s, scene, enemy, start)
            if opening:
                scene = sappers.through(scene, opening.lane)
                tiles = scene.march(start, beside, keep)
        if not tiles:
            return None
        ahead = scene.ahead(tiles)
        if opening:  # they gather before the water
            lane = set(opening.lane.tiles)
            ahead = ahead[: next((n for n, tile in enumerate(ahead) if tile in lane), len(ahead))]
        last = unseen(scene, ahead)
        return Way(tiles[: last + 1], scene.as_led(tiles, lord, last)[last:], opening)

    def gathered(self, scene, start, lord):
        """The Way over the best tile to gather on (gatherings), None where there is none. The tiles near one from which the game leads
        them into a trap (stuck) after all are not tried again. It takes half a second, so she looks for it only where the shortest
        way leads over a wall: his lord behind walls had 295,000 left after two storms from its last tile out of sight, all he
        had, and 22,760 after one from a tile this one finds (belege/2026-12-27_klicken/lock3, ergebnis.txt)."""
        there, bad = self._from(scene, start), []
        for tile in gatherings(scene, [there], lord):
            if any(apart(tile, other) <= MOVED for other in bad):
                continue
            entry = self.way_in(scene, tile, lord)
            if entry:
                return Way(there.way(tile), entry)
            bad.append(tile)
            if len(bad) == TRIES:
                break
        return None

    def opens(self, enemy):
        """How likely her slaves open his castle when they set about it: by how often they did, one more time that they did counted
        in."""
        tried, opened = self.lanes.get(enemy, (0, 0))
        return (opened + 1) / (tried + 1)

    def castle(self, s, enemy, entry, then, but=(), pace=assassin.PACE, *extra):
        """A storm.Storm on the way in to his lord, at his castle as it will stand at the tick `then`: whoever stands there now,
        and as many more as a castle grows by until then (growth). `but`: these soldiers of his have fallen by then;
        `pace`: the ticks her men need for a tile of the way in."""
        if extra:
            # Backward compatibility for legacy `(s, enemy, entry, then, more, but, pace)` callers:
            # `more` is ignored (F14: own future recruits never inflate enemy hidden assassins).
            but = pace
            pace = extra[0]
        scene, lord, kinds = s["scene"](), s["lord_tiles"][enemy], s["hostile_kinds"]
        fighters = {
            nr: (tile, kinds[nr])
            for nr, tile in s["hostile"].items()
            if kinds.get(nr) not in assassin.SHOOTERS and kinds.get(nr) != LORD and nr not in but
        }
        by_kind = (s.get("defence_kinds") or {}).get(enemy, {})
        grown, fire = self.growth(s, enemy, then)
        # F14: never synthesize unseen assassins via garrison growth reinforcement.
        hand = {
            kind: number
            for kind, number in by_kind.items()
            if kind in FIGHT["health"]
            and kind not in assassin.SHOOTERS
            and kind not in (ASSASSIN, LORD)
        }
        ruler = None if _strict_fairness(s) else (s.get("rulers") or {}).get(enemy)
        most = garrison.KINDS.get(ruler, SPEARMAN) if ruler is not None else SPEARMAN
        if most == ASSASSIN:
            most = SPEARMAN
        kind = max(hand, key=lambda kind: (hand[kind], kind), default=most)
        fighters.update({-n: (lord, kind) for n in range(1, round(grown) + 1)})
        comes = storm.comes_at(entry, lord, fighters, pace)
        sees, shows, burns, volleys = self.seen(scene, entry)
        if but:
            sees = [{nr: one for nr, one in seen.items() if nr not in but} for seen in sees]
            volleys = None
        goal, hiding = self.health(s, enemy), self.hiding(s, enemy)
        there = storm.comes_at(entry, lord, {0: (lord, ASSASSIN)}, pace) if hiding else []
        where = there[0][0] if there else 0
        trap = stuck(entry, lord)
        found = sees, shows, comes, FIGHT, ASSASSIN, LORD, fire, goal, hiding, where, burns, pace
        return storm.Storm(*found, trap, volleys)

    def once(self, scene, key, look):
        """What look() finds in this scene: looked up once, as long as the scene is the same. `key`: what is asked."""
        road = getattr(scene, "map", None)
        rev = (
            (getattr(road, "_uid", id(road)), getattr(road, "_rev", 0))
            if road is not None
            else None
        )
        if self.scenes[0] is not scene or self._scenes_rev != rev:
            self.scenes = scene, {}
            self._scenes_rev = rev
        if key not in self.scenes[1]:
            self.scenes[1][key] = look()
        return self.scenes[1][key]

    def seen(self, scene, entry):
        """(who sees each tile of this way in, whether an assassin is seen there, what a flame takes off him there, and a table for
        what his shooters take off which groups on it): the same for every number of men and every tick she reckons with."""

        def look():
            each = [(scene.sees(tile), scene.shows(tile), scene.burns(tile)) for tile in entry]
            return *(list(part) for part in zip(*each, strict=True)), {}

        return self.once(scene, ("entry", *entry), look)

    def growth(self, s, enemy, then):
        """(how many more who fight hand to hand stand at his castle at the tick `then`, so many times the shooters who stand there
        now). The castle of a computer lord grows as those of the same lord did in earlier matches (garrison.py; `s["rulers"]` says who
        he is). For an unknown opponent start from the mean of the recorded castles. With observed growth instead,
        in the next WATCHED ticks his gets half of what it got in the last,
        then half of that, and so on. For all but the Snakes that rule stood in until 27.12.2026: in the first 2,000 ticks, when a
        Saladin goes from nobody to thirty, she asked for 20 men, then for 66 and then for 16 again, and in between she raised
        nobody (team probe 41, ticks 1,000 to 2,000)."""
        now, kinds = s["tick"], (s.get("defence_kinds") or {}).get(enemy, {})
        fight = {
            kind: n
            for kind, n in kinds.items()
            if kind in FIGHT["health"] and kind not in (LORD, ASSASSIN)
        }
        shoot = sum(n for kind, n in fight.items() if kind in assassin.SHOOTERS)
        here = sum(fight.values()) - shoot, shoot
        looks = self.looks.setdefault(enemy, [])
        if looks and now < looks[-1][0]:
            looks.clear()
        if not looks or looks[-1][0] < now:
            looks.append((now, *here))
        while len(looks) > 1 and looks[1][0] <= now - WATCHED:
            looks.pop(0)
        lord = None if _strict_fairness(s) else (s.get("rulers") or {}).get(enemy)
        if lord in garrison.TABLES:
            more = [garrison.comes(lord, kind, now, then) for kind in (False, True)]
        else:
            comes = 1 - 0.5 ** (max(0, then - now) / WATCHED)
            more = [
                (has - had) * comes if has > had else garrison.comes(lord, ranged, now, then)
                for ranged, has, had in zip((False, True), here, looks[0][1:], strict=True)
            ]
        return more[0], 1 + more[1] / max(1, shoot)

    @staticmethod
    def hiding(s, enemy, more=0):
        """How many assassins of his wait beside his lord unseen: observation-only (`max(0, his.home - shown)`),
        and 0 once a living soldier of hers is within `SEES` tiles of his lord (F14). `more` is accepted for
        backward compatibility and ignored so projected own recruits are never added to hidden enemy assassins."""
        lord, his = s["lord_tiles"][enemy], (s.get("his_assassins") or {}).get(enemy)
        if his is None:
            return 0
        dying = set(s.get("dying") or ())
        positions = s.get("positions") or {}
        if any(apart(tile, lord) <= SEES for nr, tile in positions.items() if nr not in dying):
            return 0
        shown = sum(
            (s.get(where) or {}).get(enemy, {}).get(ASSASSIN, 0)
            for where in ("defence_kinds", "field_kinds")
        )
        return max(0, his.home - shown)

    def expect(self, castle, men, worth, planned=False):
        """(the gold it brings, how likely his lord falls, how many men it costs, the ticks it takes) when these men go in, or go on
        with a storm, or when they are not even at his castle yet (`planned`): the mean of good luck and bad. `men`: as for
        Storm.played."""
        found, ends, health = [], [], max(1.0, sum(his for _, his in men))
        for fear, share in zip(self.planned if planned else self.luck, HIDDEN, strict=True):
            left, ticks, lost = castle.played(men, fear, share)
            ends.append((health - lost) / health if left <= 0 else -left / castle.goal)
            found.append((lost, ticks))
        chance = likely(ends)
        lost, ticks = (sum(part) / len(found) for part in zip(*found, strict=True))
        return chance * worth - GOLD * lost, chance, lost / FULL, ticks

    def needs(self, castle, enemy):
        """How many men she plans with for his lord at this castle, from good luck to bad (`planned`), as far as any number she asks
        about is enough. From one look to the next it is much the same: she begins with what it was (Storm.needed)."""
        found = []
        for case, (fear, share) in enumerate(zip(self.planned, HIDDEN, strict=True)):
            least, guess = found[-1] if found else 1, self.took.get((enemy, case), 0)
            men = castle.needed(fear, share=share, least=least, guess=guess)
            self.took[enemy, case] = men or storm.MOST
            if men is None:
                break
            found.append(men)
        return found

    def storms(self, s, enemy, start, have, helpers=0):
        """[Aim] at his lord, each with another number of men from `start`: those she has, and as many as he takes with good luck and
        with bad. `helpers`: so many more will be there, of hers or of her allies; what these are worth is what they add. Where slaves
        have to open his castle first, what these cost counts, and the helpers get at him only behind them, too - unless
        some are at it already (`s["opens"]`: the enemies whose castles slaves of hers or of her allies are opening).
        `s["anew"]`: the means of the places that raise the fallen again, for men in the field who wait for nobody (over)."""
        lord = (s.get("enemy_lords") or {}).get(enemy)
        way = None if lord in s.get("unreachable", ()) else self.way(s, enemy, start)
        if way is None:
            return []
        opening = None if enemy in s.get("opens", ()) else way.opening
        slaves = opening.slaves if opening else 0
        pace = self.pace(s, start)
        means = s.get("anew") or [one for one in (s.get("means"),) if one]
        walk = reaches(way, pace)
        worth = prize(s, enemy, self.stopped(s, enemy))
        there = self.castle(s, enemy, way.entry, s["tick"] + walk, pace=pace)
        # as many as it takes with good luck and with bad, and what lies between the men she has and none at all
        needs = self.needs(there, enemy)
        wanted = {n - helpers for n in [*needs, *(needs[-1] + n for n in MORE)]} if needs else set()
        # a part of those she has who are fewer than it takes with good luck would fall for nothing
        fewest = min(wanted, default=math.inf)
        some = {n for n in parts(have) if n >= fewest or n == have}
        castles, found, tried = {s["tick"] + walk: there}, [], []
        for men in sorted({n for n in wanted if n > 0} | some):
            waits = wait(s, men - have, slaves - len(s.get("spades", ())))
            if waits == math.inf:
                break
            then = s["tick"] + walk + waits
            if then not in castles:
                castles[then] = self.castle(s, enemy, way.entry, then, pace=pace)
            castle = castles[then]
            troop = castle.fresh(men + helpers)
            gold, chance, lost, ticks = self.expect(castle, troop, worth, planned=True)
            if opening:
                gold, chance, lost = (self.opens(enemy) * part for part in (gold, chance, lost))
            work = walk + ticks
            costs = missed(s, enemy, men + helpers, chance, lost)
            tried.append((men + helpers, work, chance, costs))
            rate = 1 / over(means, waits, work, chance, costs) if means else 0.0
            if helpers and not opening:
                troop = castle.fresh(helpers)
                brings, likely, falls, ticks = self.expect(castle, troop, worth, planned=True)
                gold, lost = gold - brings, max(0.0, lost - falls)
                if means:
                    falls = missed(s, enemy, helpers, likely, falls)
                    rate -= 1 / over(means, 0, walk + ticks, likely, falls)
            # where nobody is raised anew it is only whether these men bring more than they cost
            if means:
                gold = worth * max(0.0, rate) * (waits + work)
            if opening:
                gold -= opening.lost * (raid.SLAVE_COSTS + raid.LIFE)
            found.append(Aim(enemy, "lord", men, gold, work, chance, lost, waits, slaves))
        if tried and tuple(start) == tuple(s["home"]):
            self.tried[enemy] = tried
        return found

    def falls_to(self, s, enemy, start, men):
        """(how likely his lord falls to so many of them who are on their way to him already, in how many ticks from `start`). Not at all
        where slaves have to open his castle first and none are at it."""
        way = self.way(s, enemy, start)
        if way is None or (way.opening and enemy not in s.get("opens", ())):
            return 0.0, 0.0
        pace = self.pace(s, start)
        walk = reaches(way, pace)
        castle = self.castle(s, enemy, way.entry, s["tick"] + walk, pace=pace)
        _, falls, _, ticks = self.expect(castle, castle.fresh(men), 0.0, planned=True)
        return falls, walk + ticks

    # --- his houses ---

    def raids(self, s, enemy, start, counts, have, helpers=0, *, _offer_prune=None):
        """[Aim] at his houses with these numbers of men, as far as one can tell from afar: each house from its best side, and on the
        way in and out the fire he has there. `helpers`: so many are there already and go on with it. What falls to them until
        the others can join them is gone then, and what they would do in the same time without these is not theirs."""
        if self.bare.get(enemy, 0) > s["tick"]:
            return []
        if _offer_prune is not None and _offer_prune[0] <= 0.0:
            return []
        scene, houses, gone = s["scene"](), s.get("houses") or {}, self.stopped(s, enemy)
        offers, part = {}, felt(s, enemy)
        marches = []
        compare = any(
            shot.target in houses and houses[shot.target].owner == enemy
            for shot in s.get("siege", ())
        )
        use_prefix = waves is _DEFAULT_WAVES and course is _DEFAULT_COURSE
        eligible = []
        for nr, house in houses.items():
            if house.owner != enemy or house.kind == raid.CAMP or house.burns:
                continue
            tiles = sorted(scene.sides(house))[:MEN]
            if compare:
                # When comparing with artillery, include the climb to the actual buildings.
                route = (
                    scene.march(start, [tile for _, tile in tiles], s["keeps"][enemy])
                    if tiles
                    else None
                )
                if not route:
                    continue
                marches.append(len(route) - 1)
            eligible.append((nr, house, tiles))
        band_ctx = None
        if (
            use_prefix
            and eligible
            and getattr(scene, "_can_use_native_bands", None) is not None
            and scene._can_use_native_bands()
            and all(isinstance(nr, int) and -(2**62) < nr < 2**62 for nr, _, _ in eligible)
        ):
            unique_tiles = list(
                dict.fromkeys(tile for _, _, tiles in eligible for _, tile in tiles)
            )
            band_ctx = scene._compute_tile_bands_native(unique_tiles)
        if band_ctx is not None:
            tile_to_idx = band_ctx[4]
            for nr, house, tiles in eligible:
                sides = [([0] * SEEN_FOR, 0) for _ in tiles]
                t_idxs = tuple(tile_to_idx[tile] for _, tile in tiles)
                blows = assassin.blows_for(house)
                one = wave.Offer(
                    house.felt(part).razed,
                    blows,
                    sides,
                    same=part * house.same,
                    _band_ctx=band_ctx,
                    _side_tile_idxs=t_idxs,
                )
                offers[nr] = one.after(part * gone)
        else:
            for nr, house, tiles in eligible:
                marks = [scene.marks(tile) for _, tile in tiles]
                sides = [([at] * SEEN_FOR, at) for at in marks]
                blows = assassin.blows_for(house)
                one = wave.Offer(house.felt(part).razed, blows, sides, same=part * house.same)
                offers[nr] = one.after(part * gone)
        walk, found = apart(start, s["keeps"][enemy]) * self.pace(s, start) * assassin.WINDING, []
        if marches:
            walk = min(marches) * self.pace(s, start)
        max_gross = None
        prune_within = 0.0
        if _offer_prune is not None and offers:
            to_have, prune_within = _offer_prune
            max_raid_gold = sum(max(0.0, o.worth - o.same) for o in offers.values()) + max(
                (max(0.0, o.same) for o in offers.values()), default=0.0
            )
            max_gross = max_raid_gold * to_have
            if max_gross <= 0.0:
                return []
        use_rent_bound = prune_within > 0.0 and walk >= 0.0 and rent is _DEFAULT_RENT
        feasible_counts = []
        for men in counts:
            waits = wait(s, men - have)
            if waits < math.inf and men > 0:
                if max_gross is not None:
                    min_cost = holds_up(s, max(0, men - have))
                    if use_rent_bound:
                        min_cost += rent(men, walk, 0, prune_within)
                    if min_cost >= max_gross:
                        continue
                feasible_counts.append((men, waits))
        if not feasible_counts:
            return []
        alone = course(offers, helpers, scene.fire)
        entries = []
        prefix_groups = {}  # id(left) -> (left_dict, max_men, count_entries)
        for men, waits in feasible_counts:
            # who comes while a wave is under way goes in with the next one
            there = next((one for one in alone if one.ticks >= walk + waits), alone[-1])
            begins = max(walk + waits, there.ticks)
            alive = men + there.men
            entries.append((men, waits, there, begins, alive))
            if alive >= 1 and alive == int(alive):
                gid = id(there.left)
                grp = prefix_groups.get(gid)
                m_int = int(alive)
                if grp is None:
                    prefix_groups[gid] = [there.left, m_int, 1]
                else:
                    if m_int > grp[1]:
                        grp[1] = m_int
                    grp[2] += 1
        prefix_lookups = {}
        if use_prefix:
            for gid, (left_dict, max_m, n_entries) in prefix_groups.items():
                if n_entries > 1 and left_dict:
                    prefix_lookups[gid] = wave.plan_prefix(
                        left_dict, max_m, float(FULL), scene.fire, assassin.steps, GOLD, LEAST
                    )
        for men, waits, there, begins, alive in entries:
            if use_prefix:
                lookup = prefix_lookups.get(id(there.left)) if alive == int(alive) else None
                first_wave = lookup(int(alive)) if lookup is not None else None
                gold, ticks, lost = waves(
                    there.left, alive, scene.fire, begins, first_wave=first_wave
                )
            else:
                gold, ticks, lost = waves(there.left, alive, scene.fire, begins)
            without = by(alone, begins + ticks)
            gold, lost = gold - without[0] + there.gold, lost - without[1] + there.lost
            if gold > 0:
                work = begins - waits + ticks
                found.append(Aim(enemy, "houses", men, gold, work, 0.0, max(0.0, lost), waits))
        return found

    # --- which of all that ---

    def _memo_snapshot_key(self, s):
        """Compact per-observation snapshot key ensuring zero stale reuse across ticks or state changes."""
        scene_fn = s.get("scene")
        scene = scene_fn() if callable(scene_fn) else None
        road = getattr(scene, "map", None)
        road_sig = (
            (getattr(road, "_uid", id(road)), getattr(road, "_rev", 0))
            if road is not None
            else None
        )
        aim_obj = getattr(scene, "aim", None)
        aim_rev = getattr(aim_obj, "_rev", None) if aim_obj is not None else None
        epoch = (
            id(scene),
            road_sig,
            aim_rev,
            int(s.get("tick", 0)),
            len(self.learnt),
            tuple(sorted(self.wounds.items())),
            tuple(sorted(self.meetings.items())),
            tuple(sorted(self.bare.items())),
            tuple(sorted(self.lanes.items())),
        )
        if self._memo_epoch != epoch:
            self._memo_epoch = epoch
            self._offers_cache.clear()
            self._choose_cache.clear()

        def _freeze(val):
            if val is None or isinstance(val, (int, float, str, bool)):
                return val
            if isinstance(val, tuple):
                return tuple(_freeze(x) for x in val)
            if isinstance(val, list):
                return tuple(_freeze(x) for x in val)
            if isinstance(val, (set, frozenset)):
                return tuple(sorted((_freeze(x) for x in val), key=repr))
            if isinstance(val, dict):
                return tuple(sorted((k, _freeze(v)) for k, v in val.items()))
            return id(val)

        houses = s.get("houses") or {}
        house_cls = raid.House
        if houses:
            h_items = []
            for nr, h in houses.items():
                if type(h) is house_cls:
                    h_items.append(
                        (
                            nr,
                            h.owner,
                            h.kind,
                            h.corner,
                            h.side,
                            bool(h.burns),
                            h.worth,
                            h.same,
                            h.razed,
                            h.health,
                        )
                    )
                else:
                    corner = getattr(h, "corner", None)
                    if corner is not None:
                        corner = tuple(corner)
                    elif hasattr(h, "x") and hasattr(h, "y"):
                        corner = (getattr(h, "x", None), getattr(h, "y", None))
                    h_items.append(
                        (
                            nr,
                            getattr(h, "owner", None),
                            getattr(h, "kind", None),
                            corner,
                            getattr(h, "side", None),
                            bool(getattr(h, "burns", False)),
                            getattr(h, "worth", 0),
                            getattr(h, "same", 0),
                            getattr(h, "razed", 0),
                            getattr(h, "health", 0),
                        )
                    )
            h_items.sort()
            houses_sig = tuple(h_items)
        else:
            houses_sig = ()
        hostile = s.get("hostile") or {}
        hkinds = s.get("hostile_kinds") or {}
        if hostile:
            hk_get = hkinds.get
            hostile_sig = tuple(
                sorted(
                    (nr, pos if type(pos) is tuple else tuple(pos), hk_get(nr))
                    for nr, pos in hostile.items()
                )
            )
        else:
            hostile_sig = ()
        positions = s.get("positions") or {}
        dying = s.get("dying")
        dying_set = set(dying) if dying else ()
        lord_tiles = s.get("lord_tiles") or {}
        enemies_val = s.get("enemies") or ()
        if lord_tiles and enemies_val and positions:
            living_pos = (
                [tile for nr, tile in positions.items() if nr not in dying_set]
                if dying_set
                else list(positions.values())
            )
            seen_list = []
            for e in enemies_val:
                lt = lord_tiles.get(e)
                if lt is not None:
                    lx, ly = lt
                    seen_e = False
                    for tx, ty in living_pos:
                        if -SEES <= tx - lx <= SEES and -SEES <= ty - ly <= SEES:
                            seen_e = True
                            break
                    seen_list.append((e, seen_e))
            seen_list.sort()
            seen_lord_sig = tuple(seen_list)
        elif lord_tiles and enemies_val:
            seen_lord_sig = tuple(sorted((e, False) for e in enemies_val if e in lord_tiles))
        else:
            seen_lord_sig = ()
        return (
            epoch,
            tuple(sorted(s.get("enemies") or ())),
            tuple(sorted((k, tuple(v)) for k, v in (s.get("keeps") or {}).items())),
            tuple(sorted((k, tuple(v)) for k, v in lord_tiles.items())),
            _freeze(s.get("enemy_lords")),
            _freeze(s.get("unreachable")),
            _freeze(s.get("opens")),
            len(s.get("spades") or ()),
            _freeze(s.get("means")),
            _freeze(s.get("anew")),
            s.get("march"),
            bool(s.get("fills")),
            s.get("stake"),
            _freeze(s.get("wounds")),
            _freeze(s.get("lords_full")),
            _freeze(s.get("his_assassins")),
            _freeze(s.get("defence_kinds")),
            _freeze(s.get("field_kinds")),
            _freeze(s.get("ffa_weights")),
            _freeze(s.get("siege")),
            _freeze(s.get("rulers")),
            s.get("fairness_profile"),
            bool(s.get("strict_fairness")),
            houses_sig,
            hostile_sig,
            seen_lord_sig,
        )

    def _call_offers(self, s, enemy, start, have, others, *, read_only=False, _snap_key=None):
        """Call `self.offers(...)`, passing `read_only=True` only when requested and supported."""
        fn = self.offers
        if getattr(fn, "__func__", None) is Aims.offers:
            return fn(s, enemy, start, have, others, read_only=read_only, _snap_key=_snap_key)
        if not read_only:
            return fn(s, enemy, start, have, others)
        try:
            params = inspect.signature(fn).parameters
            accepts_ro = "read_only" in params or any(
                p.kind == inspect.Parameter.VAR_KEYWORD for p in params.values()
            )
        except (TypeError, ValueError):
            accepts_ro = False
        if accepts_ro:
            return fn(s, enemy, start, have, others, read_only=True)
        return fn(s, enemy, start, have, others)

    def offers(self, s, enemy, start, have, others=NOBODY, *, read_only=False, _snap_key=None):
        """Everything there is to have at one enemy (Aim), for so many men who stand at `start`. `others`: who is out against him
        already. With his lord his houses are gone, too: they count as far as the others do not bring him down first.
        Memoized per observation snapshot so repeated queries in the same tick/look reuse computed results."""
        snap_key = self._memo_snapshot_key(s) if _snap_key is None else _snap_key
        cache_key = (snap_key, enemy, tuple(start), int(have), others)
        cached = self._offers_cache.get(cache_key)
        if cached is not None:
            res_tuple, uw_entry, tried_snap, committed = cached
            if read_only:
                return list(res_tuple)
            if committed:
                if uw_entry is not None:
                    self.under_way.append(uw_entry)
                if tried_snap is not None and tuple(start) == tuple(s["home"]):
                    self.tried[enemy] = list(tried_snap)
                return list(res_tuple)

        saved_state = None
        if read_only:
            saved_state = (
                list(self.under_way),
                {k: list(v) for k, v in self.tried.items()},
                dict(self.took),
                {k: list(v) for k, v in self.looks.items()},
                {k: set(v) for k, v in self.trains.items()},
                dict(self.ways),
                dict(self.over),
                dict(self._ways_rev),
            )

        try:
            uw_before = len(self.under_way)
            helpers, still, within = others.men, 1 - others.gone, back(s)
            storms = self.storms(s, enemy, start, have, helpers)
            # where nobody gets at his lord: from as many as find work at his houses down to a few
            houses = sum(house.owner == enemy for house in (s.get("houses") or {}).values())
            counts = {aim.men for aim in storms} or parts(MEN * houses)
            falls, ticks = self.falls_to(s, enemy, start, helpers) if helpers else (0.0, 0.0)
            stands = 1 - falls
            if getattr(self.raids, "__func__", None) is Aims.raids:
                raids = self.raids(
                    s,
                    enemy,
                    start,
                    sorted(counts | parts(have)),
                    have,
                    helpers,
                    _offer_prune=(still * stands, within),
                )
            else:
                raids = self.raids(s, enemy, start, sorted(counts | parts(have)), have, helpers)
            uw_entry = None
            if falls or others.gone:
                chance, work = 1 - still * stands, max(ticks, STORM)
                uw_entry = Aim(enemy, "lord", helpers, 0.0, work, chance)
                if not read_only:
                    self.under_way.append(uw_entry)
            found = []
            for aim in storms + raids:
                to_have = still * (stands if aim.what == "houses" else 1.0)
                missing = max(0, aim.men - have) + max(0, aim.slaves - len(s.get("spades", ())))
                costs = holds_up(s, missing)
                # the time of a storm is in it already (over)
                if aim.what == "houses" or not (s.get("means") or s.get("anew")):
                    costs += rent(aim.men, aim.work, aim.slaves, within)
                gold = aim.gold * to_have - costs
                found.append(aim._replace(gold=gold, lost=aim.lost * to_have))
            # Engineers are paid in the offer, never counted as available assassins.
            for shot in s.get("siege", ()):
                house = (s.get("houses") or {}).get(shot.target)
                if (
                    not house
                    or house.owner != enemy
                    or house.burns
                    or house.kind not in raid.TRAINS
                ):
                    continue
                middle = tuple(x + house.side // 2 for x in house.corner)
                if emplacement.covers(*middle, shot.reach, shot.place):
                    gold = house.razed * still * stands - shot.cost
                    found.append(Aim(enemy, "siege", 0, gold, shot.work, siege=shot))
            result = [aim for aim in found if aim.gold > 0]
            tried_snap = (
                tuple(self.tried[enemy])
                if (enemy in self.tried and tuple(start) == tuple(s["home"]))
                else None
            )
            if not read_only and len(self.under_way) > uw_before and uw_entry is None:
                uw_entry = self.under_way[-1]
        finally:
            if read_only and saved_state is not None:
                (
                    self.under_way,
                    self.tried,
                    self.took,
                    self.looks,
                    self.trains,
                    self.ways,
                    self.over,
                    self._ways_rev,
                ) = saved_state
        self._offers_cache[cache_key] = (tuple(result), uw_entry, tried_snap, not read_only)
        return result

    def choose(self, s, have, out=None, *, read_only=False, _snap_key=None):
        """The Plan for her men at home: which aim, or which two at once, bring most for a tick. `out`: {enemy: Others}, who is
        out against him already. Those who are there now may set off for one of them, while the others wait for more; and who
        waits for more men for a storm may go at his houses until then (meanwhile).
        Memoized per observation snapshot with optional `read_only=True` query mode."""
        out, spades = (
            out or {},
            len(s.get("spades", ())),
        )  # her slaves at home whom no raid waits for
        snap_key = self._memo_snapshot_key(s) if _snap_key is None else _snap_key
        out_key = tuple(sorted((k, v) for k, v in out.items()))
        cache_key = (snap_key, tuple(s["home"]), int(have), out_key)
        cached = self._choose_cache.get(cache_key)
        if cached is not None:
            plan_val, offered_t, looked_at_t, under_way_t, tried_t, committed = cached
            if read_only:
                return plan_val
            if committed:
                self.offered = list(offered_t)
                self.looked_at = list(looked_at_t)
                self.under_way = list(under_way_t)
                for enemy_k, t_list in tried_t:
                    self.tried[enemy_k] = list(t_list)
                return plan_val

        saved_state = None
        if read_only:
            saved_state = (
                list(self.offered),
                list(self.looked_at),
                list(self.under_way),
                {k: list(v) for k, v in self.tried.items()},
                dict(self.took),
                {k: list(v) for k, v in self.looks.items()},
                {k: set(v) for k, v in self.trains.items()},
                dict(self.ways),
                dict(self.over),
                dict(self._ways_rev),
            )

        try:
            self.under_way = []
            found = {
                enemy: self._call_offers(
                    s,
                    enemy,
                    s["home"],
                    have,
                    out.get(enemy, NOBODY),
                    read_only=read_only,
                    _snap_key=snap_key,
                )
                for enemy in s["enemies"]
                if enemy in s["keeps"]
            }
            kinds = {}
            for aim in (aim for aims in found.values() for aim in aims):
                if aim.rate > getattr(kinds.get((aim.enemy, aim.what)), "rate", 0.0):
                    kinds[aim.enemy, aim.what] = aim
            self.offered = [aim for aims in found.values() for aim in aims]
            self.looked_at = sorted(kinds.values(), key=lambda aim: -aim.rate)
            ffa_weights = s.get("ffa_weights") or {}
            best, now_best = (0.0, None, None), 0.0
            for enemy, aims in found.items():
                w_one = float(ffa_weights.get(enemy, 1.0))
                for one in aims:
                    second, rate, w_second = None, 0.0, 0.0
                    for other in (
                        aim for place, those in found.items() if place != enemy for aim in those
                    ):
                        if one.siege or other.siege:
                            # The same engineers and gold cannot be promised twice. Keep each quoted duration.
                            continue
                        slaves = one.slaves + other.slaves - spades
                        waits = wait(s, one.men + other.men - have, slaves)
                        later = other._replace(waits=waits)
                        w_other = float(ffa_weights.get(other.enemy, 1.0))
                        if waits < math.inf and later.rate * w_other > rate * w_second:
                            second, rate, w_second = later, later.rate, w_other
                    score = one.rate * w_one + rate * w_second
                    if score > best[0]:
                        best = score, one, second
                    if one.men <= have and one.slaves <= spades:
                        both = second and one.men + second.men <= have
                        both = both and one.slaves + second.slaves <= spades
                        now_best = max(now_best, one.rate + (rate if both else 0.0))
            _, first, second = best
            total = (first.rate if first else 0.0) + (second.rate if second else 0.0)
            if first is None:
                plan_val = Plan()
            else:
                now, more = first, second
                if first.men > have or first.slaves > spades:
                    # the gold and the peasants for them are no men yet: whoever is missing is raised first
                    now, more, gain = self.meanwhile(s, first, found[first.enemy], have)
                    total += gain
                men = more.men + (now.men if now else 0) if more else 0
                slaves = more.slaves + (now.slaves if now else 0) if more else 0
                men, slaves = men if men > have else 0, slaves if slaves > spades else 0
                plan_val = Plan(now, more, men, max(0.0, total - now_best), slaves, total)

            offered_t = tuple(self.offered)
            looked_at_t = tuple(self.looked_at)
            under_way_t = tuple(self.under_way)
            tried_t = tuple((k, tuple(v)) for k, v in sorted(self.tried.items()))
        finally:
            if read_only and saved_state is not None:
                (
                    self.offered,
                    self.looked_at,
                    self.under_way,
                    self.tried,
                    self.took,
                    self.looks,
                    self.trains,
                    self.ways,
                    self.over,
                    self._ways_rev,
                ) = saved_state
        self._choose_cache[cache_key] = (
            plan_val,
            offered_t,
            looked_at_t,
            under_way_t,
            tried_t,
            not read_only,
        )
        return plan_val

    @staticmethod
    def meanwhile(s, later, offers, have):
        """(what those at home go at until the others are there who are missing for `later`, that aim for those who come after
        them, how much more gold for a tick that is than to wait). At his lord: they go at his houses, stay at his castle, and
        for whoever falls there one more has to be raised. His houses fall with him anyway: as likely as he falls they count
        only for the time he is without them before - within PAYS_BACK a house brings its owner what it is worth."""
        best = None, later, 0.0
        for raids in offers if later.what == "lord" else ():
            if raids.what != "houses" or raids.men > have:
                continue
            follow, slaves = (
                later.men - raids.men + raids.lost,
                later.slaves - len(s.get("spades", ())),
            )
            waits = max(raids.work, wait(s, follow - (have - raids.men), slaves))
            ends = waits + later.work
            costs = raids.lost * assassin.COSTS
            # those who wait at home do nothing either: the rent of these men is no loss
            his = raids.gold + costs + rent(raids.men, raids.work, within=back(s))
            early = min(1.0, (ends - raids.work) / PAYS_BACK)
            gold = later.gold + his * (1 - later.chance * (1 - early)) - costs
            if gold / ends - later.rate > best[2]:
                then = later._replace(men=max(0, round(follow)), waits=waits)
                best = raids, then, gold / ends - later.rate
        return best

    # --- what she learns ---

    def learn(self, castle, men, worth_left, lost):
        """A storm is over: so many times the losses she reckoned it cost, as one more case for the next ones. `men`: as they began
        (Storm.played); `worth_left`: the health his lord had left, 0 when he fell; `lost`: the health it cost them. When he
        fell that is where the reckoning costs as much; when he did not, where it leaves him as much. None when it went as no
        luck between LEARNS would have it: then something else than luck was at work, and that teaches nothing about it."""
        ends = []
        for upper in (False, True):  # several of them come to the same: the middle of these
            low, high = LEARNS
            for _ in range(10):
                fear = (low + high) / 2
                left, _, costs = castle.played(men, fear)
                told, was = (left, worth_left) if worth_left > 0 else (costs, lost)
                harder = told > was if upper else told >= was
                if worth_left <= 0 and left > 0:
                    harder = True  # with so much fear he would not have fallen
                low, high = (low, fear) if harder else (fear, high)
            ends.append((low + high) / 2)
        # an end that lies at the edge of LEARNS says no more than "at most" or "at least"
        least, most = LEARNS[0] * 1.02, LEARNS[1] / 1.02
        found = [end for end in ends if least < end < most]
        if not found:
            return None
        luck = round(sum(found) / len(found), 2)
        if not self.frozen:
            self.learnt.append(luck)
        return luck

    def ended(self, castle, troop, lost):
        """How a storm would have ended that she breaks off: (the health his lord would have left, the health it would have cost them),
        played on from how it stands with the luck in the middle. She breaks off the ones that go badly. As long as she
        learnt nothing from these, what she had learnt was luckier than it is: her losses were 1.26 times those reckoned in
        the middle of what she kept, and 1.40 times when she left none (the thirteenth checker, 27.12.2026)."""
        left, _, costs = castle.played(troop, self.luck[2], HIDDEN[2])
        return max(0.0, left), lost + costs


SPEARMAN = 24  # source: ai/brain/situation.py, the unit table - who most of a computer player's fighters are
# So many men more than it takes with the worst luck does she try, too: the losses go on falling a little with every man. source:
# own choice SAI 27.12.2026 - it changes how many the reckoning asks about, not what it finds
MORE = (2, 4, 8)
# The least and the most one storm can tell. source: own choice SAI. Until 28.12.2026 the least was 0.3: storms of men who had all come
# from one tile cost 0.26 to 0.6 times what she reckons (k227_glueck_gesammelt.py in belege/2026-12-27_klettern/skripte, played anew),
# and so the best of them taught her nothing
LEARNS = (0.1, 4.0)


def parts(have):
    """All of these men and smaller parts of them, each about two thirds of the one before."""
    found = set()
    while have > 0:
        found.add(have)
        have = have * 2 // 3
    return found


class After(typing.NamedTuple):
    """How things stand after a wave: the ticks until then, the gold it has brought and the men it has cost so far, the houses that are
    left ({number: wave.Offer}) and how many men are."""

    ticks: float
    gold: float
    lost: float
    left: dict
    men: float


def course(offers, men, hits, *, first_wave=None):
    """[After] of one wave after the other at these houses, before the first of them and after each, as long as one brings anything."""
    found = [After(0.0, 0.0, 0.0, dict(offers), float(men))]
    step_idx = 0
    while found[-1].left and found[-1].men >= 1:
        ticks, gold, lost, left, alive = found[-1]
        if step_idx == 0 and first_wave is not None:
            count, gain, costs, takes = first_wave
        else:
            count, gain, costs, takes = wave.plan(
                left, int(alive), alive * FULL, hits, assassin.steps, GOLD, LEAST
            )
        step_idx += 1
        if not count:
            break
        gone, fell = max(left[nr].same for nr in count), costs / FULL
        left = {nr: offer.after(gone) for nr, offer in left.items() if nr not in count}
        found.append(After(ticks + takes, gold + gain, lost + fell, left, alive - fell))
    return found


def by(states, ticks):
    """(the gold, how many men it has cost) of a course by so many ticks: of the wave that is under way then as much as is over."""
    last = states[0]
    for one in states:
        if one.ticks > ticks:
            share = (ticks - last.ticks) / (one.ticks - last.ticks)
            return last.gold + share * (one.gold - last.gold), last.lost + share * (
                one.lost - last.lost
            )
        last = one
    return last.gold, last.lost


def waves(offers, men, hits, before, *, first_wave=None):
    """(gold, ticks, how many men it costs) of one wave after the other at these houses, as many of them as bring most for the time,
    the `before` ticks until the first one counted in."""
    best = (0.0, 0.0, 0.0)
    for ticks, gold, lost, _, _ in course(offers, men, hits, first_wave=first_wave)[1:]:
        if best[0] <= 0 or gold * (before + best[1]) >= best[0] * (before + ticks):
            best = gold, ticks, lost
    return best


_DEFAULT_COURSE = course
_DEFAULT_WAVES = waves
_DEFAULT_RENT = rent
