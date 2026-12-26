"""SamurAI's army: whom to recruit, and what her fighters do.

Nothing here happens without a purpose (Daniel 12.11.2026: "Ohne Auftrag ist für mich das Schlimmste - es sollte immer
eine Begründung geben, selbst 'warten um für Push zu sammeln'"; 24.12.2026: "die einheiten haben ja eine intention
sonst dürfen sie nicht gebaut werden ... Genauso auch alle bfehle und alle ausgaben"). And nothing rests on a guess
(Daniel 25.12.2026: "eigentlich sollte es nicht wirklich nur 'annahmen' geben ... das auge ist komplett nur muss es
halt schlau in ein gehirn und in die hand gebracht werden z.B. das gezielite verstecken als pathing um nicht
beschossen zu werden"): every number below is counted from the picture of situation.read - who stands where.

WHOM SHE RECRUITS (needs), the most urgent first:
  keep_guard  archers at her keep
  defence     swordsmen against the army of an enemy that COMES AT HER: his fighters who have left his castle and to
              whom her keep is the nearest of all keeps (situation.py) - as many as win against them beside her
              shooters, by the reckoning of a fight; of several armies the one that takes most of hers. Only her
              men at her keep count for it. An army that stands at its castle, has just set off or goes at another
              castle she does not answer with men who stand idle: when both of her places answered the Snake's
              whole army head for head, their start gold was gone by tick 3000 (team probe 15, 25.12.2026), and
              when every host that walked out made the other place recruit, 79 of 91 swordsmen were recruited
              so (team probe 27). An army that comes gives her the time: recruits show after 32 to 64 ticks
              The slaves of an enemy at her buildings are answered too, a melee unit for each: both of her places
              lost apple farms to the other's torches all through team probe 18, and nobody went for the slaves
  raid        slaves, while a building of an enemy's economy stands unguarded: five gold each, and six of them set
              four buildings on fire (team probe 15)
  host        melee units against one enemy, as many as win against who stands AT HIS CASTLE now and never fewer
              than she goes
              against a lord with - once the time has come (so long before the tick from which she may attack a
              lord as her peasants take to arrive), and only when her gold pays all the missing ones at once: a
              host that is complete sets off, one that is not stands idle. When he answers - more at his castle
              than she raised her host to - she does not raise on and only fills her host up to that size again
              (her starter, run.py: hold): two players of
              her kind raised each other man by man to 90 swordsmen who stood at home, and all their gold with
              them (team probe 17, 25.12.2026). The gold her next host costs she sets aside (chest)
A need that is open takes the peasants at her fire before a workplace does (her starter, run.py): in team probe 14
her workplaces took every peasant, and Daniel's ally stood without one swordsman until tick 7028 with 2764 gold.

HER STANCE (ai/samurai/ai.json, "stance"; Daniel 25.12.2026: "[his words, kept local]"):
  defend   she defends and raids. She raises no host and goes against no lord; the gold her defence would cost
           against the stronger of the armies she has seen of an enemy she keeps (watch_chest) - she recruits when
           one comes, not before
  conquer  as described here: a host against one enemy, and his lord

WHAT HER FIGHTERS DO (Council.decide) - several things at once, each with as many units as it takes (Daniel 19.10.2026:
"nur zum Verteidigen ist das Overkill ... danach besser verteilen um auch zu raiden"; 25.12.2026: "ohne unnötige
einheiten vom angriff anzuziehen"):
  defend   enemy fighters at her keep: everybody at home goes at them; only when those are fewer than the enemies
           are the nearest of her host called back - and of a host only the men who have not yet come half its
           way: the others would come too late and go on. Against slaves alone a man for each, and her host
           sets off all the same
  sortie   enemy fighters at her buildings away from her keep, or shooters who reach her keep from beyond her
           radius, while nobody stands at her keep: as many of her men as win against everybody there, and her
           shooters to where they reach them (_sortie). Never to meet an army that is on its way to her keep
  help     enemy fighters at an ally's keep: as many of her melee units as he is short of - by the reckoning of a
           fight beside his own fighters there. An ally who holds his own gets nobody. They come from the men at home; from a host on its way
           only what it has beyond what it takes to strike
  march    late enough, at least as many melee units free as she goes against a lord with, and the reckoning of
           the fight (battle.py) says they win against what stands AT HIS CASTLE (so she strikes while his army
           is away): to a tile before his keep that his shooters do not reach, then all together
  clash    enemy fighters near the host on its way: the whole host at one of them
  assault  arrived there: at his lord
  raid     her slaves light buildings of an enemy's economy that no fighter of his stands at and no shooter of
           his reaches - also not on the slave's way there -, each slave a building of his own, the nearest to
           her keep first, and none that another place of hers goes at; once her host stands before his castle,
           all of them his granary
  guard    everybody else, at home
On its way a host looks again: when the reckoning says it does not win at his castle now, and the host has not yet
begun its assault, it turns back - on its way and at the tile where it gathers. Only the assault is not broken off.
Without the list of units there are no kinds to reckon with: then heads are counted. In the game month in which a
host turned back, only a bigger one sets off against that enemy; and against a lord her men stood before and
could not get at, none while he stands at that tile.
A match she comes into with fighters already in the field (a load, a restart of her program): the ones who stand
nearer to an enemy keep than to hers are her host against that enemy, as they were.

An order is given once. A walking unit that gets its order again starts anew and never arrives (altbestand 3, L152), so
the council remembers each unit's last order and names a unit only when its order changes. An order that could not be
handed to the game is taken back with forget(), and the next picture brings it again.

A unit that fought on its way does not walk on by itself (measured 24.12.2026, team probe 4), so a unit that stands
with nothing to do, short of what it was sent for, gets its order again - once for the tile it stands at. A unit that
is to guard at home is in its place anywhere around her keep: on place 2 the game moved her gathered men off their
tile again and again, and she sent each of them back up to eight times (the second checker's P6, team probe 13).

An enemy her men were sent at and did not get to - an archer on a wall, a unit behind water - goes out of her
reckoning while he stands there: her men take the next one.

A host that walks to one tile walks in single file, and where two such hosts met, one man fought one man (team probe
9). So on its way the host goes together for the enemy fighter nearest to its middle - the catalog's
mil.stack_vs_arrows_spread_vs_fire.

She plays in a team (Daniel 24.12.2026): fighters of an ally at an enemy's keep make that enemy her target, and they
count for being strong enough.

Rule "defend" is the catalog's mil.lord_first (Daniel 24.11.2026: "die nummer 1 prio immer noc hder lord"): whatever
a threat at her keep takes comes first, also out of a host on its way.

A council belongs to one match as it stands. After a load or in a new match a new one is needed.

"altbestand" in the comments is DD-Berichte/SAI/belege/2026-12-24_team-partie/altbestand_fuer_team-partie.md.
"""

import functools
import importlib.util
import math
import os
import statistics


