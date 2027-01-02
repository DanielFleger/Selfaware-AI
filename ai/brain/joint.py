"""All her places at one lord at the same time.

Around a strong lord stand more men than one place of hers has against him for a long time. In probe 28 (27.12.2026) two places
sent their men at a Wolf and a Saladin in parcels of 2 to 29, and in 20,000 ticks neither fell. The same match played anew, with the
walls of these castles: both places keep their men at home until tick 3,000 and go at one of them together. Then Saladin falls in 11 of
11 matches, by tick 5,960 at the latest, and the Wolf in 8 of 11, by tick 8,016 (belege/2026-12-27_klettern/daten/wolf64/mauern, b4_alle_5* and
b4_alle_4*). Twice the men lose far less than half as much each: whoever of his falls early shoots at nobody any more. So there is one
storm more to choose from than aims.py knows. In 32 matches against two Snakes played anew the second lord falls 472 ticks earlier with it
(give or take 329; ergebnisse/k76_schlangen.txt there); at the Wolf, where she chooses it by herself, he falls in 1 of 6 instead of 0 of 6
(k64_wolf_saladin_selbst_entschieden.txt):

  who         everybody who waits at the keep of a place of hers, and whom these can raise until then; and whoever waits in the field,
              where a lord has fallen to them (Home, strike.Camp)
  when        now, with all who are there - or as soon as all of them are as many as it takes (ready), when that brings more for a tick.
              When they set off now it may begin as soon as those who have the shortest way are there: the others come after them
              (begins, late). Until 28.12.2026 it began with the last of them, and so 43 men who had just felled a lord 60 tiles away
              counted as if they had to come from her keep
  worth it    when it brings more for a tick than all of these places do otherwise, each by itself (each)
  which lord  the place with the lowest number says it (says), and the others go with it
  the way     each from where it waits, as soon as all of them are there (Strikes._due). Before his castle they wait for each other out
              of sight, as all who come from two places do (strike.py)

Nothing here talks to the game. aims.py reckons, strike.py asks and leads them."""

import math
import typing


class Home(typing.NamedTuple):
    """What one place of hers can bring to a storm of all of them, as the others hear it: those at its keep, or men of it who wait in the
    field (`s["camps"]`: {place: [Home]})."""

    men: float  # the assassins who wait there: what they are worth (strength)
    at: tuple  # the tile there
    means: dict | None = None  # what it has for more of them (aims.wait)
    reaches: tuple = ()  # the enemies to whose lords its men find a way without slaves
    rate: float = 0.0  # the gold for a tick of the best this place can do by itself
    lords: dict = {}  # and what of that is for a lord (lords)
    says: int | None = None  # the enemy at whose lord it wants all of them to go


# In steps of so many ticks does she look for the moment at which enough of them are there, when some fall in the meantime. source: own
# choice SAI 28.12.2026 - it changes how exactly that moment is found, not what counts
STRIDE = 100


def raised(means, ticks, costs):
    """How many more men a place can have in so many ticks: aims.wait() asks it the other way round."""
    if not means:
        return 0
    by_gold = (means["gold"] + ticks * max(0.0, means["income"])) / costs
    by_men = means["fire"] + (ticks / means["arrivals"] if means["arrivals"] else 0)
    return max(0, math.floor(min(by_gold, by_men)))


def ready(number, homes, costs, latest, falls=0.0):
    """In how many ticks all of these places together have so many men, math.inf when it is later than `latest`. `falls`: so many men
    a tick fall in the meantime where they wait for the others."""

    def have(ticks):
        return sum(home.men + raised(home.means, ticks, costs) for home in homes) - falls * ticks

    if have(0) >= number:
        return 0
    early, late = 0, math.ceil(latest)
    if falls:  # there may be fewer again later: the first moment at which it is enough
        late = next((ticks for ticks in range(STRIDE, late, STRIDE) if have(ticks) >= number), late)
        early = max(0, late - STRIDE)
    if have(late) < number:
        return math.inf
    while late - early > 1:
        middle = (early + late) // 2
        early, late = (early, middle) if have(middle) >= number else (middle, late)
    return late


