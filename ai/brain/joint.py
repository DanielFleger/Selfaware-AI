"""All her places at one lord at the same time.

Around a strong lord stand more men than one place of hers has against him for a long time. In probe 28 (27.12.2026) two places
sent their men at a Wolf and a Saladin in parcels of 2 to 29, and in 20,000 ticks neither fell. The same match played anew, with the
walls of these castles: both places keep their men at home until tick 3,000 and go at one of them together. Then Saladin falls in 11 of
11 matches, by tick 5,960 at the latest, and the Wolf in 8 of 11, by tick 8,016 (belege/2026-12-27_klettern/daten/wolf64/mauern, b4_alle_5* and
b4_alle_4*). Twice the men lose far less than half as much each: whoever of his falls early shoots at nobody any more. So there is one
storm more to choose from than aims.py knows. In 32 matches against two Snakes played anew the second lord falls 472 ticks earlier with it
(give or take 329; ergebnisse/k76_schlangen.txt there); at the Wolf, where she chooses it by herself, he falls in 1 of 6 instead of 0 of 6
(k64_wolf_saladin_selbst_entschieden.txt):

  who         everybody who waits at the keep of a place of hers, and whom these can raise until then (Home)
  when        at the first tick at which all of them are as many as it takes (ready)
  worth it    when it brings more for a tick than all of these places do otherwise, each by itself
  which lord  the place with the lowest number says it (says), and the others go with it
  the way     each from its own keep, as soon as all of them are there (Strikes._due). Before his castle they wait for each other out
              of sight, as all who come from two places do (strike.py)

Nothing here talks to the game. aims.py reckons, strike.py asks and leads them."""

import math
import typing


class Home(typing.NamedTuple):
    """What one place of hers can bring to a storm of all of them, as the others hear it."""

    men: float  # the assassins who wait at its keep: what they are worth (strength)
    at: tuple  # the tile there
    means: dict | None = None  # what it has for more of them (aims.wait)
    reaches: tuple = ()  # the enemies to whose lords its men find a way without slaves
    rate: float = 0.0  # the gold for a tick of the best this place can do by itself
    says: int | None = None  # the enemy at whose lord it wants all of them to go


def raised(means, ticks, costs):
    """How many more men a place can have in so many ticks: aims.wait() asks it the other way round."""
    if not means:
        return 0
    by_gold = (means["gold"] + ticks * max(0.0, means["income"])) / costs
    by_men = means["fire"] + (ticks / means["arrivals"] if means["arrivals"] else 0)
    return max(0, math.floor(min(by_gold, by_men)))


def ready(number, homes, costs, latest):
    """In how many ticks all of these places together have so many men, math.inf when it is later than `latest`."""

    def have(ticks):
        return sum(home.men + raised(home.means, ticks, costs) for home in homes)

    if have(0) >= number:
        return 0
    early, late = 0, math.ceil(latest)
    if have(late) < number:
        return math.inf
    while late - early > 1:
        middle = (early + late) // 2
        early, late = (early, middle) if have(middle) >= number else (middle, late)
    return late


def with_her(s, enemy):
    """[Home] of her other places whose men get at this lord."""
    return [home for _, home in sorted((s.get("homes") or {}).items()) if enemy in home.reaches]


def said(s):
    """(whether she is the one who says at which lord all of them go, and otherwise which enemy she has been told)."""
    homes = s.get("homes") or {}
    first = min(homes, default=s["me"])
    return first >= s["me"], homes[first].says if first < s["me"] else None


def storms(aims, reckons, s, enemy, have, helpers):
    """[(the gold it brings for a tick, aims.Aim)] of all her places at this lord, each with another number of men. The Aim is the part
    of the place that asks: `men` of its own, and `every` of all of them. `aims`: the module, `reckons`: its Aims."""
    others = with_her(s, enemy)
    lord = (s.get("enemy_lords") or {}).get(enemy)
    way = None if lord in s.get("unreachable", ()) else reckons.way(s, enemy, s["home"])
    if not others or not s.get("means") or way is None or way.opening:
        return []  # nobody to go with, no way in, or one that slaves have to open: that is reckoned for one place
    costs, pace, keep = aims.assassin.COSTS, reckons.pace(s, s["home"]), s["keeps"][enemy]
    homes = [Home(have, tuple(s["home"]), s["means"]), *others]
    walk = aims.reaches(way, pace)
    for home in others:
        walk = max(walk, aims.apart(home.at, keep) * pace * aims.assassin.WINDING)
    worth = aims.prize(s, enemy, reckons.stopped(s, enemy))
    there = reckons.castle(s, enemy, way.entry, s["tick"] + walk, pace=pace)
    needs = []
    for fear, share in zip(reckons.luck, aims.HIDDEN, strict=True):
        needs.append(there.needed(fear, share=share, least=needs[-1] if needs else 1))
        if needs[-1] is None:
            needs.pop()
            break
    found, looked_at = [], set()
    for number in sorted({*needs, *(needs[-1] + more for more in aims.MORE)} if needs else ()):
        waits = ready(number - helpers, homes, costs, aims.PAYS_BACK)
        if waits == math.inf:
            break
        men = [home.men + raised(home.means, waits, costs) for home in homes]
        every, then = math.floor(sum(men)), s["tick"] + walk + waits
        if men[0] < 1 or every in looked_at:
            continue  # she has nobody to send: the others do it without her. Or all of them are there at once for another number
        looked_at.add(every)
        castle = reckons.castle(s, enemy, way.entry, then, men[0] - have, pace=pace)
        gold, chance, lost, ticks = reckons.expect(castle, castle.fresh(every + helpers), worth)
        if helpers:
            without = reckons.expect(castle, castle.fresh(helpers), worth)
            gold, lost = gold - without[0], max(0.0, lost - without[2])
        work = walk + ticks
        for home, its in zip(homes, men, strict=True):
            means = {"means": home.means}
            gold -= aims.rent(its, work, within=aims.back(means))
            gold -= aims.holds_up(means, its - home.men)
        part = men[0] / every
        aim = aims.Aim(enemy, "lord", men[0], gold * part, work, chance, lost * part, waits)
        found.append((gold / max(1.0, waits + work), aim._replace(every=every + helpers)))
    return found


def plan(aims, reckons, s, have, out, alone):
    """What this place does (aims.Plan): `alone`, the best it can do by itself, or its part of a storm of all her places. `out`:
    {enemy: aims.Others}, who is on the way to him or at him already."""
    (leads, told), best = said(s), (0.0, None)
    for enemy in s["enemies"]:
        if enemy not in s["keeps"] or not (leads or enemy == told):
            continue
        others = out.get(enemy, aims.NOBODY)
        for rate, aim in storms(aims, reckons, s, enemy, have, others.men):
            best = max(best, (rate * (1 - others.gone), aim), key=lambda one: one[0])
    rate, aim = best
    otherwise = alone.rate + sum(home.rate for home in (s.get("homes") or {}).values())
    if aim is None or (leads and rate <= otherwise):
        return alone
    return aims.Plan(None, aim, aim.men, max(0.0, rate - otherwise), 0, aim.rate)


def all_there(s, aim, have, out):
    """Whether as many wait at her keeps as this storm takes, those who are out against him already counted in."""
    return have + sum(home.men for home in with_her(s, aim.enemy)) + out >= aim.every
