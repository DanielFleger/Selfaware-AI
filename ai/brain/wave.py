"""A wave of her assassins, played forward before anybody goes in: what falls, and what it costs all of them together.

What Daniel said on 26.12.2026 of the strikes of the night: they trickle in one by one, and that is why they fall. Measured in
the replay of all 73 strikes (belege/2026-12-26_raubzug, nachspiel_verlauf.py): when the first houses were down, one to four men
at a time went for the next ones, and all of his 20 to 30 shooters shot at them - eight died for the last three houses.

One rule of the game makes the difference: a shooter shoots at one man at a time. So a troop loses in a tick what those
shooters take who see any of its men, whether two or twenty of them are there. Whoever is at work while the others are costs
next to nothing more; whoever is there alone costs as much as all of them.

Fire    step by step the shooters who have somebody in their line, and what one man more would add to that
plan()  which houses a wave goes at and with how many men, all of them arriving at the same time; nothing when it costs more
        than it brings. Of all waves the one that brings most for the time it takes

Why the time counts. In probe 16 (26.12.2026) the first waves went at the houses behind the castle, which cost least: the first
blow fell 2,100 ticks after they had gathered before it. No house had fallen at tick 5,000, in the matches before 8 to 18, and
the Snakes had 84 soldiers at tick 20,000 instead of 8 to 48 (belege/2026-12-26_raubzug/was_wirkt.txt).

Nothing here talks to the game and nothing here knows the map: strike.py brings the ways and says who goes."""

import math

STEP = 64  # source: own choice SAI 26.12.2026 - ticks of one step played forward: four tiles on the march
# Ticks from the last house of a wave until they think of the next one: out of sight, and together again. source: own choice SAI
# 26.12.2026 - with 800 the same file has nothing else to tell
AFTER = 300
# She compares a wave at what lies so many ticks' march from them, one at what lies within twice that, and so on. source: own choice
# SAI 26.12.2026 - twenty tiles
STRETCH = 320


def _rle_nonzero(line):
    """Run-length encode non-zero segments of `line` as `[(start, end, val), ...]`."""
    runs = []
    n = len(line)
    i = 0
    while i < n:
        v = line[i]
        if v:
            j = i + 1
            while j < n and line[j] == v:
                j += 1
            runs.append((i, j, v))
            i = j
        else:
            i += 1
    return runs


class Fire:
    """The shooters who have somebody in their line, as cover.Scene.marks tells of them, for each step from now on, and how many
    men they see then."""

    def __init__(self, hits, lines=()):
        self.hits = (
            hits  # (marks, men) -> the health so many men lose to them in a tick (cover.Scene.fire)
        )
        self.marks, self.men = [], []
        self._base = None
        self._runs = None
        for line in lines:
            self.add(line)

    def add(self, line):
        """One man more: `line` has the shooters who see him at each step."""
        marks, men = self.marks, self.men
        for steps in (marks, men):
            steps.extend([0] * (len(line) - len(steps)))
        for at, who in enumerate(line):
            if who:
                marks[at] |= who
                men[at] += 1
        self._base = None
        self._runs = None

    def _fire_runs(self):
        runs = self._runs
        if runs is None:
            marks, men, hits = self.marks, self.men, self.hits
            n = len(marks)
            runs = []
            i = 0
            while i < n:
                w = marks[i]
                m = men[i]
                j = i + 1
                while j < n and marks[j] == w and men[j] == m:
                    j += 1
                runs.append((i, j, w, m, hits(w, m) if w else 0.0))
                i = j
            self._runs = runs
        return runs

    def more_runs(self, line_runs):
        """Fast exact equivalent of `more(line)` using pre-encoded non-zero runs of `line`."""
        hits = self.hits
        n_marks = len(self.marks)
        if not n_marks:
            return sum((e - s) * hits(who, 1) for s, e, who in line_runs) * STEP
        fruns = self._fire_runs()
        nf = len(fruns)
        fi = 0
        more = 0.0
        for s, e, who in line_runs:
            pos = s
            while pos < e and pos < n_marks:
                while fi < nf and fruns[fi][1] <= pos:
                    fi += 1
                if fi >= nf:
                    break
                _fs, fe, was, others, base_val = fruns[fi]
                end = fe if fe < e else e
                if was:
                    more += (end - pos) * (hits(was | who, others + 1) - base_val)
                else:
                    more += (end - pos) * hits(who, 1)
                pos = end
            if pos < e:
                more += (e - pos) * hits(who, 1)
        return more * STEP

    def more(self, line):
        """The health all of them lose more with this man among them."""
        return self.more_runs(_rle_nonzero(line))

    def steps(self):
        """The health all of them lose in each step."""
        base = self._base
        if base is None:
            base = []
            for fs, fe, _w, _m, bval in self._fire_runs():
                base.extend([bval] * (fe - fs))
            self._base = base
        return [val * STEP for val in base]


