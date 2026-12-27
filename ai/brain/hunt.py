"""His soldiers as something to go at: her assassins, all of them together, at a few of his who stand away from the others.

What Daniel asked for on 26.12.2026: everybody at one point, and that they see to those fighters and shooters of his who would do them
most harm. What the death of a soldier brings is what he has cost - and that a storm at his lord is worth more without him, which
is most of it: played at 32 castles, a storm of six to nine men brought half as much again once the fighters who stood outside were
gone, and more than twice as much without the shooters on the ground, too (belege/2026-12-26_raubzug, soldaten_zuerst_grenze.txt).

Three things it costs them, as in a storm (storm.py), and nothing here has a rule of its own:

  fire      on the way in, while they fight and on the way out again, by whom his shooters pick (volley.py)
  his men   who are near enough to see them come at them, too: whoever goes at one of his fighters goes at all of these
  time      theirs, which is worth something at his houses and at his lord as well

strike.py asks here, holds it against everything else there is to have, and leads them."""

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
storm = _beside("storm")
wave = _beside("wave")
assassin = aims.assassin
ASSASSIN, SHOOTERS, FIGHT = assassin.ASSASSIN, assassin.SHOOTERS, assassin.FIGHT
FULL, GOLD, PACE = assassin.FULL, assassin.GOLD, assassin.PACE

# Those of his who stand so near to the one they go at are at hand for the next blow. source: ai/brain/strike.py HELP
NEAR = 8
# source: own choice SAI 27.12.2026 - ticks; a fight that is not over by then is lost
LONGEST = 3000
# So many times the ticks and the losses reckoned here does a hunt really take: his soldiers do not stand and wait, and those who went
# after them are scattered in front of his castle. source: belege/2026-12-26_raubzug/jagd_bis_sturm.txt (27.12.2026): 50 hunts of ten men and more
# in the team probes 32 to 61, from when they began until these men stormed or 5,000 ticks had passed: 2,302 ticks instead of 1,269,
# 5.0 men lost instead of 2.3. In team probe 61, 63 men stood ready at Saladin's castle at tick 4,829 and went after ten soldiers of his
# instead, for 6 men by this reckoning. 25 fell, and 38 went at him 4,000 ticks later
LONGER, DEARER = 1.8, 2.2


class Hunt(typing.NamedTuple):
    """All of them at some of his soldiers."""

    at: tuple  # at whom they are told to go, the one they come to first at the head
    falls: frozenset  # who of his falls: these, and those who come at them
    gain: float  # what his dead have cost him less what it costs her, in gold
    lost: float  # the health it costs her
    ticks: float  # until they can do something else
    way: list  # the tiles there
    last: int  # the number of the last one out of sight


def clash(health, his, sees, fear=1.0):
    """(whether they win, after how many ticks it is over, the health it costs them): assassins who have so much health together
    against these soldiers {kind: number}, every one of whom has found somebody, under the fire of the shooters `sees`."""
    table, melee = FIGHT["health"], FIGHT["melee"]
    pools = {kind: number * table[kind] for kind, number in his.items()}
    left = health
    for ticks in range(0, LONGEST, PACE):
        if not pools:
            return True, ticks, health - left
        men = math.ceil(left / FULL)
        stand = {kind: math.ceil(points / table[kind]) for kind, points in pools.items()}
        all_of_his = sum(stand.values())
        takes = sum(number * melee[kind][ASSASSIN] for kind, number in stand.items())
        takes += volley.alone(sees, men)
        for kind, number in stand.items():
            pools[kind] -= PACE * men * number / all_of_his * melee[ASSASSIN][kind]
        pools = {kind: points for kind, points in pools.items() if points > 0}
        left -= PACE * takes * fear
        if left <= 0:
            return False, ticks + PACE, health
    return False, LONGEST, health


volley = storm.volley