def with_her(s, enemy):
    """[Home] of all whose men get at this lord, without those at her own keep: her other places, and whoever waits in the field."""
    homes = [home for _, home in sorted((s.get("homes") or {}).items())]
    camps = [camp for _, those in sorted((s.get("camps") or {}).items()) for camp in those]
    return [home for home in homes + camps if enemy in home.reaches]


def said(s):
    """(whether she is the one who says at which lord all of them go, and otherwise which enemy she has been told)."""
    homes = s.get("homes") or {}
    first = min(homes, default=s["me"])
    return first >= s["me"], homes[first].says if first < s["me"] else None


def lords(plan):
    """{enemy: the gold for a tick of his lord} in what a place does by itself (aims.Plan)."""
    return {aim.enemy: aim.rate for aim in (plan.now, plan.more) if aim and aim.what == "lord"}


def each(places):
    """The gold for a tick of all her places when each does what is best for itself, [(what that brings, lords() of it)]. When two of
    them would go at the same lord he falls only once: the better one of them counts. Both counted until 27.12.2026. In probe 47
    only one lord was left. Place 2 set off for him by itself with 39 men at tick 12,558 while 30 waited at place 3, stood 1,500
    ticks before his castle, and he fell at 19,316."""
    others, once = 0.0, {}
    for rate, at_lords in places:
        others += max(0.0, rate - sum(at_lords.values()))
        for enemy, brings in at_lords.items():
            once[enemy] = max(once.get(enemy, 0.0), brings)
    return others + sum(once.values())


def storms(aims, reckons, s, enemy, have, helpers):
    """[(the gold it brings for a tick, aims.Aim)] of all her places at this lord, each with another number of men. The Aim is the part
    of the place that asks: `men` at its keep, `every` of all of them; what it brings and costs is the share of these and of its men
    in the field. `aims`: the module, `reckons`: its Aims."""
    others = with_her(s, enemy)
    lord = (s.get("enemy_lords") or {}).get(enemy)
    way = None if lord in s.get("unreachable", ()) else reckons.way(s, enemy, s["home"])
    if not others or not s.get("means") or way is None or way.opening:
        return []  # nobody to go with, no way in, or one that slaves have to open: that is reckoned for one place
    costs, runs, keep = aims.assassin.COSTS, reckons.pace(s, s["home"]), s["keeps"][enemy]
    homes = [Home(have, tuple(s["home"]), s["means"]), *others]
    camps = (s.get("camps") or {}).get(s["me"], ())
    field = sum(camp.men for camp in camps if enemy in camp.reaches)
    paces = [runs if home.means else aims.assassin.PACE for home in homes]
    walks = [aims.reaches(way, runs)]
    walks += [
        aims.apart(home.at, keep) * pace * aims.assassin.WINDING
        for home, pace in zip(others, paces[1:], strict=True)
    ]
    walk = max(walks)
    worth = aims.prize(s, enemy, reckons.stopped(s, enemy))
    pace = together(paces, [home.men for home in homes])
    needs = reckons.needs(reckons.castle(s, enemy, way.entry, s["tick"] + walk, pace=pace, draws=True), enemy)
    numbers = {*needs, *(needs[-1] + more for more in aims.MORE)} if needs else ()
    times = {ready(number - helpers, homes, costs, aims.PAYS_BACK) for number in numbers}
    # Whoever is raised with the gold she has is there at her next look at the earliest. Until 27.12.2026 those counted as there
    # already, and she waited for them: then there was gold for the next ones. In probe 47, played on from the first lord's fall, she had
    # 48 men for the second one at the first look after it, wanted 58, then 53, 54 and 58, and had not set off 1,100 ticks later
    times = {0, *(max(1, s.get("soon", 0), waits) for waits in times if waits < math.inf)}
    found, looked_at = [], set()
    for waits in sorted(times) if needs else ():
        men = [home.men + (raised(home.means, waits, costs) if waits else 0) for home in homes]
        every = math.floor(sum(men))
        if men[0] + field < 1 or every in looked_at:
            continue  # she has nobody to send: the others do it without her. Or all of them are there at once for another number
        looked_at.add(every)
        means, pace = [home.means for home in homes if home.means], together(paces, men)
        for goes in begins(walks, men) if not waits else [walk]:
            castle = reckons.castle(
                s, enemy, way.entry, s["tick"] + goes + waits, pace=pace, draws=True
            )
            troop = castle.fresh(helpers + every - sum(late(walks, men, goes, pace).values()))
            for steps, number in late(walks, men, goes, pace).items():
                troop += [(-steps, aims.FULL)] * number
            _, chance, lost, ticks = reckons.expect(castle, troop, worth, planned=True)
            work = goes + ticks
            costs_her = aims.missed(s, enemy, every + helpers, chance, lost)
            rate = 1 / aims.over(means, waits, work, chance, costs_her)
            if helpers:
                troop = castle.fresh(helpers)
                _, likely, falls, ticks = reckons.expect(castle, troop, worth, planned=True)
                costs_her = aims.missed(s, enemy, helpers, likely, falls)
                rate -= 1 / aims.over(means, 0, goes + ticks, likely, costs_her)
                lost -= falls
            gold, lost = worth * max(0.0, rate) * (waits + work), max(0.0, lost)
            for home, its in zip(homes, men, strict=True):
                gold -= aims.holds_up({"means": home.means}, its - home.men)
            part = (men[0] + field) / every
            aim = aims.Aim(enemy, "lord", men[0], gold * part, work, chance, lost * part, waits)
            found.append((gold / max(1.0, waits + work), aim._replace(every=every + helpers)))
    return found


