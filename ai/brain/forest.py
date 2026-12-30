"""What a woodcutter's hut brings at its place: the wood is reckoned log by log, like the game fetches it.

The game sends a woodcutter from the entrance of his hut to the nearest tree that has wood left (findTree 0x004F3B90: the
longer side of the way, the first tree of its list among equals) - whichever tree that is, and whoever else cuts there. He
carries one log at a time, saws three of them at home and takes the wood to the stockpile. A grown tree holds nine logs.
So a hut whose entrance touches a tree is quick for as long as that tree lasts, and then its man walks: in ten recorded
matches the first tree of a hut stood 2 tiles from its entrance, the second 6, the third 19, the fourth 45 (the middle one
each), and 77 woodcutters brought 39 pieces of wood in a month (measured 30.12.2026, the table is in issue #411).

  Forest(trees, stores, cutters, ticks)   the wood around her castle, with everyone who cuts it already: each of them is
                                          followed through the coming `ticks`, all at once, and what they take is gone
  brought                                 what each of them brings in that time
  brings(entrance)                        what one more would bring from there, out of what the others leave
  loses(number)                           what her castle brings less without this one: the others take the trees he leaves
  best(trees)                             the trees worth a hut, the best one first
  Season()                                what should have come in by now, load by load: every cutter from the tick his hut stood

Whether that pays, and beside what else, is works.py's and run.py's business. In the catalog (ai/catalog/tactics.json) this
is part of eco.short_paths.
"""

import heapq
import math

LOGS_A_ROUND = 3  # source: shc-lexicon worker_states/helper_1_woodcutter_fletcher_poleturner.md, state 0 - he saws once three logs lie in his hut
WOOD_A_ROUND = 18  # source: belege/2026-12-30_wirtschaft/ladungen.txt - 1080 of 1084 loads seen in recorded matches
CUT = (
    701 / 3
)  # source: belege/2026-12-25_lexikon-armee/holz_gang_zerlegt.txt - "trees": mean of six records for a round, a third of it for a log
SAWN = 1347 + 49  # source: the same file - "sawing" and "break", the mean of the six records
TILE = 48  # source: worker_model.rs, data::MOVE_SPEED of the woodcutter - 24 ticks a tile, there and back


def side(a, b):
    """The longer side of the way from a to b."""
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


def walk(a, tree):
    """The tiles he walks to a tree: he stops beside it."""
    return max(0, side(a, tree) - 1)


class _Man:
    """A woodcutter on his way through the wood: where his hut opens, the trees by their way from there, and his round."""

    def __init__(self, entrance, store, trees):
        self.entrance, self.store = entrance, store
        self.near = [(side(entrance, tree), number) for number, tree in enumerate(trees)]
        heapq.heapify(self.near)
        self.held, self.began, self.wood = 0, 0.0, 0.0

    def nearest(self, logs):
        """The number of the tree he goes to: the nearest one with a log left. None when there is none."""
        while self.near and logs[self.near[0][1]] <= 0:
            heapq.heappop(self.near)
        return self.near[0][1] if self.near else None

    def fetch(self, now, trees, logs, until):
        """He takes one log at `now`: the tick at which he is ready for the next one, None when no tree is left."""
        number = self.nearest(logs)
        if number is None:
            return None
        logs[number] -= 1
        a_log = CUT + TILE * walk(self.entrance, trees[number])
        ready = now + a_log
        self.held += 1
        if self.held == LOGS_A_ROUND or ready >= until:
            # of the round that runs when the time is over the share he has done counts, its other logs from the same tree
            ready += (LOGS_A_ROUND - self.held) * a_log + SAWN + TILE * self.store
            self.wood += WOOD_A_ROUND * min(1.0, (until - self.began) / (ready - self.began))
            self.held, self.began = 0, ready
        return ready


