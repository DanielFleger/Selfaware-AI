"""A storm at an enemy's lord, played forward before anybody goes and again at every look while it runs: whether he falls, how
long it takes, and what it costs.

With his lord a player loses everything he has. Measured on 24.12.2026 (team probe 9): his keep, his houses, his soldiers and his
people were gone at the next look. What Daniel asked for on 26.12.2026: everybody at one point, his lord, and then on to the next
enemy - and no rule with a fixed number of ours says when or with how many: it is reckoned.

All of them leave the last tile where nobody sees them at the same time and go straight at him. Four things cost them men:

  fire      his shooters pick whom they shoot at as the game has it (volley.py): each has somebody else in his sight as long as
            there are enough of them. So many men lose more than a few, but each of them less
  fighters  each of his men who fight hand to hand comes at one of them and holds him up until one of the two has fallen. Who has
            won goes on by himself: he has the order to attack his lord, and it holds. Counted in 110 records: of 564 men sent
            at a lord none stood still after such a fight (nach_dem_kampf_lord.txt). And when it is his man who has won, he
            goes after the others with what is left of him
  his lord  strikes one man beside him at a time

  flames    a house that burns beside the way, lit by her own slaves mostly, burns all of them who are there at once

Slaves who run ahead of them and draw his arrows were tried and left out: twelve of them bring as much as two men more, and cost
her twelve of her people (belege/2026-12-26_raubzug/sturm3_sklaven.txt, 6,528 storms).

Every number is the game's own (ai/catalog/fight.json) or measured. Nothing here talks to the game, and nothing here knows the
map: aims.py brings the way and the men who come at them, strike.py says who goes.

What is NOT here: whom he recruits while they come (aims.py reckons with a castle that has grown), pits and pitch - nobody sees them
(docs/FAIRNESS.md, F12)."""

import importlib.util
import math
import os
import sys
from bisect import bisect_left, bisect_right, insort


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


volley = _beside("volley")
ASSASSIN = volley.ASSASSIN

STEP = 16  # source: ai/brain/assassin.py PACE - ticks an assassin needs for a tile: one step played forward, unless he runs
# Ticks one of his fighters needs for a tile. source: belege/2026-12-26_raubzug/nachspiel_karte.py, measured in
# besatzung_im_schlag.py
HIS_PACE = 25
# A fighter of his comes at whoever is seen within so many tiles of him. source: the same file (POST)
POST = 12
# Who stands beside his lord comes out when somebody is seen within so many tiles of the lord. source: the same file (SORTIE)
SORTIE = 17
BESIDE = 6  # source: the same file - who stands so near to his lord counts as beside him
LONGEST = 6000  # source: the same folder, sturm_im_nachspiel.py - a storm that is not over by then has failed
MOST = 200  # source: own choice SAI 26.12.2026 - it changes how many men the reckoning asks about, not what it finds
# So many tiles apart on the way they count as one group his shooters see. source: own choice SAI 27.12.2026
GROUP = 2
# So many of them stand on one tile, and an arrow hits the first on its tile: of three men two are not hit. source: own choice SAI
# 27.12.2026, from treffer_im_stapel.txt and the photo of the 13 assassins of probe 17 in one block
STACK = 3
# So many tiles long is a troop that sets out from one tile, however many they are. source: 27.12.2026 - fourteen men were spread over 7
# to 11 tiles (belege/2026-12-27_klicken/lauf_streuung.py), and in probe 57 thirty-five over 8 to 11, session WEG. Until 28.12.2026
# nobody could stand on another one's tile here: 47 men were 47 tiles long before they had set off, so she did not see
# whether they stood together or not (verspaetet_67.txt in the same folder). It holds for men who set off a few from each tile
# (strike.ABREAST): in 14 matches up to 30.12.2026 a troop from ONE tile got 4 tiles longer with every 10 it walked, up to 27
LONG = 10
# More than there are ever men in one storm: a tile on the way counts for so many of their numbers (_played, _shot). source: own
# choice WEG 27.12.2026, it changes nothing in what she finds
TILE = 1 << 12


def apart(one, other):
    return max(abs(one[0] - other[0]), abs(one[1] - other[1]))


def comes_at(way, lord, foes, pace=STEP):
    """[(the step of the way at which he reaches one of them, his kind)] for the fighters {unit: (tile, kind)} who come at men on
    this way, who need `pace` ticks for a tile of it; the way ends beside the lord."""
    found = []
    for tile, kind in foes.values():
        near = (
            (at for at, here in enumerate(way) if apart(here, lord) <= SORTIE)
            if apart(tile, lord) <= BESIDE
            else (at for at, here in enumerate(way) if apart(here, tile) <= POST)
        )
        at = next(near, None)
        if at is not None:
            gap = apart(way[at], tile)
            # they walk at each other
            found.append((at + math.ceil(gap * HIS_PACE / (HIS_PACE + pace)), kind))
    return sorted(found)