class Offer:
    """A house a wave can go at. `sides`: [(the shooters in whose line he is on the last tiles of the way in, step by step;
    the shooters who see him at work)] for one man each, the best side first. `far`: for each of these sides the ticks it takes
    them to the last tile out of sight on the way there. `same`: so much of its worth is what others that have such a part
    bring, too: of all that fall only the most of it counts."""

    def __init__(self, worth, blows, sides, far=None, same=0):
        self.worth, self.blows, self.sides, self.same = worth, blows, sides, same
        self.far = far or [0] * len(sides)

    def after(self, gone):
        """The same house when so much of what it has in common with others is gone already."""
        less = min(self.same, gone)
        return Offer(self.worth - less, self.blows, self.sides, self.far, self.same - less)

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


def played(offers, count, lead, steps, hits, health, gold, fire=None):
    """(what a wave brings, in gold; the health it costs): the houses that fall - each as surely as its men are still alive
    then - less what that health is worth. `count`: {house: men at it}; `gold`: what a unit of health is worth."""
    if health <= 0 or not count:
        return 0.0, 0.0
    # One volley for the whole wave. Estimate each house's share by the fire
    # its attackers would draw alone at that step. Covered men draw none.
    built_fire = fire is None
    if built_fire:
        fire = Fire(hits)
    local = {}
    for nr, men in count.items():
        lines = offers[nr].lines(men, lead, steps)
        local[nr] = Fire(hits, lines).steps()
        if built_fire:
            for line in lines:
                fire.add(line)
    weights = [0.0] * len(fire.marks)
    for harm in local.values():
        for i, takes in enumerate(harm):
            weights[i] += takes
    shares = [hit / w if w else 0.0 for hit, w in zip(fire.steps(), weights, strict=True)]
    brought = same = lost = 0.0
    per_man = health / sum(count.values())
    for nr, men in count.items():
        life = per_man * men
        down = lead + steps(offers[nr].rounds(men))
        harm = [hit * shares[i] for i, hit in enumerate(local[nr])]
        alive = max(0.0, 1 - sum(harm[:down]) / life)
        lost += min(life, sum(harm))
        brought += (offers[nr].worth - offers[nr].same) * alive
        same = max(same, offers[nr].same * alive)
    return brought + same - gold * lost, lost


def lasts(offers, count, steps):
    """The ticks a wave takes all of them: until the last one stands at his last tile out of sight, on the way in, at work, and
    out again."""
    sides = [(nr, at) for nr, men in count.items() for at in range(men)]
    far = max(offers[nr].far[at] for nr, at in sides)
    way = max(len(offers[nr].sides[at][0]) for nr, at in sides)
    work = max(steps(offers[nr].rounds(men)) for nr, men in count.items())
    return far + (way + work) * STEP + AFTER