def _beside(name):
    """A module that lies beside this file, loaded by its path as her starter loads this one."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), name + ".py")
    spec = importlib.util.spec_from_file_location("samurai_" + name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


battle = _beside("battle")
watch = _beside("watch")
FIGHT = battle.numbers()  # the game's own table of health and melee damage (ai/catalog/fight.json)

POST_TYPE = 8  # source: VillageStudio/lib/gebaeude.json, "laufzeit" of BT_MERCENARYPOST
ARAB_ARCHER, ARAB_SWORDSMAN, SLAVE = 70, 75, 71  # source: altbestand 2, the unit table
PRICE = {
    ARAB_ARCHER: 75,
    ARAB_SWORDSMAN: 80,
    SLAVE: 5,
}  # source: altbestand 2 and shc-lexicon recruit_tables.json, vanilla gold at the mercenary post
LORD = 55  # source: src/selfaware/execution/lordschutz.py line 21, type 55

GOLD_RESERVE = 200  # source: own choice SAI 24.12.2026, not measured - Daniel's to decide
GUARD_SIZE = 8  # source: own choice SAI 24.12.2026, not measured - Daniel's to decide
WAVE = 5  # source: altbestand 2, the older controller recruited in waves of at most 5
RAID_SIZE = (
    6  # source: the six slaves every castle starts with (the default Arabian start troops, Daniel
)
# 24.12.2026): the six of place 2 set four buildings on fire in team probe 15. Not measured what number is best -
# Daniel's to decide

NO_LORD_ATTACK_BEFORE = (
    9600  # source: Daniel 11.10.2026, src/selfaware/execution/lordschutz.py line 14 (BIS)
)
ATTACK_SIZE = 24  # source: own choice SAI 24.12.2026, not measured - Daniel's to decide. The fewest melee units she
# goes against a lord with, however few fighters stand with him. The measured wins began with 33 to 43 men (altbestand 5)
STAGING = (
    25  # source: altbestand 5 (L115), the final assault that won began 25 tiles before the lord
)
ARRIVED = 8  # source: own choice SAI 24.12.2026, not measured - Daniel's to decide
SALLY_MARGIN = 10  # source: own choice SAI 25.12.2026, not measured - Daniel's to decide: how many tiles inside their
# own reach her shooters stand when they leave her keep for a band at her buildings
QUEUE_STEP = 20  # source: the bridge's logik.lua, angriffSchlangeTick ("if not fertig and t - w.tick < 20 then return
# end"): an order for units that has gone out holds the next one in the bridge's queue back for at most 20 ticks. So an
# order at place n of that queue has gone into the game after n times that
AHEAD = 24  # source: own choice SAI 25.12.2026, not measured - Daniel's to decide: so many tiles of his way a slave
# who is under way looks ahead for whoever could shoot or catch him. All of the way counts when he sets off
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

MODES = ("guard", "defend", "help", "march", "clash", "assault", "raid")
REASONS = (
    "guard_home",  # her shooters, and her slaves without a target: they stand at her keep
    "gather_for_strike",  # her melee units at home: they gather for the host against one enemy
    "outnumbered",  # her host before its assault: by the reckoning of the fight it does not win at his castle now
    "lord_out_of_reach",  # her host stands before his lord and cannot get at him - back home
    "host_at_the_enemy",  # her slaves: the host stands before his castle, they go and light his granary
    "unguarded_building",  # her slaves: a building of his that no fighter stands at and no shooter reaches
    "threat_at_home",  # an enemy fighter stands at her keep
    "torch_at_home",  # slaves of an enemy are at her buildings: they come to light them
    "raid_at_home",  # fighters of an enemy are at her buildings away from her keep
    "ally_threatened",  # on the way to an ally with more enemies at his keep than he has fighters there
    "threat_at_ally",  # arrived there: at the enemy
    "strong_enough",  # on the way to an enemy keep
    "with_the_ally",  # on the way to the enemy keep an ally of hers attacks: together they are strong enough
    "enemy_on_the_way",  # enemy fighters near the host on its way: all at one of them
    "lord_not_seen",  # arrived there, but the list of units does not name its lord: on to the keep
    "lord_in_reach",  # arrived there: at the lord
)
AIM = {
    "guard": "at",
    "move": "to",
    "attack": "target",
    "burn": "building",
}  # which field of an order says where it leads
RANK = (
    "defend",
    "help",
    "assault",
    "clash",
    "march",
    "raid",
    "guard",
)  # what the council is said to play when it does several things at once: the first of these it has units in


PURPOSES = (
    "keep_guard",  # archers who guard her keep and her lord
    "raid",  # slaves who light the buildings of an enemy's economy that nobody guards
    "defence",  # melee units: as many fighters as her strongest enemy has
    "host",  # melee units for the host against one enemy
)  # what she recruits for; without one of them open nobody is recruited


STANCES = ("conquer", "defend")  # ai/samurai/ai.json, "stance" - explained in the head of this file


def distance(a, b):
    """Chessboard distance, as ai/hands/hands.py counts it."""
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


def defends_only(s):
    """Whether she goes against no lord in this match (her stance, in the head of this file)."""
    return s.get("stance") == "defend"


def target(s):
    """The enemy her host is for: the one an ally of hers attacks - where most of the ally's fighters stand at an
    enemy's keep -, else the one whose keep is nearest to hers. None without an enemy or a home."""
    if not s["enemies"] or s["home"] is None:
        return None
    # an enemy whose lord her men could not get at ("walled", her council's list) is left out while another one is
    # left: one lord out of reach ended her attacks on everybody (the fourth checker's Q5, 25.12.2026) - also where
    # an ally of hers stands at his keep: with one man of an ally there she went for nobody (the fifth checker's S2)
    open_to_her = [p for p in s["enemies"] if p not in s.get("walled", ())] or s["enemies"]
    struck = {
        place: there
        for place, there in s.get("allies_at", {}).items()
        if there and place in open_to_her
    }
    if struck:
        return max(struck, key=lambda p: (struck[p], -p))
    return min(open_to_her, key=lambda p: (distance(s["home"], s["keeps"][p]), p))


def garrison(s, enemy):
    """Who stands at an enemy's castle, by kind, his lord among them - what a host that strikes now has to beat.
    None while she has no list of the units."""
    found = s.get("defence_kinds", {}).get(enemy)
    if found is None:
        return None
    there = dict(found)
    there[LORD] = there.get(LORD, 0) + 1
    return there


def strike_size(s, enemy):
    """How many swordsmen it takes to set off against him now: the fewest that win against who stands at his
    castle, his lord among them, by the reckoning of a fight (battle.py) - the men he has sent away do not stand
    in her way -, and never fewer than she goes against a lord with. Without the list of units: as many as he
    has fighters at his castle, or all his fighters.
    Tried and taken out again on 25.12.2026 (team probe 26): to add what his castle took more at her turning back
    than at her setting off. Two players of her kind raised each other to 83 and 56 swordsmen by tick 24000 with it
    (41 and 36 without, team probe 25) - a bigger host only makes the defender recruit more while it walks."""
    there = garrison(s, enemy)
    if there is None:
        at_home = s.get("defence", {}).get(enemy)
        return max(ATTACK_SIZE, s["enemy_fighters"].get(enemy, 0) if at_home is None else at_home)
    return max(ATTACK_SIZE, battle.needed(there, ARAB_SWORDSMAN, FIGHT))


