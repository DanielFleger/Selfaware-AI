"""A wave of her assassins, played forward before anybody goes in: what falls, and what it costs all of them together.

What Daniel said on 26.12.2026 of the strikes of the night: they trickle in one by one, and that is why they fall. Measured in
the replay of all 73 strikes (belege/2026-12-26_raubzug, nachspiel_verlauf.py): when the first houses were down, one to four men
at a time went for the next ones, and all of his 20 to 30 shooters shot at them - eight died for the last three houses.

One rule of the game makes the difference: a shooter shoots at one man at a time. So a troop loses in a tick what those
shooters take who see any of its men, whether two or twenty of them are there. Whoever is at work while the others are costs
next to nothing more; whoever is there alone costs as much as all of them.

Fire    step by step the shooters who have somebody in their line, and what one man more would add to that
plan()  which houses a wave goes at and with how many men, all of them arriving at the same time; nothing when it costs more
        than it brings

Nothing here talks to the game and nothing here knows the map: strike.py brings the ways and says who goes."""

import math

STEP = 64  # source: own choice SAI 26.12.2026 - ticks of one step played forward: four tiles on the march
# So many times the measured fire (cover.TAKES) does she reckon with, for who lives strikes again. source:
# belege/2026-12-26_raubzug/nachspiel_vorsicht.txt - with 2, 4 and 8 the houses were worth 18,500, 20,000 and 18,000 gold more
# than the men who fell for them
FEAR = 4.0


class Fire:
    """The shooters who have somebody in their line, as bits, for each step from now on."""

    def __init__(self, hits, lines=()):
        self.hits = hits  # bits -> the health these shooters take in a tick (cover.Scene.hits)
        self.marks = []
        for line in lines:
            self.add(line)

    def add(self, line):
        """One man more: `line` has the shooters who see him at each step."""
        marks = self.marks
        marks.extend([0] * (len(line) - len(marks)))
        for at, who in enumerate(line):
            marks[at] |= who

    def more(self, line):
        """The health all of them lose more with this man among them."""
        hits, marks, more = self.hits, self.marks, 0.0
        for at, who in enumerate(line):
            if who:
                was = marks[at] if at < len(marks) else 0
                if who & ~was:
                    more += hits(was | who) - hits(was)
        return more * STEP * FEAR

    def steps(self):
        """The health all of them lose in each step."""
        return [self.hits(who) * STEP * FEAR if who else 0.0 for who in self.marks]


class Offer:
    """A house a wave can go at. `sides`: [(the shooters in whose line he is on the last tiles of the way in, step by step;
    the shooters who see him at work)] for one man each, the best side first."""

    def __init__(self, worth, blows, sides):
        self.worth, self.blows, self.sides = worth, blows, sides

    def rounds(self, men):
        """How many blows the busiest of so many men strikes."""
        return math.ceil(self.blows / men)

    def lines(self, men, lead, steps):
        """What `men` of them have before them: in, at work for `steps(rounds)` steps, and out the way they came. All of them
        arrive at step `lead`."""
        work = steps(self.rounds(men))
        return [
            [0] * (lead - len(way)) + way + [at] * work + way[::-1] for way, at in self.sides[:men]
        ]


def played(offers, count, lead, steps, hits, health, gold):
    """What a wave brings, in gold: the houses that fall - each as surely as its men are still alive then - less what the
    health is worth that it costs. `count`: {house: men at it}; `gold`: what a unit of health is worth."""
    fire = Fire(
        hits, [line for nr, men in count.items() for line in offers[nr].lines(men, lead, steps)]
    )
    lost, alive = 0.0, []
    for takes in fire.steps():
        lost = min(health, lost + takes)
        alive.append(1.0 - lost / health)
    brought = 0.0
    for nr, men in count.items():
        down = min(lead + steps(offers[nr].rounds(men)), len(alive)) - 1
        brought += offers[nr].worth * alive[down]
    return brought - gold * lost


def plan(offers, men, health, hits, steps, gold, least=2):
    """({house: how many men go at it}, what the wave brings) - ({}, 0) when none is worth it. `men`: how many there are,
    `health`: what they have together; `steps(blows)`: how many steps so many blows take.

    House after house is added, each time the one that brings most more, or a man more at the house that stands longest. The
    first ones may cost more than they bring: with every man more the same fire is shared by more. Of all these waves the
    best is taken."""
    lead = max((len(way) for offer in offers.values() for way, _ in offer.sides), default=0)
    count, best, gain, fire = {}, {}, 0.0, Fire(hits)
    alone = {nr: offer.lines(1, lead, steps)[0] for nr, offer in offers.items() if offer.sides}
    while sum(count.values()) < men:
        new = max(
            (
                (offers[nr].worth - gold * fire.more(line), nr)
                for nr, line in alone.items()
                if nr not in count
            ),
            default=None,
        )
        help_at = _longest(offers, count, least)
        if help_at is not None:
            after = {**count, help_at: count[help_at] + 1}
            shorter = Fire(
                hits, [line for nr, n in after.items() for line in offers[nr].lines(n, lead, steps)]
            )
            saved = gold * (sum(fire.steps()) - sum(shorter.steps()))
            if new is None or saved > new[0]:
                count, fire = after, shorter
                new = None
            else:
                help_at = None
        if help_at is None:
            if new is None:
                break
            count[new[1]] = 1
            fire.add(alone[new[1]])
        worth = played(offers, count, lead, steps, hits, health, gold)
        if worth > gain:
            best, gain = dict(count), worth
    return best, gain


def _longest(offers, count, least):
    """The house of a wave that stands longest, if one man more makes it fall sooner; else None."""
    if not count:
        return None
    nr = max(count, key=lambda nr: (offers[nr].rounds(count[nr]), nr))
    offer, men = offers[nr], count[nr] + 1
    sooner = offer.rounds(men) < offer.rounds(men - 1)
    return nr if sooner and offer.blows >= least * men and men <= len(offer.sides) else None