def together(paces, men):
    """The ticks all of them need for a tile on the way in to him: that of most of them. Whoever waits in the field has been sent at an
    enemy already, and walks. Until 28.12.2026 he was reckoned at the pace of recruits, who run, when nobody of hers at home
    had been sent anywhere yet - so mostly right after a storm: 60 tiles in 893 ticks instead of 1,152 (repro4_pace_of_a_camp.py
    in belege/2026-12-27_klicken/pruefer14)."""
    share = {}
    for pace, its in zip(paces, men, strict=True):
        share[pace] = share.get(pace, 0) + its
    return max(share, key=lambda pace: (share[pace], pace))


def begins(walks, men):
    """The moments at which a storm may begin when all of them set off now: when those from one place are there, and when those from the
    farthest one are. `walks`: the ticks each of these places is away from him, `men`: how many come from it."""
    return sorted({walk for walk, its in zip(walks, men, strict=True) if its >= 1})


def late(walks, men, begin, pace):
    """{so many steps behind: how many} of those who are not there yet when it begins in so many ticks: they come after the others."""
    found = {}
    for walk, its in zip(walks, men, strict=True):
        steps, number = math.ceil((walk - begin) / pace), math.floor(its)
        if steps > 0 and number:
            found[steps] = found.get(steps, 0) + number
    return found


def plan(aims, reckons, s, have, out, alone, kept=None, anew=None):
    """What this place does (aims.Plan): `alone`, the best it can do by itself, or its part of a storm of all her places. `out`:
    {enemy: aims.Others}, who is on the way to him or at him already. `kept` {enemy: storms()}: what she found last, for all but those in
    `anew` (aims.Aims.choose)."""
    kept = {} if kept is None else kept
    (leads, told), best = said(s), (0.0, None)
    for enemy in s["enemies"]:
        if enemy not in s["keeps"] or not (leads or enemy == told):
            continue
        others = out.get(enemy, aims.NOBODY)
        if anew is None or enemy in anew or enemy not in kept:
            kept[enemy] = storms(aims, reckons, s, enemy, have, others.men)
        for rate, aim in kept[enemy]:
            best = max(best, (rate * (1 - others.gone), aim), key=lambda one: one[0])
    rate, aim = best
    homes = [*(s.get("homes") or {}).values()]
    homes += [camp for those in (s.get("camps") or {}).values() for camp in those]
    otherwise = each([(alone.rate, lords(alone)), *((home.rate, home.lords) for home in homes)])
    if aim is None or (leads and rate <= otherwise):
        return alone
    return aims.Plan(None, aim, aim.men, max(0.0, rate - otherwise), 0, aim.rate)


def all_there(s, aim, have, out):
    """Whether as many wait at her keeps and in the field as this storm takes, those who are out against him already counted in."""
    return have + sum(home.men for home in with_her(s, aim.enemy)) + out >= aim.every