def ticks_per_peasant(popularity):
    """How many ticks pass between two peasants who come to her fire, by the game's own clock of arrivals; None while
    nobody comes."""
    step = ARRIVAL_STEPS[max(0, min(len(ARRIVAL_STEPS) - 1, int(popularity // 5)))]
    return ARRIVAL_CLOCK / step if step > 0 else None


def host_due(s, missing):
    """Whether the time has come to recruit her host: so long before the tick from which she may attack a lord as
    the peasants for the missing units take to arrive. While nobody arrives: from that tick on."""
    pace = ticks_per_peasant(s["popularity"])
    lead = max(0, missing) * pace if pace else 0
    return s["tick"] >= NO_LORD_ATTACK_BEFORE - lead


def at_home(s):
    """How many of her melee units stand at her keep: the ones who can meet somebody there or at her farms. Her host
    before another castle is not among them. Without the tiles of her units: all of them."""
    positions, home, melee = s.get("positions"), s.get("home"), s["army"]["melee"]
    if not positions or home is None:
        return len(melee)
    return sum(
        1 for nr in melee if nr in positions and distance(positions[nr], home) <= HOME_RADIUS
    )


def outmatched_at_home(s, leaving=()):
    """Whether an army that comes at her wins against who stays at her keep once `leaving` have marched off: her
    lord, her shooters there and her melee units at home who are not among `leaving` - by the reckoning of a fight,
    as she reckons a castle of his before she goes at it (garrison). False while the picture does not tell whose
    men come at her, and for men who take no part in a fight. A few men do not hold her host at home: her keep
    holds against them without it.
    Team probe 34 (25.12.2026, the long one): at tick 55461 her 44 swordsmen set off against place 3, whose castle
    stood nearly empty - because his 51 swordsmen stood before hers. The two hosts met outside her walls, away from
    her archers; she lost all 44 and, within 5000 ticks, most of her town."""
    coming = s.get("approaching_kinds")
    kinds, positions, home = s.get("kinds"), s.get("positions"), s.get("home")
    if not coming or not kinds or not positions or home is None:
        return False
    staying = dict(s.get("home_kinds") or {})
    staying[LORD] = staying.get(LORD, 0) + 1
    gone = set(leaving)
    for nr in s["army"]["melee"]:
        if nr not in gone and nr in positions and distance(positions[nr], home) <= HOME_RADIUS:
            staying[kinds[nr]] = staying.get(kinds[nr], 0) + 1
    return any(
        bool(battle.fight({}, his, FIGHT)[1]) and not battle.wins(staying, his, FIGHT)
        for his in coming.values()
        if his
    )


def needs(s):
    """What she needs fighters for, the most urgent first: [{"purpose", "unit_type", "missing", "size", "against"}].
    `s` is the picture with the recruits the game took already counted as there: her archers in "units", her
    swordsmen and slaves on their way in "coming". "held": the enemies she does not raise her host against now
    (her starter, run.py: hold).
    For the defence only the men at her keep count (at_home): with her host before another castle and 20 swordsmen
    of a third place at her keep, nobody was recruited (the third checker's P6, 25.12.2026). And every enemy's army
    in the field is reckoned on its own - the one that takes most of hers decides, not the one with most heads (P10)."""
    found = []
    archers = s["units"].get(ARAB_ARCHER, 0)
    if archers < GUARD_SIZE:
        need = {"purpose": "keep_guard", "unit_type": ARAB_ARCHER, "size": GUARD_SIZE}
        found.append(dict(need, missing=GUARD_SIZE - archers, against=None))
    coming = s.get("coming", {})
    slaves = len(s["army"].get("raiders", ())) + coming.get(SLAVE, 0)
    open_to_her = raidable(s) if slaves < RAID_SIZE else None
    if open_to_her is not None:
        need = {"purpose": "raid", "unit_type": SLAVE, "size": RAID_SIZE}
        found.append(dict(need, missing=RAID_SIZE - slaves, against=open_to_her[1]))
    on_their_way = coming.get(ARAB_SWORDSMAN, 0)
    everybody = len(s["army"]["melee"]) + on_their_way
    guard = at_home(s) + on_their_way
    wanted = []  # (purpose, size, against, how many are missing)
    afield = []
    # his fighters who come at her (situation: comes_at_her); a picture that does not tell, all he has in the field
    kinds_of = s.get("approaching_kinds", s.get("field_kinds", {}))
    heads_of = s.get("approaching", s.get("field", {}))
    for place in s["enemies"]:
        kinds = kinds_of.get(place)
        if kinds:
            # the fewest swordsmen that win against his army at her keep, beside her shooters
            size = battle.needed(kinds, ARAB_SWORDSMAN, FIGHT, beside=s.get("home_kinds"))
        else:
            size = heads_of.get(place, 0) - len(s["army"]["ranged"])
        afield.append((size, -place))
    if afield:
        size, place = max(afield)
        wanted.append(("defence", size, -place, size - guard))
    lit = {}
    for unit in s.get("torches", ()):
        lit[unit["owner"]] = lit.get(unit["owner"], 0) + 1
    if lit:
        worst = max(lit, key=lambda p: (lit[p], -p))
        wanted.append(("defence", lit[worst], worst, lit[worst] - guard))
    enemy = None if defends_only(s) else target(s)
    if enemy is not None:
        size = strike_size(s, enemy)
        held = s.get("held", ())
        if enemy in held:
            # she does not raise her host beyond what she raised it to - but she fills it up to that again: after a
            # lost host she had no men, counted as "stood at 24, he answered", and a new host cost her far more
            # to begin (the fourth checker's Q8, 25.12.2026). A list that names no size: no host
            size = min(size, held[enemy]) if isinstance(held, dict) else 0
        missing = size - everybody
        if host_due(s, missing) and missing * PRICE[ARAB_SWORDSMAN] <= s["gold"] - GOLD_RESERVE:
            wanted.append(("host", size, enemy, missing))
    if wanted:
        purpose, size, against, missing = max(wanted, key=lambda w: (w[3], w[0] == "host"))
        if missing > 0:
            need = {"purpose": purpose, "unit_type": ARAB_SWORDSMAN, "size": size}
            entry = dict(need, missing=missing, against=against)
            raid = next((at for at, other in enumerate(found) if other["purpose"] == "raid"), None)
            defending = any(what == "defence" and lacking > 0 for what, _, _, lacking in wanted)
            if defending and raid is not None:
                # her keep before her raids: the peasants at her fire go to her defence first. Team probe 38
                # (25.12.2026): while 24 swordsmen came at her she recruited 14 slaves, with 1 to 18 peasants free.
                # Also while her host is short of more men than her defence: the swordsmen are the same men (the
                # sixth checker's T5 - the better her gold, the sooner she had recruited slaves instead)
                found.insert(raid, entry)
            else:
                found.append(entry)
    return found


def chest(s):
    """The gold she sets aside for her host: the price of the melee units she is short of the fewest she goes
    against a lord with (ATTACK_SIZE) - from the time that host can be due, also while she holds against him. What
    a bigger host costs beyond that is not set aside: she raises it when her gold pays all of it (needs); until then
    the rest of her gold works in her economy. 0 before that time and without an enemy.
    The third checker's P2 (25.12.2026): the chest grew with the enemy's garrison without a limit (8240 gold
    against 100 swordsmen), also while she held, and with her people unhappy it locked her start gold at tick 0.
    While she only defends (her stance): the gold her defence would cost (watch_chest)."""
    if defends_only(s):
        return watch_chest(s)
    enemy = target(s)
    if enemy is None:
        return 0
    melee = len(s["army"]["melee"]) + s.get("coming", {}).get(ARAB_SWORDSMAN, 0)
    missing = min(strike_size(s, enemy), ATTACK_SIZE) - melee
    earliest = NO_LORD_ATTACK_BEFORE - ATTACK_SIZE * ARRIVAL_CLOCK / max(ARRIVAL_STEPS)
    if s["tick"] < earliest or not host_due(s, missing):
        return 0
    return max(0, missing) * PRICE[ARAB_SWORDSMAN]


@functools.lru_cache(maxsize=512)
def _swordsmen(kinds):
    return battle.needed(dict(kinds), ARAB_SWORDSMAN, FIGHT)


def swordsmen_against(kinds):
    """The fewest of her swordsmen that win against these fighters on open ground (battle.needed), remembered: her
    starter asks at every view for armies that have hardly changed."""
    return _swordsmen(tuple(sorted((kinds or {}).items())))


def harder(one, other):
    """Whether the first army takes more of her swordsmen than the second. Heads do not tell: after 20 swordsmen, 21
    archers were "the largest army", and the gold for her defence fell from 1360 to 320 (the seventh checker's U7)."""
    return swordsmen_against(one) > swordsmen_against(other)


def dangers(s):
    """Who could stop a slave on his way: [(tile, how far he reaches)] - the enemy shooters she sees, and the enemy
    melee fighters with the CLASH tiles within which they go for an enemy by themselves, less the margin a way is
    asked with. Of 291 slaves of the records who vanished far from her keep, 39 had no shooter in reach, but a melee
    fighter or a lord within 15 tiles (the seventh checker's U9)."""
    ranged, slaves = {at for at, _reach in s.get("shooters", ())}, set(s.get("slaves", ()))
    fighters = [
        (tile, CLASH - watch.MARGIN)
        for nr, tile in s.get("hostile", {}).items()
        if nr not in slaves and tile not in ranged
    ]
    return list(s.get("shooters", ())) + fighters


def raidable(s):
    """The first building a slave of hers could set off to from her keep now, or None: open to her (unguarded), not
    gone at by another place of hers (`claimed`), and nobody who could stop him on the straight way there. Without
    the way she recruited slaves whom nothing was open to: at 373 of 712 views of team probe 38 (the seventh
    checker's U8)."""
    elsewhere, who = s.get("claimed", ()), dangers(s)
    for building in s.get("unguarded", ()):
        if building[0] in elsewhere:
            continue
        if s.get("home") is None or not watch.exposed(s["home"], building[2], who)[0]:
            return building
    return None


def watch_need(s):
    """(the swordsmen she would be short of if the army she reckons with came at her now, the enemy whose army that
    is, how many fighters it has) - or (0, None, 0). She reckons with the stronger of two armies of each enemy:
    everything he has now, at his castle and in the field, and the largest army he has had in the field in this
    match (`field_most`: enemy -> the kinds of that army; her starter keeps it - he may raise it again). As many
    as win against it beside her shooters, by the reckoning of a fight, less her men at home and the ones on
    their way to her post. Of several enemies the one that takes most."""
    at_castle, afield = s.get("defence_kinds") or {}, s.get("field_kinds") or {}
    shown = s.get("field_most") or {}
    have = at_home(s) + s.get("coming", {}).get(ARAB_SWORDSMAN, 0)
    worst = (0, None, 0)
    for place in s["enemies"]:
        now = dict(at_castle.get(place, {}))
        for kind, number in afield.get(place, {}).items():
            now[kind] = now.get(kind, 0) + number
        for his in (now, shown.get(place)):
            if his:
                takes = battle.needed(his, ARAB_SWORDSMAN, FIGHT, beside=s.get("home_kinds"))
                worst = max(worst, (takes, place, sum(his.values())), key=lambda found: found[0])
    return max(0, worst[0] - have), worst[1], worst[2]


def watch_chest(s):
    """The gold she keeps for her defence while she goes against no lord: the price of the swordsmen watch_need
    names. She does not recruit them before an army comes (needs): recruits show 32 to 64 ticks after the order,
    and an army walks for thousands of ticks - until then the peasants work, and the gold lies ready (Daniel
    25.12.2026, of his own play: "[his words, kept local]").
    What it holds back, looked at every 1500 ticks of Daniel's third match of 25.12.2026 (place 2, two Snakes;
    Documents/DD-Berichte/SAI/belege/2026-12-25_verteidigung/SAI_2026-12-25_messung_abwehr-ruecklage_ganze-partie
    .txt): nothing at tick 256, 80 gold at tick 1763, 560 from tick 3263 to 6292, and to the end of that match
    never more than the price of 13 swordsmen (1040 gold) less her men at home. So her start gold is free for her
    economy while the enemy has no army yet (Daniel 25.12.2026: "[his words, kept local]"), and a chest stands ready before his first attack.
    From 13:20 to 14:20 on 25.12.2026 only the largest army he had had in the field counted - by that the same
    match held back nothing before tick 10800 and 240 gold after: his first attack would have met an empty chest.
    I had taken the rule before it for one that locks half of her start gold, on an estimate; measured it is the
    numbers above.
    Not measured in the game: whether the time an army takes is always enough."""
    return watch_need(s)[0] * PRICE[ARAB_SWORDSMAN]


def at_hand(s, fire, open_jobs):
    """How many of the peasants at her fire she can recruit: those no workplace waits for. While an army is heading for
    her castle, or his slaves are at her buildings, every one of them: the game hands out work only once in 200 ticks
    (DD-Berichte/SAI/belege/2026-12-25_eroeffnung/arbeitsvergabe_takt.txt), the post takes a man at any tick, and a
    workplace can wait. Without that the 17 workplaces of her opening left no man over: the tenth checker's V1 - with
    eight archers on their way from tick 500 her first fighter stood there at tick 1200."""
    alarm = any((s.get("approaching") or {}).values()) or bool(s.get("torches"))
    return fire if alarm else fire - open_jobs


def recruit(s):
    """(unit type, how many, the need they are for) or None. Only for her most urgent open need: gold and peasants are
    not spent on a later one while it waits, and with no need open nobody is recruited. Whom of the peasants at her
    fire she can take, at_hand says: a need that is open comes before a new workplace."""
    if not s["buildings"].get(POST_TYPE):
        return None
    for need in needs(s):
        kind = need["unit_type"]
        affordable = (s["gold"] - GOLD_RESERVE) // PRICE[kind]
        number = min(WAVE, need["missing"], affordable, s["idle_peasants"])
        return (kind, number, need) if number > 0 else None
    return None


def beside(keep):
    return keep[0] + BESIDE_KEEP[0], keep[1] + BESIDE_KEEP[1]


def reach_at(keep, shooters):
    """How far from a keep the shooters who stand at it reach: the farthest of them, by his tile and his range.
    0 without one. `shooters`: [(tile, range)] of the enemy shooters she sees."""
    return max(
        (
            math.dist(tile, keep) + reach
            for tile, reach in shooters
            if distance(tile, keep) <= HOME_RADIUS
        ),
        default=0,
    )


def staging_tile(home, keep, shooters=()):
    """The tile on the straight line from `home` at which her host gathers before `keep`: STAGING tiles before it,
    and farther out where the shooters who stand at that keep reach farther - she does not gather under their
    arrows. Home itself when it is nearer than that."""
    way = distance(home, keep)
    under_fire = reach_at(keep, shooters)
    off = max(STAGING, math.ceil(under_fire) + 1 if under_fire else 0)
    share = max(0, way - off) / way if way else 0
    return tuple(round(a + (b - a) * share) for a, b in zip(home, keep, strict=True))


def centre(units, positions):
    """The middle of a group. The median: a few who fell behind do not hold the others back (altbestand 5, L116)."""
    return tuple(statistics.median(positions[nr][axis] for nr in units) for axis in (0, 1))


def torches(units, enemies, buildings):
    """The slaves of her enemies who are at her buildings: every one within CLASH tiles of a building of hers.
    `units`: the units anybody sees, each with "nr", "owner", "type", "x", "y"; `buildings`: the tiles of hers."""
    return [
        unit
        for unit in units
        if unit["owner"] in enemies
        and unit["type"] == SLAVE
        and any(distance((unit["x"], unit["y"]), tile) <= CLASH for tile in buildings)
    ]


def unguarded(buildings, home, hostile, shooters):
    """The buildings her slaves can light without meeting anybody, the nearest to her keep first: [(number, place,
    tile)] of those no enemy fighter stands within CLASH tiles of and no enemy shooter reaches. `buildings`: [(number,
    owner, tile)] of the enemies' economy buildings; `hostile`: {unit: tile} of the enemy fighters she sees;
    `shooters`: [(tile, range)]."""
    safe = [
        (number, owner, tile)
        for number, owner, tile in buildings
        if all(distance(tile, other) > CLASH for other in hostile.values())
        and all(math.dist(tile, at) > reach for at, reach in shooters)
    ]
    return sorted(safe, key=lambda b: (distance(b[2], home), b[0]))


class Council:
    """What each of her fighters was last told, and the parties that are out. decide() gives the new orders for a
    picture; each order carries the "mode" of the thing it belongs to, and `mode` names the most urgent of them."""

    def __init__(self):
        self.mode = "guard"
        self.playing = {"guard"}  # everything her fighters do at this picture (MODES)
        self.given = {}  # unit -> (verb, where or whom) of its last order
        self.stood = {}  # unit -> the tile it stood at when it last got an order
        self.party = None  # her host: {"goal": ("march", place), "units": [...], "arrived": bool}
        self.helpers = None  # the units sent to an ally: {"goal": ("help", place), "units": [...], "arrived": bool}
        self.prey = {}  # place whose keep is threatened -> the enemy fighter attacked there now
        self.marks = {}  # her man at home -> the enemy fighter at her keep he goes at (_spread)
        # enemy unit -> (the tick of her last order to attack it, that order's place in the bridge's queue)
        self.struck = {}
        self.out_of_reach = {}  # enemy fighters her men were sent at and did not get to -> the tile they stand at
        self.foe = None  # the enemy fighter her host fights on its way
        self.lit = {}  # slave of hers -> the building he goes to light (_raid)
        # her men out against a band at her buildings: {"units": [...], "foe": the fighter they are at} (_sortie)
        self.outing = None
        self.sally = None  # the tile her shooters have gone out to (_sally)
        self.turned = {}  # enemy -> (the game month in which her host last turned back from him, its size then)
        # enemy -> (the tile his lord stood at when her host stood before him and could not get at him, how many
        # they were)
        self.walled = {}
        # (enemy, how many of his fighters come at her) at a picture at which that alone kept her host from setting
        # off - her starter says so (Daniel 12.11.2026: "Ohne Auftrag ist für mich das Schlimmste - es sollte immer
        # eine Begründung geben")
        self.kept_home = None

    def decide(self, s):
        """The new orders for this picture. Without the list of units she changes nothing and forgets nothing."""
        if s["blind"] or s["home"] is None:
            return []
        melee, ranged, raiders = (s["army"][part] for part in ("melee", "ranged", "raiders"))
        mine = melee + ranged + raiders
        self.given = {nr: aim for nr, aim in self.given.items() if nr in mine}
        self.stood = {nr: tile for nr, tile in self.stood.items() if nr in self.given}
        self._bury(melee)
        self._weed(s)
        tiles = s.get("lord_tiles", {})
        # an enemy stays "walled" until his lord is seen away from where he stood then: a lord who stepped one tile,
        # or one the list did not name at a view, was "in reach" again, and host after host walked there and back
        # (the fifth checker's S8, 25.12.2026)
        self.walled = {
            place: stood
            for place, stood in self.walled.items()
            if tiles.get(place) is None
            or stood[0] is None
            or distance(tiles[place], stood[0]) <= ARRIVED
        }
        # target() leaves those enemies out while another one is left
        s = dict(s, walled=tuple(self.walled))
        self.kept_home = None
        plan = self._tasks(s)
        used = {nr for units, _order in plan for nr in units}
        rest = [nr for nr in melee if nr not in used]
        gathers = target(s) is not None and not defends_only(s)
        waiting = "gather_for_strike" if gathers else "guard_home"
        plan.append((rest, self._order(s, "guard", "guard", beside(s["home"]), waiting, s["me"])))
        on_keep = [nr for nr in ranged if nr not in used]
        plan.append((on_keep, self._order(s, "guard", "guard", s["home"], "guard_home", s["me"])))
        plan += self._raid(s)
        self.playing = {order["mode"] for units, order in plan if units} or {"guard"}
        self.mode = min(self.playing, key=RANK.index)
        orders = []
        for units, order in plan:
            if not units:
                continue
            aim = (order["verb"], order[AIM[order["verb"]]])
            new = [nr for nr in units if self.given.get(nr) != aim or self._stalled(s, nr, aim)]
            if not new:
                continue
            self.given.update(dict.fromkeys(new, aim))
            self.stood.update({nr: s["positions"][nr] for nr in new})
            if order["verb"] == "attack":
                self.struck[order["target"]] = (s["tick"], 1)
            orders.append(dict(order, units=new))
        return orders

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
        """True for a unit that stands with nothing to do, short of what it was sent for, at another tile than the one
        at which it last got its order. A unit that guards at home is in its place anywhere around her keep."""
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
            return distance(here, s["home"]) > HOME_RADIUS
        return verb in ("attack", "burn") or distance(here, goal) > ARRIVED

    def forget(self, units):
        """These units did not get the order decide() named for them: the next picture names it again."""
        for nr in units:
            self.given.pop(nr, None)
            self.stood.pop(nr, None)

    def _tasks(self, s):
        """[(units, order)] for everything that takes melee units, the most urgent first: the defence of her keep,
        slaves at her buildings, help for an ally, her host. Each takes what it needs; what one has taken the next
        does not get. Against fighters at her keep everybody at home goes; against slaves alone a man for each (the
        third checker's P7, 25.12.2026: one slave within 40 tiles of her keep took 16 to 22 of her 24 men in team
        probes 21 and 22, and no host could set off meanwhile)."""
        melee, positions, home = s["army"]["melee"], s["positions"], s["home"]
        threats = {place: self._targets(s, found) for place, found in s["threats"].items()}
        threats = {place: found for place, found in threats.items() if found}
        self.prey = {place: nr for place, nr in self.prey.items() if place in threats}
        self._adopt(s)
        plan, taken, busy, seen = [], set(), False, ()
        if s["me"] not in threats:
            self.marks = {}
        if s["me"] in threats:
            found = threats[s["me"]]
            foe = self._prey(s["me"], found)
            at_home = [nr for nr in melee if distance(positions[nr], home) <= HOME_RADIUS]
            if all(unit["type"] == SLAVE for unit in found):
                out = set(self.party["units"]) if self.party else set()
                there = next((unit["x"], unit["y"]) for unit in found if unit["nr"] == foe)
                nearest = sorted(
                    (nr for nr in at_home if nr not in out),
                    key=lambda nr: (distance(positions[nr], there), nr),
                )
                guard = sorted(nearest[: len(found)])
                seen = [unit["nr"] for unit in found]
            else:
                others = sorted(
                    (nr for nr in melee if nr not in at_home and self._can_turn(s, nr)),
                    key=lambda nr: (distance(positions[nr], home), nr),
                )
                guard = at_home + others[: max(0, len(found) - len(at_home))]
                busy = True
            if guard and busy:
                taken.update(guard)
                plan += self._spread(s, guard, found)
            elif guard:
                taken.update(guard)
                order = self._order(s, "defend", "attack", foe, "threat_at_home", s["me"])
                plan.append((guard, order))
        plan += self._douse(s, taken, seen)
        plan += self._sortie(s, taken, busy)
        self._drop(taken)
        allies = {place: found for place, found in threats.items() if place != s["me"]}
        helping = self._help(s, allies, taken)
        plan += helping + self._campaign(s, taken, busy or bool(helping))
        return plan

    def _sortie(self, s, taken, busy):
        """Her fighters against enemy fighters at her buildings away from her keep: [(units, order)].
        Daniel 19.10.2026: "nur zum Verteidigen ist das Overkill ... dort verteidigen, wo angegriffen wird";
        25.12.2026, watching her castle: "[his words, kept local]". Until then only what stood within 40 tiles of
        her keep was answered, and slaves at her buildings; fighters at a farm or a mine farther out were nobody's
        business, and her archers never left her keep.
        A band of his fighters (her picture's "bands") is hers to answer when one of them stands within CLASH tiles
        of a building of hers, or when a shooter among them reaches her keep from where he stands - and none of them
        stands at her keep: those are her keep's own business. A band on its way to her keep is not gone to meet:
        there everybody and her shooters wait for it, and in the open 6 of her 21 men would be left of a fight that
        leaves 18 at her keep (the seventh checker's U1; team probe 34 lost a host so). Enemies her men could not
        get at before (out_of_reach) are nobody's target. Of several such bands the one nearest to her keep.
        She sends as many of her melee units as win against everybody who would join in - the band and every enemy
        fighter within CLASH tiles of it - by the reckoning of a fight: the men at home who stand nearest to it, all
        at one of its fighters, and they stay at it while the band stands there. Nobody goes when too few are free
        to win, or when who stays behind would not hold her keep against the others who come at her
        (outmatched_at_home): one man after the other is lost for nothing, and her keep stays manned. Nor while
        those others are at least as strong as the band: the stronger ones get all of her men first - a farm costs
        her 5 wood, a swordsman 80 gold, and with fewer men at her keep more of them fall there.
        Her shooters go out whether her men do or not (_sally).
        Nothing of this while enemies stand at her keep (`busy`): everybody is needed there.
        Not seen in the game yet - how her shooters fare off her keep least of all."""
        estate, home = s.get("estate") or (), s["home"]
        melee, positions = s["army"]["melee"], s["positions"]
        found = []
        for band in s.get("bands", ()):
            tiles = {nr: at for nr, at in band["tiles"].items() if nr not in self.out_of_reach}
            if not tiles or band["at_her_keep"] or band["heads_for"] == s["me"]:
                continue
            at_hers = any(distance(at, mine) <= CLASH for at in tiles.values() for mine in estate)
            if at_hers or band["reaches_her"]:
                found.append(dict(band, tiles=tiles))
        if busy or not found:
            self.outing = self.sally = None
            return []
        band = min(found, key=lambda b: (math.dist(b["centre"], home), b["owner"], b["units"][0]))
        # who fights: the band, and every other enemy fighter near enough to join in - slaves fight nobody
        kinds_of, slaves = s.get("hostile_kinds", {}), set(s.get("slaves", ()))
        joined = dict(band["kinds"])
        for nr, at in s["hostile"].items():
            near = any(distance(at, tile) <= CLASH for tile in band["tiles"].values())
            if near and nr in kinds_of and nr not in band["units"] and nr not in slaves:
                joined[kinds_of[nr]] = joined.get(kinds_of[nr], 0) + 1
        takes = swordsmen_against(joined)
        # who else could come at her keep meanwhile, and who of them is on his way there now: enemy -> kinds
        others, marching = {}, {}
        for other in s["bands"]:
            if not other["comes"] or other["units"] == band["units"]:
                continue
            on_his_way = other["at_her_keep"] or other["heads_for"] == s["me"]
            for told in (others, marching) if on_his_way else (others,):
                his = told.setdefault(other["owner"], {})
                for kind, number in other["kinds"].items():
                    his[kind] = his.get(kind, 0) + number
        out = set(self.party["units"]) if self.party else set()
        gone = [
            nr for nr in (self.outing or {}).get("units", ()) if nr in melee and nr not in taken
        ]
        free = sorted(
            (
                nr
                for nr in melee
                if nr not in taken
                and nr not in out
                and nr not in gone
                and distance(positions[nr], home) <= HOME_RADIUS
            ),
            key=lambda nr: (math.dist(positions[nr], band["centre"]), nr),
        )
        squad = sorted(gone + free[: max(0, takes - len(gone))])
        plan = []
        first = any(not harder(joined, his) for his in marching.values())
        if (
            len(squad) < takes
            or first
            or outmatched_at_home(dict(s, approaching_kinds=others), squad)
        ):
            self.outing = None
        else:
            foe = (self.outing or {}).get("foe")
            if foe not in band["tiles"]:
                foe = min(band["tiles"], key=lambda nr: (distance(band["tiles"][nr], home), nr))
            self.outing = {"units": squad, "foe": foe}
            taken.update(squad)
            order = self._order(s, "defend", "attack", foe, "raid_at_home", band["owner"])
            order["because"]["threats"] = len(band["units"])
            plan.append((squad, order))
        if marching:
            # somebody is on his way to her keep: her shooters stay on it
            self.sally = None
            return plan
        return plan + self._sally(s, band)

    def _sally(self, s, band):
        """Her shooters against a band at her buildings that they do not reach from her keep: [(units, order)] - to a
        tile on the straight line from the band to her keep from which they reach it with SALLY_MARGIN tiles to
        spare, no nearer. They go whether her melee units go out or not: they are paid for, and on her keep they
        would watch her farms burn (Daniel 25.12.2026: "[his words, kept local]"). His melee units go for an enemy within CLASH tiles by themselves; her shooters
        stand farther from them than that.
        Only while no enemy shooter reaches that tile or the straight way from her keep to it (watch.exposed, with
        its margin; Daniel 25.12.2026: "[his words, kept local]") - a slinger
        shoots less than half as far as her archers, so a band of slingers they may stand off, a band with archers
        not. It is looked at anew at every picture: a shooter who comes near sends them back - without an order to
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
        """Her host and her helpers without the men who have fallen (the third checker's P1, 25.12.2026: one dead
        man of a marching host and an ally in trouble - and every picture ended in a KeyError, with no order for
        anybody)."""
        alive = set(melee)
        for name in ("party", "helpers"):
            group = getattr(self, name)
            if group:
                group["units"] = [nr for nr in group["units"] if nr in alive]
                if not group["units"]:
                    setattr(self, name, None)

    def _can_turn(self, s, nr):
        """Whether a unit in the field is called home: one of a party only while it stands nearer to her keep than
        to the keep the party goes to - past half the way it would come too late."""
        here, keeps = s["positions"][nr], s["keeps"]
        for group in (self.party, self.helpers):
            if group and nr in group["units"] and group["goal"][1] in keeps:
                return distance(here, s["home"]) < distance(here, keeps[group["goal"][1]])
        return True

    def _drop(self, taken):
        """Units another task has taken leave her host and her helpers."""
        for group in (self.party, self.helpers):
            if group:
                group["units"] = [nr for nr in group["units"] if nr not in taken]
        if self.party and not self.party["units"]:
            self.party = None
        if self.helpers and not self.helpers["units"]:
            self.helpers = None

    def _adopt(self, s):
        """She has come into a match with melee units already in the field and knows of no host: the ones who stand
        nearer to an enemy keep than to hers are her host against that enemy (the second checker's P8: after a load
        her host before the enemy's castle was sent home)."""
        if self.party or self.given or not s["enemies"]:
            return
        home, keeps, positions = s["home"], s["keeps"], s["positions"]
        out = {}
        for nr in s["army"]["melee"]:
            near = min(s["enemies"], key=lambda p: (distance(positions[nr], keeps[p]), p))
            if distance(positions[nr], keeps[near]) < distance(positions[nr], home):
                out.setdefault(near, []).append(nr)
        if not out:
            return
        enemy = max(out, key=lambda p: (len(out[p]), -p))
        tile = staging_tile(home, keeps[enemy], s.get("shooters", ()))
        here = centre(out[enemy], positions)
        arrived = distance(here, keeps[enemy]) <= distance(tile, keeps[enemy]) + ARRIVED
        self.party = {"goal": ("march", enemy), "units": out[enemy], "arrived": arrived}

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
        order = sorted(there, key=lambda nr: (distance(there[nr], home), nr))
        mine = set(guard)
        before = {nr: foe for nr, foe in self.marks.items() if nr in mine and foe in there}
        takes = {foe: max(1, swordsmen_against({kind[foe]: 1})) for foe in order}
        at = {foe: [nr for nr, his in before.items() if his == foe] for foe in order}
        # whoever has as many of her men as he takes keeps them; everybody else deals anew
        at = {foe: men if len(men) >= takes[foe] else [] for foe, men in at.items()}
        kept = {nr for men in at.values() for nr in men}
        free = [nr for nr in guard if nr not in kept]
        spare = sum(max(0, len(men) - takes[foe]) for foe, men in at.items())

        def give(foe, number):
            free.sort(
                key=lambda nr: (before.get(nr) != foe, distance(positions[nr], there[foe]), nr)
            )
            at[foe] += free[:number]
            del free[:number]

        for foe in order:
            if at[foe] or len(free) + spare < takes[foe]:
                continue  # he has his men, or too few are left to win against him: nobody goes there alone
            while len(free) < takes[foe]:
                # the man farthest from his enemy first, of the enemy who has most to spare
                rich = max(order, key=lambda nr: (len(at[nr]) - takes[nr], -order.index(nr)))
                gone = max(at[rich], key=lambda nr: (distance(positions[nr], there[rich]), nr))
                at[rich].remove(gone)
                free.append(gone)
                spare -= 1
            give(foe, takes[foe])
        # the rest evenly over the enemies who have as many as they take; when none has, all at the nearest to her keep
        served = [foe for foe in order if at[foe]] or order[:1]
        turn = 0
        while free:
            give(served[turn % len(served)], 1)
            turn += 1
        self.marks = {nr: foe for foe, men in at.items() for nr in men}
        # an enemy nobody goes at gets an order without men: decide() passes it over
        return [
            (sorted(at[foe]), self._order(s, "defend", "attack", foe, "threat_at_home", s["me"]))
            for foe in order
        ]

    def _targets(self, s, threats):
        """Whom she may attack: before Daniel's tick no enemy lord, also not one who comes to her."""
        early = s["tick"] < NO_LORD_ATTACK_BEFORE
        within = [u for u in threats if u["nr"] not in self.out_of_reach]
        return [u for u in within if not (early and u["type"] == LORD)]

    def _help(self, s, threats, taken):
        """Help for an ally: as many melee units as he is short of against the enemy fighters at his keep - the ones
        who stand at home first, then the nearest of a host that has not arrived yet. Nobody when he holds his own.
        What he is short of is reckoned as a fight: the fewest of her swordsmen that win against the enemies at his
        keep beside his own fighters there, his lord among them (battle.needed). Until 25.12.2026 heads were
        counted against heads - in Daniel's match of that noon ten enemies stood at his keep beside nine of his own,
        and each of her places sent "1 von 45 Nahkämpfern". Without the kinds of the units: heads, as before."""
        melee, positions, home = s["army"]["melee"], s["positions"], s["home"]
        beside_him = s.get("guard_kinds", {})

        def lacking(place, found):
            if place not in beside_him:
                return len(found) - s.get("guards", {}).get(place, 0)
            his = {}
            for foe in found:
                his[foe["type"]] = his.get(foe["type"], 0) + 1
            return battle.needed(his, ARAB_SWORDSMAN, FIGHT, beside=beside_him[place])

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
        marching, spare = [], 0
        if self.party and not self.party["arrived"]:
            enemy = self.party["goal"][1]
            marching = [nr for nr in self.party["units"] if nr not in taken and nr not in going]
            with_her = s.get("allies_at", {}).get(enemy, 0)
            spare = max(0, len(marching) + with_her - strike_size(s, enemy))

        def nearest(units):
            return sorted(units, key=lambda nr: (distance(positions[nr], tile), nr))

        at_home = [
            nr
            for nr in melee
            if nr not in taken
            and nr not in going
            and nr not in marching
            and distance(positions[nr], home) <= HOME_RADIUS
        ]
        fresh = nearest(at_home) + nearest(marching)[:spare]
        going += fresh[: max(0, short[ally] - len(going))]
        if not going:
            self.helpers = None
            return []
        if helped != ally:
            self.helpers = {"goal": ("help", ally), "units": going, "arrived": False}
        self.helpers["units"] = going
        taken.update(going)
        if self.party:
            self.party["units"] = [nr for nr in self.party["units"] if nr not in going]
            if not self.party["units"]:
                self.party = None
        if not self._arrived(s, self.helpers, tile):
            return [(going, self._order(s, "help", "move", tile, "ally_threatened", ally))]
        foe = self._prey(ally, threats[ally])
        return [(going, self._order(s, "help", "attack", foe, "threat_at_ally", ally))]

    def _campaign(self, s, taken, busy=False):
        """Her host: [(units, order)]. It sets off when the reckoning of the fight says it wins at his castle, with
        the fighters of an ally at that enemy's keep counted in, and is at least as many as she goes against a lord
        with. On its way and at the tile where it gathers before his castle - outside his arrows - it looks again:
        when the reckoning says it does not win there now, it turns back. Only the assault itself is not broken off:
        from the order to go at his lord on, losses do not turn it around, and no defender takes it off him.
        Team probe 24 (25.12.2026): 24 swordsmen gathered half the way, the reckoning said "not enough" against
        24 swordsmen, 9 archers and his lord - and the rule of the evening before, "past half the way she goes
        on", sent them in. All 24 fell; he had 14 swordsmen left (reckoned: 15).
        An assault whose men all stand idle where they got the order to go at him has ended. That order goes out
        once more - an order the game dropped looks the same. When they stand idle again she reckons anew: what is
        left of a lost assault turns back; a host that would win and cannot get at him goes home, and none sets off
        against him while he stands at that tile (the fourth checker's Q3 and Q6, 25.12.2026: with one man shot her
        host stood before his keep for the rest of the match; and one late order marked a lord as out of reach).
        Tried twice and taken out again that morning: to ask for as many more men as his castle took more at her
        turning back than at her setting off. As a part of the host she raises it made two players of her kind
        raise each other to 83 and 56 swordsmen (team probe 26); as a gate before setting off it was a dead end -
        she recruits to what her reckoning asks for and never had the men on top (the fourth checker's Q1 and Q2)."""
        free = [nr for nr in s["army"]["melee"] if nr not in taken]
        if not s["enemies"] or s["tick"] < NO_LORD_ATTACK_BEFORE or defends_only(s):
            # no host before Daniel's tick, and none at all while she only defends (her stance)
            self.party = None
            return []
        enemy = self._goal(s)
        keep, home = s["keeps"][enemy], s["home"]
        with_her = s.get("allies_at", {}).get(enemy, 0)
        if self._spent(s, ("march", enemy), free):
            self.party = None
        odds = self._odds(s, free, enemy)
        # with the reckoning of the fight: the fewest she goes against a lord with, and the reckoning has to say
        # she wins; without it (no list of units), as many heads as stand at his castle
        heads = strike_size(s, enemy) if odds is None else ATTACK_SIZE
        # a new host only while nobody of hers fights at home or helps an ally, and not in the game month in which
        # one has turned back from him: with his garrison at 22 and 26 in turn her host got "march" and "guard" at
        # alternate pictures (the third checker's P11; team probe 21: set off at tick 13530, back at 13591)
        month = s["tick"] // MONTH_TICKS
        back = self.turned.get(enemy)
        # in that game month only a bigger host sets off against him
        again = back is not None and back[0] == month and len(free) <= back[1]
        # and not against a lord her men stood before and could not get at, while he stands at that tile
        # - unless she comes with more men than stood before him then (the fifth checker's S6: with every enemy
        # walled she never attacked again, for the rest of the match)
        stuck = enemy in self.walled and len(free) <= self.walled[enemy][1]
        # nor while an army comes at her that the men she would leave at home do not beat (outmatched_at_home)
        pinned = outmatched_at_home(s, free)
        fresh = not busy and odds is not False and not again and not stuck and not pinned
        marching = bool(self.party) and self.party["goal"] == ("march", enemy)
        if pinned and not fresh and not marching and len(free) + with_her >= heads:
            if not busy and odds is not False and not again and not stuck:
                coming = s.get("approaching", {})
                worst = max(coming, key=lambda place: (coming[place], -place))
                self.kept_home = (worst, coming[worst])
        party = self._send(("march", enemy), free, with_her, heads, fresh)
        if party is None:
            return []
        lord = s["enemy_lords"].get(enemy)
        stalled = (
            bool(self.party.get("assault"))
            and lord is not None
            and self._idle_before(s, party, lord)
        )
        if stalled and not self.party.get("asked_again"):
            self.party["asked_again"] = True
            for nr in party:
                self.given.pop(nr, None)  # the same order counts as new: it goes out once more
            stalled = False
        if stalled and self._odds(s, party, enemy) is not False:
            self.walled[enemy] = (s.get("lord_tiles", {}).get(enemy), len(party))
            stuck = True
        if stuck:
            self.party = None
            self.turned[enemy] = (month, len(party))
            return [
                (party, self._order(s, "guard", "guard", beside(home), "lord_out_of_reach", enemy))
            ]
        if stalled or not self.party.get("assault"):
            # fewer than stand at his castle now - not fewer than she set off with: a host of 24 that had lost one
            # man turned back from 11 defenders (team probe 20, 25.12.2026)
            there = s.get("defence", {}).get(enemy, s["enemy_fighters"].get(enemy, 0))
            odds = self._odds(s, party, enemy)
            if (len(party) + with_her < there) if odds is None else not odds:
                self.party = None
                self.turned[enemy] = (month, len(party))
                order = self._order(s, "guard", "guard", beside(home), "outnumbered", enemy)
                return [(party, order)]
        # once the assault has begun his lord stays the goal (Daniel 24.11.2026: the lord is priority number one):
        # a defender near her host no longer takes the whole host off him. Her records of four assaults in the long
        # probes of 25.12.2026 (team probes 34, 35 and 37): one order to go at his lord, then 6 to 15 orders
        # "everybody at this one defender" while he recruited - 64 swordsmen became 24, 30 became 20, and no lord
        # fell in any probe. By her own table 24 swordsmen at a lord alone fell him in about 60 ticks
        in_assault = bool(self.party.get("assault")) and lord is not None
        foe = None if in_assault else self._foe(s, party)
        if foe is not None:
            # after a fight the order to go at his lord is a new one and may be given once more: with one re-order
            # for the life of a host a later order the game dropped read as "out of reach" (the fifth checker's S7)
            self.party["asked_again"] = False
            return [(party, self._order(s, "clash", "attack", foe, "enemy_on_the_way", enemy))]
        tile = staging_tile(home, keep, s.get("shooters", ()))
        if not self._arrived(s, self.party, tile):
            why = "with_the_ally" if with_her else "strong_enough"
            return [(party, self._order(s, "march", "move", tile, why, enemy))]
        self.party["assault"] = True  # from here on she goes on
        if lord is None:
            return [(party, self._order(s, "march", "move", beside(keep), "lord_not_seen", enemy))]
        return [(party, self._order(s, "assault", "attack", lord, "lord_in_reach", enemy))]

    def _raid(self, s):
        """Her slaves: [(they, their order)], an order for each building they go at. Once her host has come to its
        tile before an enemy's castle they all attack his granary - nearest to her own keep first where he has
        several. Else each slave lights a building of his own: one of an enemy's economy that nobody guards
        (unguarded: no fighter of his stands at it and no shooter of his reaches it), that no other place of hers
        goes at (`claimed`), and whose way from where the slave stands no shooter of his reaches either
        (watch.exposed over `dangers`: his melee fighters count with the tiles within which they go for an enemy) -
        the nearest to her keep first. Slaves without a building stand at her keep.
        A slave who is under way looks at every view at the next AHEAD tiles before him, without a margin: he goes on
        while nobody reaches them and his building is open; when somebody has come to stand at it he takes another
        one whose way is clear, or, while it is still more than AHEAD tiles off, goes on towards it - whoever
        stands there now may be gone by then. Only a danger just before him turns him home. With all of his way
        and its margin asked anew at every view a shooter who stepped 3 tiles to and fro at the edge of his reach
        sent him off and home again at 12 of 12 views (the seventh checker's U8).
        Daniel 25.12.2026, watching her raid: "[his words, kept local]"; 18.11.2026: "es sollte nur so viel drauf wie es braucht"; and of the way, the
        same day: "[his words, kept local]" - until
        then all her slaves went at ONE building, both of her places at the same one, and only the building's own
        tile was asked about. By the game's table one arrow kills a slave."""
        slaves, party = s["army"]["raiders"], self.party
        if party and party["goal"][0] == "march" and party["arrived"]:
            stores = s["stores"].get(party["goal"][1])
            if stores:
                enemy = party["goal"][1]
                self.lit = {}
                order = self._order(s, "raid", "burn", stores[0], "host_at_the_enemy", enemy)
                return [(slaves, order)]
        positions, who = s["positions"], dangers(s)
        elsewhere = s.get("claimed", ())
        open_to_her = [found for found in s.get("unguarded", ()) if found[0] not in elsewhere]
        at = {number: (owner, tile) for number, owner, tile in open_to_her}
        standing = {
            **s.get("raided", {}),
            **at,
        }  # every building of theirs, also one that is guarded now

        def clear(nr, tile):
            return watch.exposed(positions[nr], tile, who)[0] == 0

        def goes_on(nr, tile):
            first = watch.exposed(positions[nr], tile, who, margin=0)[1]
            return first is None or first > AHEAD

        going = {
            nr: number
            for nr, number in self.lit.items()
            if nr in slaves and number in at and goes_on(nr, at[number][1])
        }
        taken = set(going.values())
        for nr in slaves:
            if nr in going:
                continue
            goal = next(
                (
                    number
                    for number, _owner, tile in open_to_her
                    if number not in taken and clear(nr, tile)
                ),
                None,
            )
            old = self.lit.get(nr)
            if goal is None and old in standing and old not in taken and old not in elsewhere:
                tile = standing[old][1]
                if distance(positions[nr], tile) > AHEAD and goes_on(nr, tile):
                    goal = old
            if goal is not None:
                going[nr] = goal
                taken.add(goal)
        self.lit = going
        plan = []
        for number in [one[0] for one in open_to_her if one[0] in taken] + sorted(taken - set(at)):
            squad = sorted(nr for nr, goal in going.items() if goal == number)
            owner = standing[number][0]
            order = self._order(s, "raid", "burn", number, "unguarded_building", owner)
            plan.append((squad, order))
        rest = [nr for nr in slaves if nr not in going]
        plan.append((rest, self._order(s, "guard", "guard", s["home"], "guard_home", s["me"])))
        return plan

    def plan_raids(self):
        """The slaves that go to light a building now, building by building: [[slaves]] - for her starter's line."""
        buildings = {}
        for nr, number in self.lit.items():
            buildings.setdefault(number, []).append(nr)
        return [sorted(squad) for _number, squad in sorted(buildings.items())]

    def _foe(self, s, party):
        """The enemy fighter her host goes for on its way: the one it fights already while he is near, else the
        nearest to the middle of the host within CLASH tiles. None when nobody is that near - then it walks on."""
        here, slaves = centre(party, s["positions"]), s.get("slaves", ())
        close = {
            nr: tile
            for nr, tile in s["hostile"].items()
            if distance(tile, here) <= CLASH and nr not in self.out_of_reach and nr not in slaves
        }
        if self.foe not in close:
            self.foe = min(close, key=lambda nr: (distance(close[nr], here), nr), default=None)
        return self.foe

    def _goal(self, s):
        """The enemy her host goes against: the one it has set off against while his keep stands, else her target."""
        party = self.party
        if party and party["goal"][0] == "march" and party["goal"][1] in s["enemies"]:
            return party["goal"][1]
        return target(s)

    def _spent(self, s, goal, free):
        """True when the party with this goal will not do what it was sent for and a whole new host stands beside what
        is left of it: it has not come to its tile, or everybody left of it stands with nothing to do. Else one man
        stuck on the way, or the last one left of a lost assault, would keep all the others at home for good."""
        if not self.party or self.party["goal"] != goal:
            return False
        alive = [nr for nr in self.party["units"] if nr in free]
        if len(free) - len(alive) < strike_size(s, goal[1]):
            return False
        return not self.party["arrived"] or all(nr in s["idle"] for nr in alive)

    def _send(self, goal, free, with_her, wanted, whole=True):
        """The living units of the party with this goal; else every free melee unit as a new party, when they and the
        ally's fighters there are as many as it takes. None when there is nobody to send. `whole`: none of her men is
        busy elsewhere - only then a new party sets off: with her men at home after one slave, the single man who
        stood away from her keep marched against a castle alone (team probe 19, 25.12.2026)."""
        if self.party and self.party["goal"] == goal:
            alive = [nr for nr in self.party["units"] if nr in free]
            if alive:
                self.party["units"] = alive
                return alive
        self.party = None
        if not free or not whole or len(free) + with_her < wanted:
            return None
        self.party = {"goal": goal, "units": list(free), "arrived": False}
        return list(free)

    def _idle_before(self, s, party, lord):
        """Whether her host stands before his lord with nothing to do: every man of it stands idle at the tile where
        he got the order to go at him, after the game has had that order (as _weed tells it of an enemy fighter - a
        lord at his own keep is not in that list)."""
        since = self.struck.get(lord)
        if since is None or s["tick"] - since[0] < QUEUE_STEP * since[1]:
            return False
        return all(
            self.given.get(nr) == ("attack", lord)
            and nr in s["idle"]
            and s["positions"].get(nr) == self.stood.get(nr)
            for nr in party
        )

    def _odds(self, s, units, enemy):
        """Whether these units of hers, with the fighters of her allies at his keep, win against who stands at his
        castle - by the reckoning of a fight (battle.py). None while she has no list of the units."""
        kinds, there = s.get("kinds"), garrison(s, enemy)
        if not kinds or there is None:
            return None
        mine = dict(s.get("allies_at_kinds", {}).get(enemy, {}))
        for nr in units:
            mine[kinds[nr]] = mine.get(kinds[nr], 0) + 1
        return battle.wins(mine, there, FIGHT)

    def _arrived(self, s, group, tile):
        """Whether a party has been at the tile. It stays true: fighting leads the party away from there again."""
        here = centre(group["units"], s["positions"])
        group["arrived"] = group["arrived"] or distance(here, tile) <= ARRIVED
        return group["arrived"]

    def _douse(self, s, taken, seen=()):
        """Against the slaves of an enemy at her buildings: as many of her melee units as there are slaves - the
        ones at home who are nearest to them -, all at the slave nearest to her keep. The rest stay where they
        are: a handful of slaves does not empty her keep."""
        # `seen`: the slaves a man of hers goes for already
        gone = set(self.out_of_reach) | set(seen)
        torches = [u for u in s.get("torches", ()) if u["nr"] not in gone]
        if not torches:
            return []
        positions, home = s["positions"], s["home"]
        first = min(torches, key=lambda u: (distance((u["x"], u["y"]), home), u["nr"]))
        there = (first["x"], first["y"])
        out = (
            set(self.party["units"]) if self.party else set()
        )  # her host, also while it is still near her keep
        free = [
            nr
            for nr in s["army"]["melee"]
            if nr not in taken and nr not in out and distance(positions[nr], home) <= HOME_RADIUS
        ]
        nearest = sorted(free, key=lambda nr: (distance(positions[nr], there), nr))
        squad = sorted(nearest[: len(torches)])
        if not squad:
            return []
        taken.update(squad)
        order = self._order(s, "defend", "attack", first["nr"], "torch_at_home", first["owner"])
        return [(squad, order)]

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
