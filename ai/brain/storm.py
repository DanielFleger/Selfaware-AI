"""A storm at an enemy's lord, played forward before anybody goes and again at every look while it runs: whether he falls, how
long it takes, and what it costs.

With his lord a player loses everything he has. Measured on 24.12.2026 (team probe 9): his keep, his houses, his soldiers and his
people were gone at the next look. What Daniel asked for on 26.12.2026: everybody at one point, his lord, and then on to the next
enemy - and no rule with a fixed number of ours says when or with how many: it is reckoned.

All of them leave the last tile where nobody sees them at the same time and go straight at him. Three things cost them men, and
none of the three grows with their number - so a few fall for nothing and enough of them lose hardly more:

  fire      each shooter who has one of them in his line shoots at one of them (cover.py)
  fighters  each of his men who fight hand to hand comes at one of them and holds him up until one of the two has fallen. Who has
            won goes on by himself: he has the order to attack his lord, and it holds. Counted in 110 records: of 564 men sent
            at a lord none stood still after such a fight (nach_dem_kampf_lord.txt). And when it is his man who has won, he
            goes after the others with what is left of him
  his lord  strikes one man beside him at a time

Every number is the game's own (ai/catalog/fight.json) or measured. Nothing here talks to the game, and nothing here knows the
map: aims.py brings the way and the men who come at them, strike.py says who goes.

What is NOT here: whom he recruits while they come (aims.py reckons with a castle that has grown), men who climb walls, pits and
pitch - nobody sees them (docs/FAIRNESS.md, F12)."""

import math

STEP = 16  # source: ai/brain/assassin.py PACE - ticks an assassin needs for a tile: one step played forward
# Ticks one of his fighters needs for a tile. source: belege/2026-12-26_raubzug/nachspiel_karte.py, measured in
# besatzung_im_schlag.py
HIS_PACE = 25
# A fighter of his comes at whoever is seen within so many tiles of him. source: the same file (POST)
POST = 12
# Who stands beside his lord comes out when somebody is seen within so many tiles of the lord. source: the same file (SORTIE)
SORTIE = 17
BESIDE = 6  # source: the same file - who stands so near to his lord counts as beside him
ASSASSIN = 73  # source: ai/brain/situation.py, the unit table
LONGEST = 6000  # source: the same folder, sturm_im_nachspiel.py - a storm that is not over by then has failed
MOST = 200  # source: own choice SAI 26.12.2026 - it changes how many men the reckoning asks about, not what it finds


def apart(one, other):
    return max(abs(one[0] - other[0]), abs(one[1] - other[1]))


def comes_at(way, lord, foes):
    """[(the step of the way at which he reaches one of them, his kind)] for the fighters {unit: (tile, kind)} who come at men on
    this way; the way ends beside the lord."""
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
            found.append((at + math.ceil(gap * HIS_PACE / (HIS_PACE + STEP)), kind))
    return sorted(found)


