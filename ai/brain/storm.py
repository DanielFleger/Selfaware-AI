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


def _beside(name):
    """A module that lies beside this file, loaded by its path as her starter loads this one."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), name + ".py")
    spec = importlib.util.spec_from_file_location("samurai_" + name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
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
        """What his shooters take off each of these groups in a step: [(the step they are at, how many)]."""
        if groups not in self.fires:
            if groups not in self.volleys:
                told = [(self.sees[at], men) for at, men in groups]
                self.volleys[groups] = volley.shared(told)
            self.fires[groups] = [one * self.step * self.times for one in self.volleys[groups]]
        return self.fires[groups]

    def _groups(self, alive, at):
        """(The groups in which his shooters see them, as for _fire(), and who is in each): who are at most GROUP tiles apart on the way,
        at the place of the one farthest in."""
        groups, members, under = [], [], self.under
        for man in sorted(alive, key=at.__getitem__, reverse=True):
            here = at[man]
            if here < 0:
                break
            if not under[here]:
                continue
            if groups and groups[-1] - here <= GROUP:
                members[-1].append(man)
            else:
                groups.append(here)
                members.append([man])
        # with more men than shooters it is all the same how many they are
        return tuple(
            (here, min(len(those), len(self.sees[here])))
            for here, those in zip(groups, members, strict=True)
        ), members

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

    def _played(self, men, fear, share):
        end = len(self.sees) - 1
        if self.stuck:
            return self.goal, end * self.step, sum(health for _, health in men)
        at, left = self.in_file([step for step, _ in men]), [health for _, health in men]
        busy, lost, goal = [0] * len(men), 0.0, self.goal
        waits = sorted(self.comes + [self.hidden] * round(share * self.hiding))
        fights = []  # [until which step, the man, what he loses in one, how many steps it takes to beat the other one]
        after = []  # who has won: (the step at which he is with the others again, 0, the steps left to beat him, his blow)
        alive = [man for man in range(len(men)) if left[man] > 0]
        shot, moved = (
            [],
            True,
        )  # [(what they lose in a step, those the arrows hit)], as long as nobody moves
        for step in range(int(LONGEST // self.step)):
            if not alive:
                return goal, step * self.step, lost
            there = [man for man in alive if at[man] >= end]
            goal -= self.blow * len(there)
            if goal <= 0:
                return 0.0, step * self.step, lost
            if moved:
                groups, members = self._groups(alive, at)
                fires = self._fire(groups) if groups else ()
                shot = [
                    (health * fear, those[: math.ceil(len(those) / STACK)])
                    for health, those in zip(fires, members, strict=True)
                ]
            taken = {}
            for health, those in shot:
                for man in those:
                    taken[man] = health / len(those)
            if self.burns:
                for man in alive:
                    if at[man] >= 0 and self.burns[at[man]]:
                        taken[man] = taken.get(man, 0.0) + self.burns[at[man]] * fear
            if there:
                taken[there[0]] = taken.get(there[0], 0.0) + self.back * fear
            if after:
                waits[:0] = sorted(one[1:] for one in after if one[0] <= step)
                after = [one for one in after if one[0] > step]
            first = max(at[man] for man in alive)
            while waits and waits[0][0] <= first:
                free = [man for man in alive if busy[man] <= step and at[man] >= 0]
                if not free:  # he waits for the next one
                    break
                _, beats, takes = waits.pop(0)
                man, until = max(free, key=lambda man: (at[man] < end, at[man], -man)), math.inf
                if at[man] < end:
                    busy[man] = until = step + beats
                # who is beside the lord strikes on at him, whoever strikes at him (am_lord.txt): that one nobody beats
                fights.append((until, man, takes, beats))
            if fights:
                fights = [one for one in fights if one[0] > step and left[one[1]] > 0]
                for _, man, takes, _ in fights:
                    taken[man] = taken.get(man, 0.0) + takes * fear
            for man, health in taken.items():
                lost += min(health, left[man])
                left[man] -= health
            before, alive = len(alive), [man for man in alive if left[man] > 0]
            for until, man, takes, beats in fights:
                rest = min(beats, until - step - 1)
                if left[man] <= 0 < rest and alive:
                    then = step + 1 + self._to_them(at[man], [at[other] for other in alive])
                    after.append((then, 0, rest, takes))
            moved = len(alive) < before
            for man in alive:
                if at[man] < end and busy[man] <= step:
                    at[man] += 1
                    moved = True
        return goal, LONGEST, lost

    def in_file(self, steps):
        """The step each of these men is at when they go one behind the other: of those who are not with him yet no two are on one tile.
        READ in the game's code (setMoveDelayForUnitsOnSameTiles 0x0052F260): of men on one tile the n-th loses n / 2 + 1 ticks with
        every eighth of a tile, until each has one of his own; and the game leads all of them along the same row of tiles.
        Measured on 27.12.2026: fourteen men who set out from one tile were spread over 7 to 11 tiles (lauf_streuung.py)."""
        end, found, before = len(self.sees) - 1, [0] * len(steps), math.inf
        for man in sorted(range(len(steps)), key=lambda man: -steps[man]):
            found[man] = min(steps[man], end)
            if steps[man] < end:
                before = found[man] = min(steps[man], before - 1)
        return found

    def _to_them(self, here, others):
        """The steps one of his fighters needs from this step of the way to the nearest of them: who has come past him is at the lord by
        then, and who is behind walks at him."""
        there = [(here - at) * HIS_PACE / (HIS_PACE + self.step) for at in others if at < here]
        if max(others) >= here:
            there.append((len(self.sees) - 1 - here) * HIS_PACE / self.step)
        return math.ceil(min(there))

    def leaving(self, men):
        """The health it costs these to turn back now, the way they came: the fire on it, for he who goes last draws it, and the
        flames for each of them."""
        far = max((min(step, len(self.sees) - 1) for step, _ in men), default=0)
        fire = sum(
            self._fire(((at, min(len(men), len(self.sees[at]))),))[0]
            for at in range(far + 1)
            if self.under[at]
        )
        if self.burns:
            fire += sum(sum(self.burns[: max(0, step) + 1]) for step, _ in men)
        return min(sum(health for _, health in men), fire)

    def falls(self, men, fear=1.0, share=0.0):
        """Whether the lord falls to so many of them in full health."""
        return self.played(self.fresh(men), fear, share)[0] <= 0

    def needed(self, fear=1.0, most=MOST, share=0.0, least=1):
        """The fewest men in full health with whom he falls, None when not even `most` do. `least`: with fewer he does not, as one
        knows from better luck."""
        if self.stuck:
            return None
        low, high, more = least - 1, least, 1
        while not self.falls(high, fear, share):
            if high >= most:
                return None
            low, high, more = high, min(high + more, most), 2 * more
        while high - low > 1:
            middle = (low + high) // 2
            low, high = (low, middle) if self.falls(middle, fear, share) else (middle, high)
        return high