def plan(offers, men, health, hits, steps, gold, least=2):
    """({house: how many men go at it}, what the wave brings, the health it costs, the ticks it takes) - ({}, 0, 0, 0) when none is
    worth it. `men`: how many there are, `health`: what they have together; `steps(blows)`: how many steps so many blows take.

    Of all waves the one that brings most for its time (lasts): the men are there for the next one, too, and a house that falls
    early is missed longest."""
    offers = {nr: offer for nr, offer in offers.items() if offer.sides}
    best, most = ({}, 0.0, 0.0, 0.0), 0.0
    # A costly first target can pay with help. Keep alternatives where one
    # man succeeds on his own even if the group starts elsewhere.
    if men and len(offers) > 1:
        for nr, offer in offers.items():
            count = {nr: 1}
            lead = len(offer.sides[0][0])
            brings, lost = played(offers, count, lead, steps, hits, health / men, gold)
            ticks = lasts(offers, count, steps)
            if brings / ticks > most:
                best, most = (count, brings, lost, ticks), brings / ticks
    for far in sorted({math.ceil(offer.far[0] / STRETCH) for offer in offers.values()}):
        near = {nr: offer for nr, offer in offers.items() if offer.far[0] <= far * STRETCH}
        for count, (brings, lost) in _waves(near, men, health, hits, steps, gold, least):
            if brings > 0:
                ticks = lasts(near, count, steps)
                rate = brings / ticks
                if rate > most:
                    best, most = (count, brings, lost, ticks), rate
    return best


def _waves(offers, men, health, hits, steps, gold, least):
    """[(a wave, played())], each with a man more than the one before. House after house is added, each time the one that
    brings most more, or a man more at the house that stands longest. The first ones may cost more than they bring: with every
    man more the same fire is shared by more."""
    lead = max(len(way) for offer in offers.values() for way, _ in offer.sides)
    count, fire = {}, Fire(hits)
    alone = {nr: offer.lines(1, lead, steps)[0] for nr, offer in offers.items()}
    alone_runs = {nr: _rle_nonzero(line) for nr, line in alone.items()}
    gains = {}

    def help_gain(nr, n):
        # Shortlist reinforcements by the change at their own house. Its
        # lines stay the same as other buildings join the wave. Recheck
        # the best with the actual shared fire below.
        if (nr, n) not in gains:

            def value(k):
                return played(offers, {nr: k}, lead, steps, hits, health * k / men, gold)[0]

            gains[nr, n] = value(n + 1) - value(n)
        return gains[nr, n]

    while sum(count.values()) < men:
        gone = max((offers[nr].same for nr in count), default=0)
        new = max(
            (
                (offers[nr].worth - min(offers[nr].same, gone) - gold * fire.more_runs(runs), nr)
                for nr, runs in alone_runs.items()
                if nr not in count
            ),
            default=None,
        )
        candidates = [new[1]] if new else []
        longest = _longest(offers, count, least)
        if longest is not None:
            candidates.append(longest)
        helper = max(
            (
                (help_gain(nr, n), nr)
                for nr, n in count.items()
                if n < len(offers[nr].sides)
                and offers[nr].blows >= least * (n + 1)
                and any(alone[nr])
            ),
            default=None,
        )
        if helper and helper[1] != longest:
            candidates.append(helper[1])
        if not candidates:
            break
        # Compare actual expected gains, including the chance of finishing.
        # Until dispatch we know only the mean health of one available man.
        active = health * (sum(count.values()) + 1) / men
        best = None
        for nr in candidates:
            after = {**count, nr: count.get(nr, 0) + 1}
            result = played(offers, after, lead, steps, hits, active, gold)
            if best is None or result[0] > best[0]:
                best, chosen = result, after
        count = chosen
        fire = Fire(
            hits, [line for nr, n in count.items() for line in offers[nr].lines(n, lead, steps)]
        )
        yield dict(count), best


def _longest(offers, count, least):
    """The house of a wave that stands longest, if one man more makes it fall sooner; else None."""
    if not count:
        return None
    nr = max(count, key=lambda nr: (offers[nr].rounds(count[nr]), nr))
    offer, men = offers[nr], count[nr] + 1
    sooner = offer.rounds(men) < offer.rounds(men - 1)
    return nr if sooner and offer.blows >= least * men and men <= len(offer.sides) else None