class Storm:
    """One way in to one lord. `marks`: the shooters who hit a man on each tile of it, as bits, the last tile the one from which he
    reaches the lord; `hits(bits)`: the health these take off a man in a tick; `comes`: comes_at(); `table`: the game's numbers
    (battle.numbers); `kind`: who goes; `fire`: so many times the shooters who stand there now will be there; `goal`: the health his
    lord has, by the table when nobody says; `hiding`: so many assassins of his may stand beside him whom nobody sees, and `where`:
    the step of the way at which these come (hidden, one of them as in `comes`)."""

    def __init__(
        self, marks, hits, comes, table, kind, lord, fire=1.0, goal=None, hiding=0, where=0
    ):
        self.marks, self.table, self.kind, self.lord = marks, table, kind, lord
        self.hits, self.times, self.fire = hits, fire, {0: 0.0}
        health, melee = table["health"], table["melee"]
        self.full = health[kind]
        self.goal = health[lord] if goal is None else goal
        # for each fighter: the step at which he comes, the steps a man takes to beat him, what he takes off that man in a step
        everybody = [*comes, (where, ASSASSIN)]
        *self.comes, self.hidden = [
            (at, math.ceil(health[his] / melee[kind][his] / STEP), melee[his][kind] * STEP)
            for at, his in everybody
            if his in health and his in melee and melee[kind].get(his)
        ]
        self.hiding = hiding

    def _fire(self, who):
        """What these shooters take off one of them in a step."""
        if who not in self.fire:
            self.fire[who] = self.hits(who) * STEP * self.times
        return self.fire[who]

    def fresh(self, men):
        """So many men in full health where the storm begins, for played()."""
        return [(0, self.full)] * men

    def played(self, men, fear=1.0, share=0.0):
        """(what is left of the lord's health, 0 when he falls; after how many ticks it is over; the health it costs them).
        `men`: [(the step of the way one of them is at - below 0 when he is still so many steps behind its first tile -, his
        health)]; `fear`: so many times the losses does she reckon with; `share`: this part of those who may hide there does."""
        number, goal = len(men), self.goal
        end, marks = len(self.marks) - 1, self.marks
        at, left = [min(step, end) for step, _ in men], [health for _, health in men]
        busy, lost = [0] * number, 0.0
        blow = self.table["melee"][self.kind][self.lord] * STEP
        back = self.table["melee"][self.lord][self.kind] * STEP * fear
        waits = sorted(self.comes + [self.hidden] * round(share * self.hiding))
        fights = []  # (until which step, the man, what he takes off him in one, how many steps a man needs to beat him)
        after = []  # who has won: (the step at which he is with the others again, 0, the steps left to beat him, what he takes)
        alive = [man for man in range(number) if left[man] > 0]
        for step in range(LONGEST // STEP):
            if not alive:
                return goal, step * STEP, lost
            there = [man for man in alive if at[man] >= end]
            goal -= blow * len(there)
            if goal <= 0:
                return 0.0, step * STEP, lost
            who = 0
            for man in alive:
                if at[man] >= 0:
                    who |= marks[at[man]]
            taken = {}
            if who:
                # each shooter keeps to the nearest: the one who is farthest in
                taken[max(alive, key=lambda man: (at[man], -man))] = self._fire(who) * fear
            if there:
                taken[there[0]] = taken.get(there[0], 0.0) + back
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
            alive = [man for man in alive if left[man] > 0]
            for until, man, takes, beats in fights:
                rest = min(beats, until - step - 1)
                if left[man] <= 0 < rest and alive:
                    then = step + 1 + self._to_them(at[man], [at[other] for other in alive])
                    after.append((then, 0, rest, takes))
            for man in alive:
                if at[man] < end and busy[man] <= step:
                    at[man] += 1
        return goal, LONGEST, lost

    def _to_them(self, here, others):
        """The steps one of his fighters needs from this step of the way to the nearest of them: who has come past him is at the lord by
        then, and who is behind walks at him."""
        there = [(here - at) * HIS_PACE / (HIS_PACE + STEP) for at in others if at < here]
        if max(others) >= here:
            there.append((len(self.marks) - 1 - here) * HIS_PACE / STEP)
        return math.ceil(min(there))

    def leaving(self, men):
        """The health it costs these to turn back now, the way they came: the fire on it, for he who goes last draws it."""
        far = max((min(step, len(self.marks) - 1) for step, _ in men), default=0)
        fire = sum(self._fire(who) for who in self.marks[: far + 1])
        return min(sum(health for _, health in men), fire)

    def falls(self, men, fear=1.0, share=0.0):
        """Whether the lord falls to so many of them in full health."""
        return self.played(self.fresh(men), fear, share)[0] <= 0

    def needed(self, fear=1.0, most=MOST, share=0.0):
        """The fewest men in full health with whom he falls, None when not even `most` do."""
        low, high = 0, 1
        while not self.falls(high, fear, share):
            if high >= most:
                return None
            low, high = high, min(2 * high, most)
        while high - low > 1:
            middle = (low + high) // 2
            low, high = (low, middle) if self.falls(middle, fear, share) else (middle, high)
        return high