def hunts(scene, tree, lord, foes, kinds, men, luck=(1.0,)):
    """[Hunt] at everybody of his {unit: tile} to whom the ways of this tree lead, each with those who stand near him, the one that
    brings most for its time first. `kinds`: {unit: kind}; `lord`: the tile of his lord; `men`: the health of each of hers; `luck`:
    so many times the losses she reckons does it cost, from good luck to bad. What more often than not they would lose is not
    among them."""
    foes = {nr: tile for nr, tile in foes.items() if kinds.get(nr) in FIGHT["melee"][ASSASSIN]}
    ends = {}
    for nr, tile in foes.items():
        those = [one for one in scene.strikes_at(tile) if tree.cost(one) is not None]
        if those:
            ends[nr] = min(those, key=lambda one: (tree.cost(one), one))
    fighters = {nr: (foes[nr], kinds[nr]) for nr in foes if kinds[nr] not in SHOOTERS}
    found, known = [], set()
    for first in sorted(ends, key=lambda nr: (tree.cost(ends[nr]), nr)):
        at = [nr for nr in ends if aims.apart(foes[nr], foes[first]) <= NEAR]
        way = tree.way(ends[first])
        last = max((n for n, step in enumerate(way) if scene.hidden(step)), default=0)
        entry = way[last:]
        comes = {nr for nr, one in fighters.items() if storm.comes_at(entry, lord, {nr: one})}
        falls = frozenset(at) | comes
        if falls in known:
            continue
        known.add(falls)
        one = _reckoned(scene, foes, kinds, men, luck, entry, foes[first], at, falls)
        if one:
            gain, lost, ticks = one
            at.sort(key=lambda nr: (aims.apart(foes[nr], foes[first]), nr))
            ticks = LONGER * (ticks + (len(way) - 1) * PACE + wave.AFTER)
            more = min(DEARER * lost, sum(men)) - lost
            found.append(Hunt(tuple(at), falls, gain - GOLD * more, lost + more, ticks, way, last))
    return sorted(found, key=lambda one: -one.gain / one.ticks)


def _reckoned(scene, foes, kinds, men, luck, entry, there, at, falls):
    """(gain, health lost, ticks of the fight) of a hunt, the mean of good luck and bad; None when with middling luck they lose."""
    his = {}
    for nr in falls:
        his[kinds[nr]] = his.get(kinds[nr], 0) + 1
    worth = sum(aims.SOLDIER.get(kind, 0) * number for kind, number in his.items())
    # whom they strike has something else to do than to shoot
    others = {nr: one for nr, one in scene.sees(there).items() if nr not in falls}
    others = others if scene.shows(there) else {}
    seen = [scene.sees(tile) for tile in entry[1:] if scene.shows(tile)]
    back = [{nr: one for nr, one in sees.items() if nr not in falls} for sees in seen]
    # from one of them to the next: as often as there are more of them than of hers
    gap = PACE * sum(aims.apart(foes[nr], there) for nr in at) / len(at)
    whole, found = sum(men), []
    for fear in luck:
        left = whole
        for sees in seen:
            left -= PACE * volley.alone(sees, math.ceil(left / FULL)) * fear
            if left <= 0:
                break
        won, ticks = False, 0.0
        if left > 0:
            number = math.ceil(left / FULL)
            goes = gap * (math.ceil(len(falls) / number) - 1)
            won, ticks, costs = clash(left, his, others, fear)
            left -= costs + goes * volley.alone(others, number) * fear
            ticks += goes
        for sees in back:
            if left <= 0:
                break
            left -= PACE * volley.alone(sees, math.ceil(left / FULL)) * fear
        lost = whole - max(0.0, left)
        found.append((won * worth - GOLD * lost, lost, ticks, won))
    if not sorted(found, key=lambda one: one[1])[len(found) // 2][3]:
        return None
    return tuple(sum(part) / len(found) for part in list(zip(*found, strict=True))[:3])