class Forest:
    """`trees`: {(x, y): logs left in it}, in the order of the game's list; `stores`: where wood is taken to; `cutters`:
    the entrances of the huts that stand or are ordered; `ticks`: how far ahead she looks."""

    def __init__(self, trees, stores, cutters, ticks):
        self.trees, self.logs, self.whole = list(trees), list(trees.values()), dict(trees)
        self.stores, self.ticks, self.cutters = list(stores), ticks, list(cutters)
        self.men = [self.man(entrance) for entrance in cutters]
        self.run(self.men, self.logs)

    def man(self, entrance):
        return _Man(entrance, min(side(entrance, store) for store in self.stores), self.trees)

    def run(self, men, logs):
        """Follow these men until the time is over. `logs` is what they leave."""
        due = [(0.0, number) for number in range(len(men))]
        while due:
            now, number = heapq.heappop(due)
            ready = men[number].fetch(now, self.trees, logs, self.ticks)
            if ready is not None and ready < self.ticks:
                heapq.heappush(due, (ready, number))

    @property
    def brought(self):
        """The wood each of the cutters brings in that time, in their order."""
        return [man.wood for man in self.men]

    def brings(self, entrance):
        """The wood one more hut would bring from there, out of what the others leave."""
        man = self.man(entrance)
        self.run([man], list(self.logs))
        return man.wood

    def loses(self, number):
        """The wood all of them together bring less in that time without this one of the cutters. Of two huts at the same trees
        neither is worth much: the other one fells them too."""
        others = self.cutters[:number] + self.cutters[number + 1 :]
        return sum(self.brought) - sum(Forest(self.whole, self.stores, others, self.ticks).brought)

    def at_most(self, tree):
        """More than a hut at this tree can bring: with all its wood at the door. Only the way to the store counts."""
        way = max(0, min(side(tree, store) for store in self.stores) - 1)
        return WOOD_A_ROUND * self.ticks / (LOGS_A_ROUND * CUT + SAWN + TILE * way)

    def best(self, trees, sure=1):
        """[(wood, tree)] of these trees, the best place for one more hut first - as if its entrance were where the tree
        stands. The first `sure` of them are the best of all: where the ground leaves no room beside the first one, the
        next may win. The nearest to a store are looked at first, and none that could not hold its own beside those:
        a list of a thousand trees costs no more than the few that matter. `wood` of the others is not known, and they
        are not named."""
        order = sorted((-self.at_most(tree), number, tree) for number, tree in enumerate(trees))
        found, tops = [], [0.0] * sure
        for most, _number, tree in order:
            if -most < tops[0]:
                break
            wood = self.brings(tree)
            if wood > 0:
                found.append((wood, tree))
                heapq.heappushpop(tops, wood)
        return sorted(found, key=lambda pair: (-pair[0], pair[1]))


class Season:
    """The wood that should have come in so far. Wood comes in loads of WOOD_A_ROUND, and the first one of a hut months after
    it stands: a twelfth of a year's wood says nothing about one month. So every cutter is followed from the tick his hut
    stood, month after month, through the trees as the game's list shows them, and a load counts in the month it arrives."""

    def __init__(self):
        self.men, self.trees = {}, None

    def until(self, tick, trees, stores, huts):
        """The wood whose loads should have arrived since she last asked. `trees`: the list of now - what the men fell from now
        on, and at the first call what they have felled; `stores`: where the wood goes; `huts`: {entrance: the tick it stood
        at}. Whose hut is gone brings nothing any more."""
        before = trees if self.trees is None else self.trees
        spots, logs, men, came = list(before), list(before.values()), {}, 0.0
        self.trees = dict(trees)
        if not stores:
            return came
        for entrance, since in huts.items():
            man = _Man(entrance, min(side(entrance, store) for store in stores), spots)
            old, ready = self.men.get(entrance, (None, since))
            man.began = since
            if old is not None:
                man.held, man.began, man.wood = old.held, old.began, old.wood
            men[entrance] = (man, ready)
        due = [(ready, number) for number, (_man, ready) in enumerate(men.values())]
        heapq.heapify(due)
        cutters = list(men)
        while due and due[0][0] < tick:
            now, number = heapq.heappop(due)
            man = men[cutters[number]][0]
            came, man.wood = came + man.wood, 0.0  # he is back from the stockpile
            ready = man.fetch(now, spots, logs, math.inf)
            # without a tree he looks for one again when she next asks
            men[cutters[number]] = (man, tick if ready is None else ready)
            if ready is not None:
                heapq.heappush(due, (ready, number))
        self.men = men
        return came