class Storm:
    """One way in to one lord. `sees`: for each tile of it his shooters with a free line to a man there, {shooter: (his kind, how many
    tiles he is away)}, and `shows`: whether an assassin is seen there; the last tile is the one from which one reaches the
    lord. `comes`: comes_at(); `table`: the game's numbers (battle.numbers); `kind`: who goes; `fire`: so many times the shooters
    who stand there now will be there; `goal`: the health his lord has, by the table when nobody says; `hiding`: so many
    assassins of his may stand beside him whom nobody sees, and `where`: the step of the way at which these come (hidden, one
    of them as in `comes`); `burns`: for each tile of the way the health a flame takes off everybody there in a tick; `step`: the
    ticks they need for a tile of it; `volleys`: what his shooters take off which groups on this way, one table for all storms on it
    with the same `sees`."""

    def __init__(
        self,
        sees,
        shows,
        comes,
        table,
        kind,
        lord,
        fire=1.0,
        goal=None,
        hiding=0,
        where=0,
        burns=(),
        step=STEP,
        stuck=False,
        volleys=None,
    ):
        self.sees, self.table, self.kind, self.lord = sees, table, kind, lord
        self.volleys = {} if volleys is None else volleys
        self.known = {}  # (the men, fear, share) -> how it ends: asked for again and again while she looks for their number
        self.stuck = stuck  # they never get at him on this way (aims.stuck)
        self.under = [bool(there) and seen for there, seen in zip(sees, shows, strict=True)]
        self.times, self.fires, self.step = fire, {}, step
        self.eyes = [len(seen) for seen in sees]
        # whether whoever is in one group with a man on this tile is under fire as he is
        self.clear = [all(self.under[max(0, at - GROUP) : at + 1]) for at in range(len(sees))]
        self.burns = [health * step for health in burns] if any(burns) else None
        health, melee = table["health"], table["melee"]
        self.full = health[kind]
        self.goal = health[lord] if goal is None else goal
        self.blow, self.back = melee[kind][lord] * step, melee[lord][kind] * step
        # for each fighter: the step at which he comes, the steps a man needs to beat him, and what he takes off him in one
        fights = {
            his: (math.ceil(health[his] / blow / step), melee[his][kind] * step)
            for his, blow in melee[kind].items()
            if blow and his in health and his in melee
        }
        self.comes = [(at, *fights[his]) for at, his in comes if his in fights]
        self.hidden = (where, *fights[ASSASSIN])
        self.hiding = hiding

    def _fire(self, groups):
        """What his shooters take off each of these groups in a step: (the step they are at times TILE, and how many they are)."""
        if groups not in self.fires:
            if groups not in self.volleys:
                told = [(self.sees[one // TILE], one % TILE) for one in groups]
                self.volleys[groups] = volley.shared(told)
            self.fires[groups] = [one * self.step * self.times for one in self.volleys[groups]]
        return self.fires[groups]

    def fresh(self, men):
        """So many men in full health where the storm begins, for played()."""
        return [(0, self.full)] * men

    def played(self, men, fear=1.0, share=0.0):
        """(what is left of the lord's health, 0 when he falls; after how many ticks it is over; the health it costs them).
        All of them fall for nothing where they never get at him (`stuck`).
        `men`: [(the step of the way one of them is at - below 0 when he is still so many steps behind its first tile -, his
        health)]; `fear`: so many times the losses does she reckon with; `share`: this part of those who may hide there does."""
        key = tuple(men), fear, share
        if key not in self.known:
            self.known[key] = self._played(men, fear, share)
        return self.known[key]

    def course(self, men, fear=1.0, share=0.0):
        """How played() gets to what it tells, step for step: [(ticks since it began, how many of them live, what is left of the lord's
        health, the health his shooters have taken off them by then, the same for flames, oil, the lord and his fighters)]."""
        watch = []
        left, ticks, _ = self._played(men, fear, share, watch)
        last = watch[-1] if watch else (0, len(men), self.goal, 0.0, 0.0, 0.0, 0.0, 0.0)
        return [*watch, (ticks, last[1], left, *last[3:])] if left <= 0 else watch

    def _played(self, men, fear, share, watch=None):
        """What played() tells. She asks it some thousand times in a match, so nobody is moved step by step here: all who walk keep the
        same pace, and where one of them is follows from one number that holds as long as he walks - his own less TILE for
        every tile he is ahead of the step that is played. In the order of these numbers whoever is farther in stands first."""
        end, pace = len(self.sees) - 1, self.step
        if self.stuck:
            return self.goal, end * pace, sum(health for _, health in men)
        left, at = [health for _, health in men], self.in_file([step for step, _ in men])
        lost, goal, back = 0.0, self.goal, self.back * fear
        waits = sorted(self.comes + [self.hidden] * round(share * self.hiding))
        fights = []  # [until which step, the man, what he loses in one, how many steps it takes to beat the other one]
        after = []  # who has won: (the step at which he is with the others again, 0, the steps left to beat him, his blow)
        alive = [man for man, health in enumerate(left) if health > 0]
        there = [man for man in alive if at[man] >= end]  # who is with the lord
        walks = sorted(
            man - at[man] * TILE for man in alive if at[man] < end
        )  # the numbers of those who walk
        held = {}  # who has to beat somebody on the way: man -> [until which step, his number]
        by, marks = [0.0] * 5, []  # for course(): shots, fire, oil, lord, melee
        for step in range(int(LONGEST // pace)):
            if not (there or walks or held):
                return goal, step * pace, lost
            goal -= self.blow * len(there)
            if goal <= 0:
                return 0.0, step * pace, lost
            row = sorted(walks + [number for _, number in held.values()]) if held else walks
            taken = self._shot(there, row, step, fear)
            if watch is not None:
                marks = [0.0, sum(taken.values())]
            if self.burns:
                on_it = [(number % TILE, step - number // TILE) for number in row]
                for man, here in sorted(on_it + [(man, end) for man in there]):
                    if here >= 0 and self.burns[here]:
                        taken[man] = taken.get(man, 0.0) + self.burns[here] * fear
            if watch is not None:
                after_fire = sum(taken.values())
                # fire, oil (0.0 until boiling-oil pots are modeled)
                marks.extend((after_fire, after_fire))
            if there:
                taken[there[0]] = taken.get(there[0], 0.0) + back
            if watch is not None:
                marks.append(sum(taken.values()))
            if after:
                waits[:0] = sorted(one[1:] for one in after if one[0] <= step)
                after = [one for one in after if one[0] > step]
            first = end if there else step - row[0] // TILE
            while waits and waits[0][0] <= first:
                # at the one farthest in whom nobody holds up, and at one who is with the lord when there is no other
                free = [number for until, number in held.values() if until <= step] + walks[:1]
                number = min(free, default=math.inf)
                if number < (step + 1) * TILE:
                    man, until = number % TILE, step + waits[0][1]
                    if man not in held:
                        del walks[0]
                    held[man] = [until, number]
                elif there:
                    # who is with the lord strikes on at him, whoever strikes at him (am_lord.txt): that one nobody beats
                    man, until = there[0], math.inf
                else:  # he waits for the next one
                    break
                _, beats, takes = waits.pop(0)
                fights.append((until, man, takes, beats))
            if fights:
                fights = [one for one in fights if one[0] > step and left[one[1]] > 0]
                for _, man, takes, _ in fights:
                    taken[man] = taken.get(man, 0.0) + takes * fear
            if watch is not None:
                marks.append(sum(taken.values()))
                by = [
                    had + now - before
                    for had, before, now in zip(by, marks, marks[1:], strict=False)
                ]
            fallen = {}  # who may have had some of them at him -> the step of the way he has come to
            for man, health in taken.items():
                has = left[man]
                left[man] = has - health
                if health < has:
                    lost += health
                    continue
                lost += has
                if man in held:
                    fallen[man] = step - held.pop(man)[1] // TILE
                elif man in there:
                    fallen[man] = end
                    there.remove(man)
                else:
                    walks.remove(next(number for number in walks if number % TILE == man))
            if watch is not None:
                watch.append((step * pace, len(there) + len(walks) + len(held), goal, *by))
            if fallen and fights and (there or walks or held):
                numbers = walks + [number for _, number in held.values()]
                others = [end] * len(there) + [step - number // TILE for number in numbers]
                for until, man, takes, beats in fights:
                    rest = min(beats, until - step - 1)
                    if man in fallen and rest > 0:
                        then = step + 1 + self._to_them(fallen[man], others)
                        after.append((then, 0, rest, takes))
            for man, one in [*held.items()]:
                if one[0] <= step:
                    del held[man]
                    insort(walks, one[1])
                else:
                    one[1] += TILE
            while walks and step + 1 - walks[0] // TILE >= end:
                insort(there, walks.pop(0) % TILE)
        return goal, LONGEST, lost

    def _shot(self, there, row, step, fear):
        """{man: the health the arrows take off him in this step}. His shooters see groups: whoever is at most GROUP tiles behind the one
        who is farthest in, at the place of that one. `there`: who is with the lord; `row`: the numbers of the others, as
        _played() has them."""
        end, eyes, under, clear = len(self.sees) - 1, self.eyes, self.under, self.clear
        groups, hit, at, last = [], [], 0, bisect_left(row, (step + 1) * TILE)
        if there and under[end]:
            at = bisect_left(row, (step - end + GROUP + 1) * TILE, 0, last)
            men = there + [one for one in row[:at] if under[step - one // TILE]]
            # with more men than shooters it is all the same how many they are
            groups.append(end * TILE + min(len(men), eyes[end]))
            hit.append(men[: math.ceil(len(men) / STACK)])
        while at < last:
            behind, first = row[at] // TILE, at
            here, near = step - behind, (behind + GROUP + 1) * TILE
            at += 1
            if not under[here]:
                continue
            while at < last and row[at] < near:
                at += 1
            many, men = at - first, row
            if not clear[here]:
                men = [one for one in row[first:at] if under[step - one // TILE]]
                many, first = len(men), 0
            groups.append(here * TILE + min(many, eyes[here]))
            hit.append(men[first : first + math.ceil(many / STACK)])
        taken = {}
        if groups:
            for health, men in zip(self._fire(tuple(groups)), hit, strict=True):
                health = health * fear / len(men)
                for man in men:
                    taken[man % TILE] = health
        return taken

    def in_file(self, steps):
        """The step each of these men is at when they go one behind the other. READ in the game's code (setMoveDelayForUnitsOnSameTiles
        0x0052F260): of men on one tile the n-th loses n / 2 + 1 ticks with every eighth of a tile, and the game leads all of them
        along the same row of tiles. So those who are less than LONG tiles from each other make one troop of that length; a
        few of them have a tile each. Whoever is farther behind than that comes later, and by himself."""
        end, found, last = len(self.sees) - 1, [0] * len(steps), math.inf
        walk = sorted(step for step in steps if step < end)
        for man in sorted(range(len(steps)), key=lambda man: -steps[man]):
            step = found[man] = min(steps[man], end)
            if step < end:
                near = bisect_left(walk, step + LONG) - bisect_right(walk, step - LONG)
                last = min(step, last - min(1.0, LONG / near))
                found[man] = math.ceil(round(last, 6))  # a sixth taken off six times is one
        return found

    def _to_them(self, here, others):
        """The steps one of his fighters needs from this step of the way to the nearest of them: who has come past him is at the lord by
        then, and who is behind walks at him."""
        there = [(here - at) * HIS_PACE / (HIS_PACE + self.step) for at in others if at < here]
        if max(others) >= here:
            there.append((len(self.sees) - 1 - here) * HIS_PACE / self.step)
        return math.ceil(min(there))

    def leaving(self, men):
        """The health it costs these to turn back now, the way they came: the fire on it, for he who goes last draws it, the
        flames for each of them, and his fighters. Who is at blows does not get away before one of the two has fallen, and those who
        have come so near stand still under fire meanwhile. Until 29.12.2026 the fighters counted for nothing: she called back 18 men
        from right before a lord, and most of them were beaten one after the other on the tiles where they stood
        (belege/2026-12-29_partie-zickzack, am_lord_zurueckgerufen.txt)."""
        far = max((min(step, len(self.sees) - 1) for step, _ in men), default=0)
        fire = sum(
            self._fire((at * TILE + min(len(men), self.eyes[at]),))[0]
            for at in range(far + 1)
            if self.under[at]
        )
        held = (
            [(beats, beats * takes) for at, beats, takes in self.comes if at <= far] if men else []
        )
        if held:
            fire += sum(health for _, health in held)
            if self.under[far]:
                group = far * TILE + min(len(held), len(men), self.eyes[far])
                fire += self._fire((group,))[0] * max(beats for beats, _ in held)
        if self.burns:
            fire += sum(sum(self.burns[: max(0, step) + 1]) for step, _ in men)
        return min(sum(health for _, health in men), fire)

    def falls(self, men, fear=1.0, share=0.0):
        """Whether the lord falls to so many of them in full health."""
        return self.played(self.fresh(men), fear, share)[0] <= 0

    def needed(self, fear=1.0, most=MOST, share=0.0, least=1, guess=0):
        """The fewest men in full health with whom he falls, None when not even `most` do. `least`: with fewer he does not, as one knows
        from better luck. `guess`: where she begins to look, say with what it took before: it changes how many storms are
        played, and not what comes out, for he falls to more men whenever he falls to fewer."""
        if self.stuck:
            return None
        low, high, men, more, tried = least - 1, most + 1, min(max(least, guess), most), 1, set()
        while high - low > 1:
            falls = self.falls(men, fear, share)
            low, high = (low, men) if falls else (men, high)
            tried.add(falls)
            if len(tried) == 2:  # between one with whom he stands and one with whom he falls
                men = (low + high) // 2
            else:
                men, more = (
                    max(low + 1, men - more) if falls else min(high - 1, men + more),
                    2 * more,
                )
        return high if high <= most else None
